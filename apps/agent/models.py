from django.db import models
from apps.accounts.models import StudentProfile
from apps.dashboard.models import Subject, Topic


class StudyPlan(models.Model):
    """Personalized study task or roadmap item assigned to a student."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED = 'completed', 'Completed'

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='study_plans',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_plans',
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_plans',
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    recommended_minutes = models.PositiveIntegerField(default=25)
    phase_label = models.CharField(max_length=40, default='Week 3')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    is_synthetic = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['phase_label', 'id']

    def __str__(self):
        return f'{self.student.student_code}: {self.title} ({self.status})'
