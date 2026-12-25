from django.conf import settings
from django.db import models
from apps.accounts.models import StudentProfile


class Subject(models.Model):
    """Academic course/subject taught on EduMind AI."""

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=24, unique=True)
    description = models.TextField(blank=True)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='taught_subjects',
        limit_choices_to={'role': 'teacher'},
    )
    is_synthetic = models.BooleanField(default=False)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.code})'


class Topic(models.Model):
    """Granular curriculum topic belonging to a Subject."""

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='topics',
    )
    name = models.CharField(max_length=140)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ('subject', 'name')
        ordering = ['subject', 'order', 'name']

    def __str__(self):
        return f'{self.subject.code}: {self.name}'


class AcademicRecord(models.Model):
    """Weekly or periodic academic telemetry record for a student and subject."""

    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='academic_records',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='academic_records',
    )
    recorded_date = models.DateField()
    week_label = models.CharField(max_length=24, default='Wk 1')
    study_hours = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    attendance_rate = models.DecimalField(max_digits=5, decimal_places=2, default=100)
    assignment_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    exam_score = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    is_synthetic = models.BooleanField(default=False)

    class Meta:
        ordering = ['recorded_date', 'id']

    def __str__(self):
        return f'{self.student.student_code} · {self.subject.code} · {self.week_label}'
