from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Custom EduMind AI user supporting explicit Student and Teacher roles."""

    class Role(models.TextChoices):
        STUDENT = 'student', 'Student'
        TEACHER = 'teacher', 'Teacher'

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.STUDENT,
    )
    academic_track = models.CharField(
        max_length=120,
        blank=True,
        default='',
    )
    target_exam_date = models.CharField(
        max_length=60,
        blank=True,
        default='May 12, 2027',
    )
    study_goal = models.TextField(blank=True, default='')
    daily_focus_hours = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=2.5,
    )

    @property
    def is_student(self):
        return self.role == self.Role.STUDENT

    @property
    def is_teacher(self):
        return self.role == self.Role.TEACHER

    @property
    def display_name(self):
        full = self.get_full_name().strip()
        if full:
            return full
        return self.email.split('@')[0] if self.email else self.username

    @property
    def initials(self):
        parts = [p for p in self.display_name.split() if p]
        if len(parts) >= 2:
            return (parts[0][0] + parts[-1][0]).upper()
        return self.display_name[:2].upper() or 'EM'

    @property
    def role_subtitle(self):
        if self.academic_track:
            return self.academic_track
        return 'AP STEM Lead · 4 Classes' if self.is_teacher else 'Grade 11 · AP Track'

    def __str__(self):
        return f'{self.display_name} ({self.get_role_display()})'
