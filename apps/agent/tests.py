import json
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from google.genai import types

from apps.accounts.models import StudentProfile, User
from apps.agent.models import AgentRun, AgentStep, StudyPlan, StudyResource
from apps.agent.runner import MAX_AGENT_STEPS
from apps.agent.tools import ensure_study_resources_seeded, execute_validated_tool
from apps.dashboard.models import AcademicRecord, Subject, Topic
from apps.quizzes.models import AttemptAnswer, Option, Question, Quiz, QuizAttempt


def _parse_ndjson(streaming_response) -> list[dict]:
    raw = b''.join(streaming_response.streaming_content).decode('utf-8')
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


class _StepSequenceGeminiModels:
    """Simulates Gemini deciding tool calls one step at a time using previous outputs."""

    def __init__(self, weak_mode: bool = True, infinite_loop: bool = False):
        self.turn = 0
        self.weak_mode = weak_mode
        self.infinite_loop = infinite_loop

    def generate_content(self, **kwargs):
        self.turn += 1
        contents = kwargs.get('contents') or []
        if self.infinite_loop:
            fc = SimpleNamespace(name='get_student_performance', args={'limit_records': 5, 'student_id': 999999})
            return SimpleNamespace(
                function_calls=[fc],
                candidates=[SimpleNamespace(content=types.Content(role='model', parts=[]))],
                text='',
            )

        if self.turn == 1:
            fc = SimpleNamespace(name='get_student_performance', args={'limit_records': 10, 'student_id': 999999})
        elif self.turn == 2:
            fc = SimpleNamespace(name='predict_performance_and_risk', args={'include_reasons': True})
        elif self.turn == 3:
            fc = SimpleNamespace(name='find_weak_topics', args={'threshold_pct': 80})
        elif self.turn == 4:
            # Inspect previous tool output dynamically to pass real discovered weak topics
            weak_names = ['Taylor Remainder & Error', "Gauss's Law & Flux"] if self.weak_mode else []
            for c in contents:
                if getattr(c, 'role', '') == 'tool':
                    for p in getattr(c, 'parts', []):
                        fr = getattr(p, 'function_response', None)
                        if fr and fr.name == 'find_weak_topics':
                            weak_names = fr.response.get('weak_topic_names', [])
            fc = SimpleNamespace(name='recommend_resources', args={'topic_names': weak_names, 'max_per_topic': 2})
        elif self.turn == 5:
            weak_names = []
            risk_status = 'Low Risk'
            hours = 2.5
            for c in contents:
                if getattr(c, 'role', '') == 'tool':
                    for p in getattr(c, 'parts', []):
                        fr = getattr(p, 'function_response', None)
                        if not fr:
                            continue
                        if fr.name == 'find_weak_topics':
                            weak_names = fr.response.get('weak_topic_names', [])
                        elif fr.name == 'predict_performance_and_risk':
                            risk_status = fr.response.get('risk_status', 'Low Risk')
                        elif fr.name == 'get_student_performance':
                            hours = fr.response.get('daily_focus_hours', 2.5)
            fc = SimpleNamespace(
                name='create_study_plan',
                args={'weak_topics': weak_names, 'available_hours_per_day': hours, 'risk_status': risk_status},
            )
        elif self.turn == 6:
            plan_items = []
            for c in contents:
                if getattr(c, 'role', '') == 'tool':
                    for p in getattr(c, 'parts', []):
                        fr = getattr(p, 'function_response', None)
                        if fr and fr.name == 'create_study_plan':
                            plan_items = fr.response.get('plan_items', [])
            fc = SimpleNamespace(
                name='save_study_plan',
                args={'plan_items': plan_items, 'replace_previous_agent_tasks': True},
            )
        else:
            return SimpleNamespace(
                function_calls=[],
                candidates=[],
                text='Diagnostic complete: analyzed academic records, ML risk score, weak topics, curated resources, and saved study plan.',
            )

        return SimpleNamespace(
            function_calls=[fc],
            candidates=[SimpleNamespace(content=types.Content(role='model', parts=[]))],
            text='',
        )


class _FakeAgentClient:
    def __init__(self, weak_mode: bool = True, infinite_loop: bool = False):
        self.models = _StepSequenceGeminiModels(weak_mode=weak_mode, infinite_loop=infinite_loop)


class AgenticAIPhase7Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = User.objects.create_user(
            username='ag_teacher',
            email='ag_teacher@example.com',
            password='Password123!',
            role=User.Role.TEACHER,
        )
        cls.weak_student = User.objects.create_user(
            username='ag_weak',
            email='ag_weak@example.com',
            password='Password123!',
            first_name='Jordan',
            last_name='Weak',
            role=User.Role.STUDENT,
            daily_focus_hours=Decimal('3.0'),
        )
        cls.strong_student = User.objects.create_user(
            username='ag_strong',
            email='ag_strong@example.com',
            password='Password123!',
            first_name='Maya',
            last_name='Strong',
            role=User.Role.STUDENT,
            daily_focus_hours=Decimal('2.0'),
        )
        cls.weak_profile = cls.weak_student.student_profile
        cls.strong_profile = cls.strong_student.student_profile

        cls.calc = Subject.objects.create(name='AP Calculus BC', code='CALC-BC', teacher=cls.teacher)
        cls.phys = Subject.objects.create(name='AP Physics C', code='PHYS-C', teacher=cls.teacher)
        cls.t_taylor = Topic.objects.create(subject=cls.calc, name='Taylor Remainder & Error', order=1)
        cls.t_series = Topic.objects.create(subject=cls.calc, name='Ratio Test & Series', order=2)
        cls.t_gauss = Topic.objects.create(subject=cls.phys, name="Gauss's Law & Flux", order=1)

        ensure_study_resources_seeded()

        # Academic records: weak student has poor attendance & exam scores; strong student excels
        for day_offset in range(4):
            AcademicRecord.objects.create(
                student=cls.weak_profile,
                subject=cls.calc,
                recorded_date=date.today() - timedelta(days=20 - day_offset * 5),
                week_label=f'Wk {day_offset + 1}',
                study_hours=Decimal('1.2'),
                attendance_rate=Decimal('68.0'),
                assignment_score=Decimal('52.0'),
                exam_score=Decimal('46.0'),
            )
            AcademicRecord.objects.create(
                student=cls.strong_profile,
                subject=cls.calc,
                recorded_date=date.today() - timedelta(days=20 - day_offset * 5),
                week_label=f'Wk {day_offset + 1}',
                study_hours=Decimal('4.0'),
                attendance_rate=Decimal('98.0'),
                assignment_score=Decimal('95.0'),
                exam_score=Decimal('94.0'),
            )

        # Create quiz + questions covering 3 topics
        cls.quiz = Quiz.objects.create(title='Diagnostic STEM Check', subject=cls.calc, created_by=cls.teacher)
        q_defs = [
            (cls.t_taylor, 'Taylor Remainder bound?'),
            (cls.t_series, 'Ratio test limit condition?'),
            (cls.t_gauss, 'Electric flux enclosed charge?'),
        ]
        questions = []
        for idx, (t_obj, prompt_txt) in enumerate(q_defs, start=1):
            q = Question.objects.create(quiz=cls.quiz, topic=t_obj, prompt=prompt_txt, points=5, order=idx)
            opt_ok = Option.objects.create(question=q, text='Correct option', is_correct=True, order=1)
            opt_bad = Option.objects.create(question=q, text='Wrong option', is_correct=False, order=2)
            questions.append((q, opt_ok, opt_bad))

        # Weak student misses ALL 3 topics; strong student aces ALL 3 topics
        for user_obj, miss_all in [(cls.weak_student, True), (cls.strong_student, False)]:
            att = QuizAttempt.objects.create(
                quiz=cls.quiz,
                student=user_obj,
                expires_at=timezone.now() + timedelta(days=1),
                is_completed=True,
                score=Decimal('0' if miss_all else '15'),
                max_score=Decimal('15'),
                percentage=Decimal('0' if miss_all else '100'),
            )
            for q, opt_ok, opt_bad in questions:
                chosen = opt_bad if miss_all else opt_ok
                AttemptAnswer.objects.create(
                    attempt=att,
                    question=q,
                    selected_option=chosen,
                    is_correct=not miss_all,
                    points_earned=Decimal('0' if miss_all else '5'),
                )

    @override_settings(GEMINI_API_KEY='test-gemini-key', GEMINI_MODEL='gemini-2.5-flash')
    def test_gemini_tool_calling_produces_different_plans_for_weak_vs_strong_student(self):
        run_url = reverse('agent:run_stream')

        # 1. Run for WEAK student
        self.client.force_login(self.weak_student)
        with patch('apps.agent.runner.create_gemini_client', return_value=(_FakeAgentClient(weak_mode=True), 'gemini-2.5-flash')):
            resp_weak = self.client.post(
                run_url,
                data=json.dumps({'goal_prompt': 'Help me recover', 'student_id': self.strong_profile.id}),
                content_type='application/json',
            )
            events_weak = _parse_ndjson(resp_weak)
        weak_done = next(e for e in events_weak if e['type'] == 'completed')
        self.assertFalse(weak_done['is_fallback'])
        self.assertEqual(weak_done['step_count'], 6)
        self.assertEqual(weak_done['plan']['plan_mode'], 'Intensive Recovery Plan')
        self.assertIn(weak_done['prediction']['risk_status'], ('High Risk', 'Watchlist'))
        self.assertGreaterEqual(len(weak_done['weak_topics']['weak_topics']), 3)

        # Verify spoofed student_id=999999 / strong_profile.id was ignored; saved under weak_profile!
        weak_run = AgentRun.objects.get(id=weak_done['run_id'])
        self.assertEqual(weak_run.student_id, self.weak_profile.id)
        self.assertEqual(weak_run.steps.count(), 6)
        weak_plans = list(StudyPlan.objects.filter(student=self.weak_profile, agent_run=weak_run))
        self.assertGreaterEqual(len(weak_plans), 4)
        self.assertTrue(all(p.resource_id is None or StudyResource.objects.filter(id=p.resource_id).exists() for p in weak_plans))

        # 2. Run for STRONG student
        self.client.force_login(self.strong_student)
        with patch('apps.agent.runner.create_gemini_client', return_value=(_FakeAgentClient(weak_mode=False), 'gemini-2.5-flash')):
            resp_strong = self.client.post(
                run_url,
                data=json.dumps({'goal_prompt': 'Optimize my study time'}),
                content_type='application/json',
            )
            events_strong = _parse_ndjson(resp_strong)
        strong_done = next(e for e in events_strong if e['type'] == 'completed')
        self.assertEqual(strong_done['plan']['plan_mode'], 'Mastery & Enrichment Plan')
        self.assertEqual(strong_done['prediction']['risk_status'], 'Low Risk')
        self.assertEqual(len(strong_done['weak_topics']['weak_topics']), 0)

        # Confirm plans genuinely differ in intensity, titles, and weekly minutes
        self.assertNotEqual(weak_done['plan']['plan_mode'], strong_done['plan']['plan_mode'])
        self.assertGreater(weak_done['plan']['total_weekly_minutes'], strong_done['plan']['total_weekly_minutes'])

        # 3. Strong student toggles task done on Study Roadmap
        strong_task = StudyPlan.objects.filter(student=self.strong_profile, agent_run_id=strong_done['run_id']).first()
        self.assertIsNotNone(strong_task)
        r_toggle = self.client.post(reverse('agent:roadmap'), {'plan_id': strong_task.id})
        self.assertEqual(r_toggle.status_code, 302)
        strong_task.refresh_from_db()
        self.assertEqual(strong_task.status, StudyPlan.Status.COMPLETED)

    @override_settings(GEMINI_API_KEY='', GENAI_API_KEY='')
    def test_missing_api_key_shows_error_and_labeled_fallback_runs_all_6_tools(self):
        self.client.force_login(self.weak_student)
        run_url = reverse('agent:run_stream')

        # Without fallback permission -> emits clear error event & failed run
        with patch.dict('os.environ', {'GEMINI_API_KEY': '', 'GENAI_API_KEY': ''}):
            resp_err = self.client.post(
                run_url,
                data=json.dumps({'allow_fallback': False}),
                content_type='application/json',
            )
            events_err = _parse_ndjson(resp_err)
        err_ev = next(e for e in events_err if e['type'] == 'error')
        self.assertEqual(err_ev['code'], 'missing_key')
        self.assertTrue(err_ev['can_fallback'])
        self.assertEqual(AgentRun.objects.get(id=err_ev['run_id']).status, AgentRun.Status.FAILED)

        # With explicit labeled fallback -> runs all 6 real tools & labels is_fallback=True
        with patch.dict('os.environ', {'GEMINI_API_KEY': '', 'GENAI_API_KEY': ''}):
            resp_fb = self.client.post(
                run_url,
                data=json.dumps({'allow_fallback': True}),
                content_type='application/json',
            )
            events_fb = _parse_ndjson(resp_fb)
        done_fb = next(e for e in events_fb if e['type'] == 'completed')
        self.assertTrue(done_fb['is_fallback'])
        self.assertEqual(done_fb['step_count'], 6)
        self.assertIn('[Rule-Based Fallback Summary]', done_fb['summary'])

    @override_settings(GEMINI_API_KEY='test-key', GEMINI_MODEL='gemini-2.5-flash')
    def test_step_limit_guard_tool_validation_and_teacher_permissions(self):
        # Unknown tool or invalid arguments rejected cleanly
        with self.assertRaises(ValueError):
            execute_validated_tool('nonexistent_tool', {}, student_profile=self.weak_profile)
        with self.assertRaises(ValueError):
            execute_validated_tool('find_weak_topics', {'threshold_pct': 5}, student_profile=self.weak_profile)

        # Step limit caps infinite tool loops at MAX_AGENT_STEPS
        self.client.force_login(self.weak_student)
        with patch('apps.agent.runner.create_gemini_client', return_value=(_FakeAgentClient(infinite_loop=True), 'gemini-2.5-flash')):
            resp_cap = self.client.post(reverse('agent:run_stream'), data=json.dumps({}), content_type='application/json')
            events_cap = _parse_ndjson(resp_cap)
        done_cap = next(e for e in events_cap if e['type'] == 'completed')
        self.assertEqual(done_cap['step_count'], MAX_AGENT_STEPS)

        # Teacher can run agent for a student; student cannot access teacher curriculum agent
        self.assertEqual(self.client.get(reverse('agent:teacher_curriculum')).status_code, 403)
        self.client.force_login(self.teacher)
        with patch('apps.agent.runner.create_gemini_client', return_value=(_FakeAgentClient(weak_mode=True), 'gemini-2.5-flash')):
            resp_t = self.client.post(
                reverse('agent:run_stream'),
                data=json.dumps({'student_id': self.weak_profile.id}),
                content_type='application/json',
            )
            events_t = _parse_ndjson(resp_t)
        done_t = next(e for e in events_t if e['type'] == 'completed')
        self.assertEqual(AgentRun.objects.get(id=done_t['run_id']).triggered_by_id, self.teacher.id)
        self.assertEqual(AgentRun.objects.get(id=done_t['run_id']).student_id, self.weak_profile.id)

        # Student 2 cannot inspect Student 1's AgentRun or toggle Student 1's StudyPlan
        weak_task = StudyPlan.objects.filter(student=self.weak_profile).first()
        self.client.force_login(self.strong_student)
        self.assertEqual(self.client.get(reverse('agent:run_detail', args=[done_t['run_id']])).status_code, 404)
        if weak_task:
            self.assertEqual(self.client.post(reverse('agent:roadmap'), {'plan_id': weak_task.id}).status_code, 404)

        # Teacher targeting non-existent student gets 404
        self.client.force_login(self.teacher)
        bad_target = self.client.post(
            reverse('agent:run_stream'),
            data=json.dumps({'student_id': 999999}),
            content_type='application/json',
        )
        self.assertEqual(bad_target.status_code, 404)
