from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.dashboard.models import Subject, Topic
from apps.quizzes.models import Option, Question, Quiz

User = get_user_model()


class AuthenticationAndRoleAccessTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='seed_teacher@edumind.edu',
            email='seed_teacher@edumind.edu',
            password='TeacherStrongPass123!',
            role=User.Role.TEACHER,
            first_name='Elena',
            last_name='Vance',
        )
        self.subject = Subject.objects.create(
            name='Calculus BC',
            code='CALC-TEST',
            teacher=self.teacher,
        )
        self.topic = Topic.objects.create(subject=self.subject, name='Integration', order=1)
        self.quiz = Quiz.objects.create(
            title='Sample Calculus Check',
            subject=self.subject,
            created_by=self.teacher,
            time_limit_minutes=15,
            is_published=True,
        )
        q = Question.objects.create(quiz=self.quiz, topic=self.topic, prompt='Derivative of x^2?', points=5)
        Option.objects.create(question=q, text='2x', is_correct=True, order=1)
        Option.objects.create(question=q, text='x^2', is_correct=False, order=2)

    def test_student_registration_login_logout_and_access_control(self):
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Maya Lin',
                'email': 'maya.student@edumind.edu',
                'password': 'StrongPassword123!',
                'role': 'student',
            },
        )
        self.assertRedirects(resp, reverse('dashboard:student_dashboard'))

        user = User.objects.get(email='maya.student@edumind.edu')
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertTrue(hasattr(user, 'student_profile'))

        # Student can access all student pages and profile
        student_urls = [
            reverse('dashboard:student_dashboard'),
            reverse('quizzes:quiz_list'),
            reverse('quizzes:quiz_take', args=[self.quiz.id]),
            reverse('genai:assistant'),
            reverse('agent:workspace'),
            reverse('agent:roadmap'),
            reverse('accounts:profile'),
        ]
        for url in student_urls:
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200, f'Expected 200 for student at {url}')

        # Student is blocked (403) from all teacher pages
        teacher_urls = [
            reverse('dashboard:teacher_dashboard'),
            reverse('dashboard:student_detail'),
            reverse('quizzes:quiz_manage'),
            reverse('ml:analytics'),
            reverse('deep_learning:ocr_grading'),
            reverse('agent:teacher_curriculum'),
        ]
        for url in teacher_urls:
            blocked = self.client.get(url)
            self.assertEqual(blocked.status_code, 403, f'Expected 403 for student at {url}')

        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(logout_resp, reverse('dashboard:home'))

        anon_resp = self.client.get(reverse('dashboard:student_dashboard'))
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn(reverse('accounts:login'), anon_resp['Location'])

        mismatch = self.client.post(
            reverse('accounts:login'),
            {
                'email': 'maya.student@edumind.edu',
                'password': 'StrongPassword123!',
                'role': 'teacher',
            },
        )
        self.assertEqual(mismatch.status_code, 200)
        self.assertContains(mismatch, 'Role mismatch')

        login_ok = self.client.post(
            reverse('accounts:login'),
            {
                'email': 'maya.student@edumind.edu',
                'password': 'StrongPassword123!',
                'role': 'student',
            },
        )
        self.assertRedirects(login_ok, reverse('dashboard:student_dashboard'))

    def test_teacher_registration_login_and_access_control(self):
        resp = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Prof Reed',
                'email': 'reed.teacher@edumind.edu',
                'password': 'TeacherStrongPass123!',
                'role': 'teacher',
            },
        )
        self.assertRedirects(resp, reverse('dashboard:teacher_dashboard'))

        user = User.objects.get(email='reed.teacher@edumind.edu')
        self.assertEqual(user.role, User.Role.TEACHER)

        teacher_urls = [
            reverse('dashboard:teacher_dashboard'),
            reverse('dashboard:student_detail'),
            reverse('quizzes:quiz_manage'),
            reverse('ml:analytics'),
            reverse('deep_learning:ocr_grading'),
            reverse('agent:teacher_curriculum'),
            reverse('accounts:profile'),
        ]
        for url in teacher_urls:
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200, f'Expected 200 for teacher at {url}')

        student_urls = [
            reverse('dashboard:student_dashboard'),
            reverse('quizzes:quiz_list'),
            reverse('quizzes:quiz_take', args=[self.quiz.id]),
            reverse('genai:assistant'),
            reverse('agent:workspace'),
            reverse('agent:roadmap'),
        ]
        for url in student_urls:
            blocked = self.client.get(url)
            self.assertEqual(blocked.status_code, 403, f'Expected 403 for teacher at {url}')

    def test_duplicate_email_invalid_login_profile_update_and_anon_redirects(self):
        # Anonymous users are redirected to login across protected endpoints
        for url_name in [
            'dashboard:student_dashboard',
            'dashboard:teacher_dashboard',
            'quizzes:quiz_list',
            'ml:analytics',
            'deep_learning:ocr_grading',
            'genai:assistant',
            'agent:workspace',
            'agent:roadmap',
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 302, f'Expected login redirect for {url_name}')

        # Registering a duplicate email fails cleanly
        self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'First User',
                'email': 'dup@edumind.edu',
                'password': 'StrongPassword123!',
                'role': 'student',
            },
        )
        self.client.post(reverse('accounts:logout'))
        dup_resp = self.client.post(
            reverse('accounts:register'),
            {
                'full_name': 'Second User',
                'email': 'dup@edumind.edu',
                'password': 'StrongPassword123!',
                'role': 'student',
            },
        )
        self.assertEqual(dup_resp.status_code, 200)
        self.assertContains(dup_resp, 'already exists')

        # Wrong password fails cleanly
        bad_login = self.client.post(
            reverse('accounts:login'),
            {'email': 'dup@edumind.edu', 'password': 'WrongPassword!', 'role': 'student'},
        )
        self.assertEqual(bad_login.status_code, 200)

        # Valid student logs in and updates daily_focus_hours & study_goal
        self.client.post(
            reverse('accounts:login'),
            {'email': 'dup@edumind.edu', 'password': 'StrongPassword123!', 'role': 'student'},
        )
        prof_resp = self.client.post(
            reverse('accounts:profile'),
            {
                'full_name': 'First User',
                'email': 'dup@edumind.edu',
                'academic_track': 'AP STEM',
                'target_exam_date': 'May 15, 2027',
                'study_goal': 'Score 90+ in Calc BC',
                'daily_focus_hours': '3.5',
            },
        )
        self.assertRedirects(prof_resp, reverse('accounts:profile'))
        updated_user = User.objects.get(email='dup@edumind.edu')
        self.assertEqual(float(updated_user.daily_focus_hours), 3.5)
