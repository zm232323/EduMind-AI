from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AuthenticationAndRoleAccessTests(TestCase):
    def test_student_registration_login_logout_and_access_control(self):
        # Register student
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
        self.assertEqual(user.display_name, 'Maya Lin')

        # Student can access all student pages and profile
        student_urls = [
            reverse('dashboard:student_dashboard'),
            reverse('quizzes:quiz_list'),
            reverse('quizzes:quiz_take', args=[1]),
            reverse('quizzes:quiz_result', args=[1]),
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
            reverse('dashboard:student_detail_by_id', args=[2049]),
            reverse('quizzes:quiz_manage'),
            reverse('ml:analytics'),
            reverse('deep_learning:ocr_grading'),
            reverse('agent:teacher_curriculum'),
        ]
        for url in teacher_urls:
            blocked = self.client.get(url)
            self.assertEqual(blocked.status_code, 403, f'Expected 403 for student at {url}')

        # Logout redirects to landing page
        logout_resp = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(logout_resp, reverse('dashboard:home'))

        # Protected page redirects to login after logout
        anon_resp = self.client.get(reverse('dashboard:student_dashboard'))
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn(reverse('accounts:login'), anon_resp['Location'])

        # Logging in with wrong role is rejected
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

        # Logging in with right role redirects to student dashboard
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
                'full_name': 'Elena Vance',
                'email': 'elena.teacher@edumind.edu',
                'password': 'TeacherStrongPass123!',
                'role': 'teacher',
            },
        )
        self.assertRedirects(resp, reverse('dashboard:teacher_dashboard'))

        user = User.objects.get(email='elena.teacher@edumind.edu')
        self.assertEqual(user.role, User.Role.TEACHER)

        # Teacher can access all teacher pages and profile
        teacher_urls = [
            reverse('dashboard:teacher_dashboard'),
            reverse('dashboard:student_detail'),
            reverse('dashboard:student_detail_by_id', args=[2049]),
            reverse('quizzes:quiz_manage'),
            reverse('ml:analytics'),
            reverse('deep_learning:ocr_grading'),
            reverse('agent:teacher_curriculum'),
            reverse('accounts:profile'),
        ]
        for url in teacher_urls:
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200, f'Expected 200 for teacher at {url}')

        # Teacher is blocked (403) from all student pages
        student_urls = [
            reverse('dashboard:student_dashboard'),
            reverse('quizzes:quiz_list'),
            reverse('quizzes:quiz_take', args=[1]),
            reverse('quizzes:quiz_result', args=[1]),
            reverse('genai:assistant'),
            reverse('agent:workspace'),
            reverse('agent:roadmap'),
        ]
        for url in student_urls:
            blocked = self.client.get(url)
            self.assertEqual(blocked.status_code, 403, f'Expected 403 for teacher at {url}')

        # Profile update works
        update_resp = self.client.post(
            reverse('accounts:profile'),
            {
                'action': 'profile',
                'full_name': 'Dr. Elena Vance',
                'email': 'elena.teacher@edumind.edu',
                'academic_track': 'AP STEM Lead · 4 Classes',
                'target_exam_date': 'May 12, 2027',
                'study_goal': 'Support AP Calculus BC cohort.',
                'daily_focus_hours': '3.0',
            },
        )
        self.assertRedirects(update_resp, reverse('accounts:profile'))
        user.refresh_from_db()
        self.assertEqual(user.display_name, 'Dr. Elena Vance')

        # Logout and re-login as teacher
        self.client.post(reverse('accounts:logout'))
        login_ok = self.client.post(
            reverse('accounts:login'),
            {
                'email': 'elena.teacher@edumind.edu',
                'password': 'TeacherStrongPass123!',
                'role': 'teacher',
            },
        )
        self.assertRedirects(login_ok, reverse('dashboard:teacher_dashboard'))
