from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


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


class StudentProfile(models.Model):
    """Academic profile for a student user."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='student_profile',
    )
    student_code = models.CharField(max_length=24, unique=True)
    grade_level = models.CharField(max_length=50, default='Grade 11')
    section = models.CharField(max_length=80, default='AP STEM · Sec 1')
    advisor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advised_students',
        limit_choices_to={'role': User.Role.TEACHER},
    )
    is_synthetic = models.BooleanField(
        default=False,
        help_text='True when created by the synthetic seed_demo command.',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.display_name} ({self.student_code})'


@receiver(post_save, sender=User)
def ensure_student_profile(sender, instance, created, **kwargs):
    """Automatically provision a StudentProfile when a student User is created."""
    if instance.is_student and not hasattr(instance, 'student_profile'):
        StudentProfile.objects.get_or_create(
            user=instance,
            defaults={'student_code': f'STU-{1000 + instance.pk}'},
        )
