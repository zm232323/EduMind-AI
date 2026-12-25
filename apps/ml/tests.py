from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from apps.ml.services import get_ml_metadata, predict_student_performance

User = get_user_model()


class MachineLearningIntegrationTests(TestCase):
    def test_saved_ml_models_and_risk_rules(self):
        meta = get_ml_metadata()
        self.assertTrue(meta.get('best_regressor'))
        self.assertTrue(meta.get('best_classifier'))
        self.assertGreaterEqual(len(meta.get('regression_comparison', [])), 3)
        self.assertGreaterEqual(len(meta.get('classification_comparison', [])), 3)

        # High-risk synthetic profile
        low_recs = [
            SimpleNamespace(
                recorded_date=date.today(),
                id=1,
                study_hours=Decimal('1.5'),
                attendance_rate=Decimal('70.0'),
                assignment_score=Decimal('52.0'),
                exam_score=Decimal('50.0'),
            )
        ]
        low_pred = predict_student_performance(low_recs)
        self.assertTrue(low_pred['has_data'])
        self.assertEqual(low_pred['risk_tier'], 'high')
        self.assertEqual(low_pred['risk_status'], 'High Risk')

        # Low-risk synthetic profile
        high_recs = [
            SimpleNamespace(
                recorded_date=date.today(),
                id=2,
                study_hours=Decimal('6.5'),
                attendance_rate=Decimal('98.0'),
                assignment_score=Decimal('95.0'),
                exam_score=Decimal('94.0'),
            )
        ]
        high_pred = predict_student_performance(high_recs)
        self.assertTrue(high_pred['has_data'])
        self.assertEqual(high_pred['risk_tier'], 'low')
        self.assertEqual(high_pred['risk_status'], 'Low Risk')
        self.assertGreater(high_pred['predicted_score'], 85.0)

    def test_teacher_ml_analytics_view_displays_metrics(self):
        teacher = User.objects.create_user(
            username='ml_teacher@edumind.edu',
            email='ml_teacher@edumind.edu',
            password='TeacherPass123!',
            role=User.Role.TEACHER,
        )
        self.client.force_login(teacher)
        resp = self.client.get(reverse('ml:analytics'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Regression Model Comparison')
        self.assertContains(resp, 'At-Risk Recall')
        self.assertContains(resp, 'Test Confusion Matrix')
