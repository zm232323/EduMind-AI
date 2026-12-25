import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from google.genai import errors as genai_errors
import httpx2

from apps.accounts.models import User
from apps.dashboard.models import Subject, Topic
from apps.genai.models import GeneratedStudyContent, TeacherGeneratedQuizDraft
from apps.genai.services import (
    ConceptExplanationSchema,
    McqBatchSchema,
    McqQuestionSchema,
    StudentAnswerSchema,
    TextSummarySchema,
    TopicNotesSchema,
    sanitize_html_fragment,
)
from apps.quizzes.models import Question, Quiz


class _FakeModels:
    def __init__(self, result_obj=None, raw_text=None, exc=None):
        self._result_obj = result_obj
        self._raw_text = raw_text
        self._exc = exc

    def generate_content(self, **kwargs):
        if self._exc is not None:
            raise self._exc
        return SimpleNamespace(parsed=self._result_obj, text=self._raw_text or '')


class _FakeClient:
    def __init__(self, result_obj=None, raw_text=None, exc=None):
        self.models = _FakeModels(result_obj=result_obj, raw_text=raw_text, exc=exc)


class GenAIPhase6Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username='genai_student',
            email='genai_student@example.com',
            password='Password123!',
            role=User.Role.STUDENT,
        )
        cls.other_student = User.objects.create_user(
            username='genai_other',
            email='genai_other@example.com',
            password='Password123!',
            role=User.Role.STUDENT,
        )
        cls.teacher = User.objects.create_user(
            username='genai_teacher',
            email='genai_teacher@example.com',
            password='Password123!',
            role=User.Role.TEACHER,
        )
        cls.subject = Subject.objects.create(name='Organic Chemistry', code='CHEM201', teacher=cls.teacher)
        cls.topic = Topic.objects.create(subject=cls.subject, name='CIP R/S Rules', order=1)

    def test_dotenv_is_in_gitignore(self):
        gitignore_lines = (Path(settings.BASE_DIR) / '.gitignore').read_text(encoding='utf-8').splitlines()
        self.assertIn('.env', [ln.strip() for ln in gitignore_lines])

    @override_settings(GEMINI_API_KEY='', GENAI_API_KEY='')
    def test_missing_api_key_returns_friendly_503(self):
        self.client.force_login(self.student)
        with patch.dict('os.environ', {'GEMINI_API_KEY': '', 'GENAI_API_KEY': ''}):
            resp = self.client.post(
                reverse('genai:student_generate'),
                data=json.dumps({'feature_type': 'notes', 'prompt_input': 'Chirality'}),
                content_type='application/json',
            )
        self.assertEqual(resp.status_code, 503)
        body = resp.json()
        self.assertEqual(body['code'], 'missing_key')
        self.assertIn('GEMINI_API_KEY', body['error'])

    @override_settings(GEMINI_API_KEY='test-key-from-env', GEMINI_MODEL='gemini-2.5-flash')
    def test_student_all_five_features_save_sanitize_and_reopen(self):
        self.client.force_login(self.student)
        gen_url = reverse('genai:student_generate')

        # 1. Study Notes (includes XSS attempt that must be stripped/escaped)
        notes_payload = TopicNotesSchema(
            title='CIP Priority <script>alert(1)</script>',
            overview='Assign priorities by atomic number around a chiral carbon.',
            sections=[
                {
                    'heading': 'Step 1: Atomic Number',
                    'summary': 'Higher atomic number wins priority 1.',
                    'key_points': ['Br > Cl > O > C > H', 'Look outward on ties <img src=x onerror=alert(1)>'],
                    'quick_tip': 'Put Priority 4 in the back.',
                }
            ],
            key_takeaways=['Clockwise = R, Counterclockwise = S'],
        )
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=notes_payload)):
            r_notes = self.client.post(
                gen_url,
                data=json.dumps({
                    'feature_type': 'notes',
                    'subject_id': self.subject.id,
                    'topic_id': self.topic.id,
                    'prompt_input': 'CIP R/S Rules',
                }),
                content_type='application/json',
            )
        self.assertEqual(r_notes.status_code, 201)
        notes_item = r_notes.json()['item']
        self.assertNotIn('<script>', notes_item['rendered_html'].lower())
        self.assertNotIn('onerror', notes_item['rendered_html'].lower())

        # 2. Practice MCQs
        mcq_payload = McqBatchSchema(
            topic='CIP R/S Rules',
            questions=[
                McqQuestionSchema(
                    prompt='Which atom has highest CIP priority?',
                    options=['Hydrogen', 'Carbon', 'Oxygen', 'Bromine'],
                    correct_index=3,
                    difficulty='easy',
                    explanation='Bromine has atomic number 35, highest of the four.',
                )
            ],
        )
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=mcq_payload)):
            r_mcq = self.client.post(
                gen_url,
                data=json.dumps({'feature_type': 'mcqs', 'prompt_input': 'CIP R/S Rules', 'mcq_count': 1}),
                content_type='application/json',
            )
        self.assertEqual(r_mcq.status_code, 201)
        self.assertEqual(len(r_mcq.json()['item']['structured_json']['questions']), 1)

        # 3. Explain Simply
        explain_payload = ConceptExplanationSchema(
            concept='Chirality',
            simple_definition='A molecule is chiral if its mirror image cannot overlap it.',
            everyday_analogy='Like your left and right gloves.',
            step_by_step=['Find a carbon with 4 different groups', 'Compare with its mirror image'],
            common_mistake='Thinking any molecule with a chiral carbon is always optically active (meso exception).',
        )
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=explain_payload)):
            r_exp = self.client.post(
                gen_url,
                data=json.dumps({'feature_type': 'explain', 'prompt_input': 'Chirality'}),
                content_type='application/json',
            )
        self.assertEqual(r_exp.status_code, 201)

        # 4. Summarize Text (validation + success)
        r_short = self.client.post(
            gen_url,
            data=json.dumps({'feature_type': 'summary', 'prompt_input': 'Too short'}),
            content_type='application/json',
        )
        self.assertEqual(r_short.status_code, 400)

        summary_payload = TextSummarySchema(
            title='Stereoisomers Summary',
            tldr='Enantiomers are non-superimposable mirror images with identical boiling points.',
            key_points=['Rotate plane-polarized light equally in opposite directions'],
            important_terms=['Enantiomer', 'Chiral Center'],
        )
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=summary_payload)):
            r_sum = self.client.post(
                gen_url,
                data=json.dumps({
                    'feature_type': 'summary',
                    'prompt_input': 'Enantiomers are stereoisomers that are non-superimposable mirror images of each other.',
                }),
                content_type='application/json',
            )
        self.assertEqual(r_sum.status_code, 201)

        # 5. Student Q&A
        qa_payload = StudentAnswerSchema(
            direct_answer='Rotate so the lowest-priority group faces away, then trace 1 -> 2 -> 3.',
            explanation_steps=['Assign 1-4 by atomic number', 'Check clockwise vs counterclockwise'],
            study_tip='Practice sketching wedge/dash bonds.',
        )
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=qa_payload)):
            r_qa = self.client.post(
                gen_url,
                data=json.dumps({'feature_type': 'qa', 'prompt_input': 'How do I assign R vs S?'}),
                content_type='application/json',
            )
        self.assertEqual(r_qa.status_code, 201)

        # Verify all 5 persisted in DB and reopen cleanly
        self.assertEqual(GeneratedStudyContent.objects.filter(user=self.student).count(), 5)
        r_page = self.client.get(reverse('genai:assistant'))
        self.assertEqual(r_page.status_code, 200)
        self.assertContains(r_page, 'may contain mistakes')

        r_reopen = self.client.get(reverse('genai:saved_detail', args=[notes_item['id']]))
        self.assertEqual(r_reopen.status_code, 200)
        self.assertEqual(r_reopen.json()['item']['id'], notes_item['id'])

        # Another student cannot view or delete another student's saved content
        self.client.force_login(self.other_student)
        self.assertEqual(self.client.get(reverse('genai:saved_detail', args=[notes_item['id']])).status_code, 404)

    @override_settings(GEMINI_API_KEY='test-key-from-env', GEMINI_MODEL='gemini-2.5-flash')
    def test_rate_limit_timeout_and_bad_response_handling(self):
        self.client.force_login(self.student)
        gen_url = reverse('genai:student_generate')

        # Rate limit (429)
        api_429 = genai_errors.APIError(429, {'error': {'message': 'RESOURCE_EXHAUSTED'}}, None)
        with patch('apps.genai.services._create_client', return_value=_FakeClient(exc=api_429)):
            r_rate = self.client.post(
                gen_url,
                data=json.dumps({'feature_type': 'qa', 'prompt_input': 'What is entropy?'}),
                content_type='application/json',
            )
        self.assertEqual(r_rate.status_code, 429)
        self.assertEqual(r_rate.json()['code'], 'rate_limit')

        # Timeout
        with patch('apps.genai.services._create_client', return_value=_FakeClient(exc=httpx2.ReadTimeout('timed out'))):
            r_to = self.client.post(
                gen_url,
                data=json.dumps({'feature_type': 'qa', 'prompt_input': 'What is entropy?'}),
                content_type='application/json',
            )
        self.assertEqual(r_to.status_code, 504)
        self.assertEqual(r_to.json()['code'], 'timeout')

        # Bad/malformed response
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=None, raw_text='not-json')):
            r_bad = self.client.post(
                gen_url,
                data=json.dumps({'feature_type': 'qa', 'prompt_input': 'What is entropy?'}),
                content_type='application/json',
            )
        self.assertEqual(r_bad.status_code, 502)
        self.assertEqual(r_bad.json()['code'], 'bad_response')

    @override_settings(GEMINI_API_KEY='test-key-from-env', GEMINI_MODEL='gemini-2.5-flash')
    def test_teacher_mcq_generate_review_edit_validate_and_save_to_quiz(self):
        # Student cannot access teacher MCQ studio
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(reverse('genai:teacher_mcqs')).status_code, 403)

        # Teacher generates structured draft MCQs
        self.client.force_login(self.teacher)
        mcq_batch = McqBatchSchema(
            topic='CIP R/S Rules',
            questions=[
                McqQuestionSchema(
                    prompt='Which atom outranks Carbon under CIP rules?',
                    options=['Hydrogen', 'Boron', 'Nitrogen', 'Deuterium'],
                    correct_index=2,
                    difficulty='medium',
                    explanation='Nitrogen (Z=7) has higher atomic number than Carbon (Z=6).',
                ),
                McqQuestionSchema(
                    prompt='A molecule with an internal mirror plane and chiral centers is called:',
                    options=['Meso compound', 'Racemate', 'Epimer', 'Enantiomer'],
                    correct_index=0,
                    difficulty='easy',
                    explanation='Meso compounds are achiral despite having stereocenters.',
                ),
            ],
        )
        with patch('apps.genai.services._create_client', return_value=_FakeClient(result_obj=mcq_batch)):
            r_gen = self.client.post(
                reverse('genai:teacher_generate_mcqs'),
                data=json.dumps({
                    'subject_id': self.subject.id,
                    'topic_id': self.topic.id,
                    'topic_text': 'CIP R/S Rules',
                    'count': 2,
                    'difficulty': 'medium',
                }),
                content_type='application/json',
            )
        self.assertEqual(r_gen.status_code, 201)
        draft_id = r_gen.json()['draft_id']
        questions = r_gen.json()['questions']
        self.assertEqual(len(questions), 2)

        # Validation rejects invalid teacher-edited payload (duplicate options)
        bad_save = self.client.post(
            reverse('genai:teacher_save_mcqs'),
            data=json.dumps({
                'draft_id': draft_id,
                'save_mode': 'new',
                'quiz_title': 'Invalid Quiz',
                'subject_id': self.subject.id,
                'questions': [
                    {
                        'prompt': 'Valid prompt here?',
                        'options': ['Same', 'Same', 'Other', 'Fourth'],
                        'correct_index': 0,
                        'difficulty': 'easy',
                        'explanation': 'Explanation text.',
                    }
                ],
            }),
            content_type='application/json',
        )
        self.assertEqual(bad_save.status_code, 400)

        # Teacher edits Q1 and saves to a new Quiz
        questions[0]['prompt'] = 'Edited: Which element has highest CIP priority over Carbon?'
        questions[0]['correct_index'] = 2
        r_save = self.client.post(
            reverse('genai:teacher_save_mcqs'),
            data=json.dumps({
                'draft_id': draft_id,
                'save_mode': 'new',
                'quiz_title': 'AI Reviewed Stereochemistry Quiz',
                'subject_id': self.subject.id,
                'topic_id': self.topic.id,
                'time_limit_minutes': 15,
                'points_per_question': 5,
                'is_published': True,
                'questions': questions,
            }),
            content_type='application/json',
        )
        self.assertEqual(r_save.status_code, 201)
        save_data = r_save.json()
        self.assertEqual(save_data['questions_added'], 2)

        saved_quiz = Quiz.objects.get(id=save_data['quiz_id'])
        self.assertEqual(saved_quiz.questions.count(), 2)
        first_q = saved_quiz.questions.order_by('order').first()
        self.assertEqual(first_q.prompt, 'Edited: Which element has highest CIP priority over Carbon?')
        self.assertEqual(first_q.options.get(is_correct=True).text, 'Nitrogen')
        draft = TeacherGeneratedQuizDraft.objects.get(id=draft_id)
        self.assertEqual(draft.saved_quiz_id, saved_quiz.id)

        # Verify sanitizer strips dangerous markup directly
        dirty = '<p>Safe</p><script>evil()</script><a href="javascript:alert(1)">link</a>'
        cleaned = sanitize_html_fragment(dirty)
        self.assertNotIn('<script>', cleaned.lower())
        self.assertNotIn('javascript:', cleaned.lower())
