from datetime import date, timedelta
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.dashboard.models import AcademicRecord, Subject, Topic
from .models import Option, Question, Quiz, QuizAttempt

User = get_user_model()


class Phase3QuizAndDataIsolationTests(TestCase):
    def setUp(self):
        self.teacher_a = User.objects.create_user(
            username='teachera@edumind.edu',
            email='teachera@edumind.edu',
            password='TeacherPass123!',
            role=User.Role.TEACHER,
            first_name='Teacher',
            last_name='Alpha',
        )
        self.teacher_b = User.objects.create_user(
            username='teacherb@edumind.edu',
            email='teacherb@edumind.edu',
            password='TeacherPass123!',
            role=User.Role.TEACHER,
            first_name='Teacher',
            last_name='Beta',
        )
        self.student_1 = User.objects.create_user(
            username='student1@edumind.edu',
            email='student1@edumind.edu',
            password='StudentPass123!',
            role=User.Role.STUDENT,
            first_name='Alice',
            last_name='One',
        )
        self.student_2 = User.objects.create_user(
            username='student2@edumind.edu',
            email='student2@edumind.edu',
            password='StudentPass123!',
            role=User.Role.STUDENT,
            first_name='Bob',
            last_name='Two',
        )

        self.subject = Subject.objects.create(name='Physics C', code='PHYS-101', teacher=self.teacher_a)
        self.topic_1 = Topic.objects.create(subject=self.subject, name='Kinematics', order=1)
        self.topic_2 = Topic.objects.create(subject=self.subject, name='Torque', order=2)

        AcademicRecord.objects.create(
            student=self.student_1.student_profile,
            subject=self.subject,
            recorded_date=date.today(),
            week_label='Wk 1',
            study_hours=Decimal('4.50'),
            attendance_rate=Decimal('95.00'),
            assignment_score=Decimal('92.00'),
            exam_score=Decimal('89.00'),
        )
        AcademicRecord.objects.create(
            student=self.student_2.student_profile,
            subject=self.subject,
            recorded_date=date.today(),
            week_label='Wk 1',
            study_hours=Decimal('1.50'),
            attendance_rate=Decimal('71.00'),
            assignment_score=Decimal('62.00'),
            exam_score=Decimal('58.00'),
        )

    def test_teacher_quiz_and_question_crud_and_ownership(self):
        self.client.force_login(self.teacher_a)

        # Create quiz
        resp = self.client.post(
            reverse('quizzes:quiz_create'),
            {
                'title': 'Midterm Kinematics Quiz',
                'subject_id': self.subject.id,
                'description': 'Covers 1D and 2D motion',
                'time_limit_minutes': 15,
                'is_published': 'on',
            },
        )
        quiz = Quiz.objects.get(title='Midterm Kinematics Quiz')
        self.assertEqual(quiz.created_by, self.teacher_a)
        self.assertRedirects(resp, f"{reverse('quizzes:quiz_manage')}?quiz={quiz.id}")

        # Edit quiz
        self.client.post(
            reverse('quizzes:quiz_edit', args=[quiz.id]),
            {
                'title': 'Updated Kinematics Quiz',
                'subject_id': self.subject.id,
                'description': 'Updated desc',
                'time_limit_minutes': 10,
                'is_published': 'on',
            },
        )
        quiz.refresh_from_db()
        self.assertEqual(quiz.title, 'Updated Kinematics Quiz')
        self.assertEqual(quiz.time_limit_minutes, 10)

        # Add two questions
        self.client.post(
            reverse('quizzes:question_add', args=[quiz.id]),
            {
                'prompt': 'What is acceleration under gravity?',
                'topic_id': self.topic_1.id,
                'difficulty': 'easy',
                'points': 4,
                'correct_option': '1',
                'option_0': '3.14 m/s^2',
                'option_1': '9.8 m/s^2',
                'option_2': '1.6 m/s^2',
                'option_3': '0 m/s^2',
                'explanation': 'Standard Earth gravity is ~9.8 m/s^2.',
            },
        )
        self.assertEqual(quiz.questions.count(), 1)
        q1 = quiz.questions.first()

        # Edit question
        self.client.post(
            reverse('quizzes:question_edit', args=[q1.id]),
            {
                'prompt': 'What is Earth gravitational acceleration?',
                'topic_id': self.topic_1.id,
                'difficulty': 'medium',
                'points': 5,
                'correct_option': '0',
                'option_0': '9.81 m/s^2',
                'option_1': '5.0 m/s^2',
                'option_2': '12.0 m/s^2',
                'option_3': '',
                'explanation': 'g = 9.81 m/s^2.',
            },
        )
        q1.refresh_from_db()
        self.assertEqual(q1.points, 5)
        self.assertEqual(q1.options.filter(is_correct=True).first().text, '9.81 m/s^2')

        # Another teacher cannot edit or delete teacher A's quiz or question
        self.client.force_login(self.teacher_b)
        self.assertEqual(
            self.client.post(reverse('quizzes:quiz_delete', args=[quiz.id])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse('quizzes:question_delete', args=[q1.id])).status_code,
            404,
        )

        # Owner deletes question & quiz
        self.client.force_login(self.teacher_a)
        self.client.post(reverse('quizzes:question_delete', args=[q1.id]))
        self.assertEqual(quiz.questions.count(), 0)
        self.client.post(reverse('quizzes:quiz_delete', args=[quiz.id]))
        self.assertFalse(Quiz.objects.filter(id=quiz.id).exists())

    def test_student_quiz_grading_weak_topics_timer_and_isolation(self):
        quiz = Quiz.objects.create(
            title='Physics Forces & Torque',
            subject=self.subject,
            created_by=self.teacher_a,
            time_limit_minutes=10,
            is_published=True,
        )
        q1 = Question.objects.create(quiz=quiz, topic=self.topic_1, prompt='Q1 Kinematics', points=4, order=1)
        q1_ok = Option.objects.create(question=q1, text='Correct 1', is_correct=True, order=1)
        Option.objects.create(question=q1, text='Wrong 1', is_correct=False, order=2)

        q2 = Question.objects.create(quiz=quiz, topic=self.topic_2, prompt='Q2 Torque', points=6, order=2)
        Option.objects.create(question=q2, text='Correct 2', is_correct=True, order=1)
        q2_bad = Option.objects.create(question=q2, text='Wrong 2', is_correct=False, order=2)

        # Student 1 starts quiz -> server creates QuizAttempt with expires_at
        self.client.force_login(self.student_1)
        take_resp = self.client.get(reverse('quizzes:quiz_take', args=[quiz.id]))
        self.assertEqual(take_resp.status_code, 200)
        attempt = QuizAttempt.objects.get(student=self.student_1, quiz=quiz)
        self.assertFalse(attempt.is_completed)

        # Submit Q1 right, Q2 wrong -> server grades 4/10 (40%) and detects Torque as weak topic
        submit_resp = self.client.post(
            reverse('quizzes:quiz_take', args=[quiz.id]),
            {
                'attempt_id': attempt.id,
                f'question_{q1.id}': q1_ok.id,
                f'question_{q2.id}': q2_bad.id,
            },
        )
        self.assertRedirects(submit_resp, reverse('quizzes:quiz_result_attempt', args=[attempt.id]))
        attempt.refresh_from_db()
        self.assertTrue(attempt.is_completed)
        self.assertFalse(attempt.timed_out)
        self.assertEqual(attempt.score, Decimal('4.00'))
        self.assertEqual(attempt.max_score, Decimal('10.00'))
        self.assertEqual(attempt.percentage, Decimal('40.00'))

        result_page = self.client.get(reverse('quizzes:quiz_result_attempt', args=[attempt.id]))
        self.assertContains(result_page, 'Torque')
        self.assertContains(result_page, 'Wrong 2')
        self.assertContains(result_page, 'Correct 2')

        # Student 2 CANNOT view Student 1's attempt result (404)
        self.client.force_login(self.student_2)
        self.assertEqual(
            self.client.get(reverse('quizzes:quiz_result_attempt', args=[attempt.id])).status_code,
            404,
        )

        # Server-side time-limit enforcement: expired attempt scores 0 and marks timed_out=True
        self.client.get(reverse('quizzes:quiz_take', args=[quiz.id]))
        s2_attempt = QuizAttempt.objects.get(student=self.student_2, quiz=quiz)
        QuizAttempt.objects.filter(pk=s2_attempt.pk).update(
            expires_at=timezone.now() - timedelta(minutes=2)
        )
        self.client.post(
            reverse('quizzes:quiz_take', args=[quiz.id]),
            {
                'attempt_id': s2_attempt.id,
                f'question_{q1.id}': q1_ok.id,
            },
        )
        s2_attempt.refresh_from_db()
        self.assertTrue(s2_attempt.timed_out)
        self.assertEqual(s2_attempt.score, Decimal('0.00'))

    def test_student_dashboard_shows_only_own_data_and_ml_predictions(self):
        self.client.force_login(self.student_1)
        resp = self.client.get(reverse('dashboard:student_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, '89.0%')
        self.assertContains(resp, '95.0%')
        self.assertContains(resp, 'Predicted Performance')
        self.assertContains(resp, 'Risk Status (ML)')
        # Student 2's 58.0% / 71.0% must never leak onto Student 1's dashboard
        self.assertNotContains(resp, '58.0%')
        self.assertNotContains(resp, '71.0%')

    def test_teacher_dashboard_and_student_detail_real_data_and_ml_predictions(self):
        self.client.force_login(self.teacher_a)
        dash = self.client.get(reverse('dashboard:teacher_dashboard'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, 'Alice One')
        self.assertContains(dash, 'Bob Two')
        self.assertContains(dash, 'High Risk')

        detail = self.client.get(
            reverse('dashboard:student_detail_by_id', args=[self.student_2.student_profile.id])
        )
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, 'Bob Two')
        self.assertContains(detail, '58.0%')
        self.assertContains(detail, 'At-Risk Prob')

    def test_student_blocked_from_quiz_crud_and_forged_attempt_id(self):
        quiz = Quiz.objects.create(
            title='Security Check Quiz',
            subject=self.subject,
            created_by=self.teacher_a,
            time_limit_minutes=15,
            is_published=True,
        )
        q = Question.objects.create(quiz=quiz, topic=self.topic_1, prompt='Q1', points=5, order=1)
        Option.objects.create(question=q, text='Opt A', is_correct=True, order=1)
        Option.objects.create(question=q, text='Opt B', is_correct=False, order=2)

        self.client.force_login(self.student_1)
        self.assertEqual(self.client.post(reverse('quizzes:quiz_create'), {'title': 'Hack'}).status_code, 403)
        self.assertEqual(self.client.post(reverse('quizzes:quiz_delete', args=[quiz.id])).status_code, 403)

        # Student 1 creates an attempt; Student 2 cannot submit using Student 1's attempt_id
        self.client.get(reverse('quizzes:quiz_take', args=[quiz.id]))
        s1_att = QuizAttempt.objects.get(student=self.student_1, quiz=quiz)
        self.client.force_login(self.student_2)
        forged = self.client.post(reverse('quizzes:quiz_take', args=[quiz.id]), {'attempt_id': s1_att.id})
        self.assertEqual(forged.status_code, 404)
