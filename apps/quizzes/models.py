from django.conf import settings
from django.db import models
from django.utils import timezone
from apps.dashboard.models import Subject, Topic


class Quiz(models.Model):
    """Timed quiz assessment created by a teacher."""

    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='quizzes',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_quizzes',
        limit_choices_to={'role': 'teacher'},
    )
    time_limit_minutes = models.PositiveIntegerField(default=20)
    is_published = models.BooleanField(default=True)
    is_synthetic = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', 'id']
        verbose_name_plural = 'Quizzes'

    @property
    def total_points(self):
        return sum(q.points for q in self.questions.all())

    def __str__(self):
        return f'{self.title} ({self.subject.code})'


class Question(models.Model):
    """Multiple-choice question linked to a quiz and optional curriculum topic."""

    class Difficulty(models.TextChoices):
        EASY = 'easy', 'Easy'
        MEDIUM = 'medium', 'Medium'
        HARD = 'hard', 'Hard'

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name='questions',
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='questions',
    )
    prompt = models.TextField()
    difficulty = models.CharField(
        max_length=16,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
    )
    points = models.PositiveIntegerField(default=1)
    explanation = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'Q{self.order}: {self.prompt[:60]}'


class Option(models.Model):
    """Answer choice for a Question."""

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='options',
    )
    text = models.CharField(max_length=400)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f'{self.text[:50]} ({"Correct" if self.is_correct else "Choice"})'


class QuizAttempt(models.Model):
    """Server-timed quiz attempt by a single student."""

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name='attempts',
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='quiz_attempts',
        limit_choices_to={'role': 'student'},
    )
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    max_score = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    timed_out = models.BooleanField(default=False)
    is_completed = models.BooleanField(default=False)
    is_synthetic = models.BooleanField(default=False)

    class Meta:
        ordering = ['-started_at', '-id']

    @property
    def remaining_seconds(self):
        if self.is_completed:
            return 0
        delta = int((self.expires_at - timezone.now()).total_seconds())
        return max(0, delta)

    @property
    def duration_display(self):
        end = self.submitted_at or timezone.now()
        secs = max(0, int((end - self.started_at).total_seconds()))
        mins, rem = divmod(secs, 60)
        return f'{mins:02d}:{rem:02d}'

    def __str__(self):
        return f'{self.student.display_name} · {self.quiz.title} ({self.percentage}%)'


class AttemptAnswer(models.Model):
    """Student's selected option for one question within a QuizAttempt."""

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name='answers',
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='attempt_answers',
    )
    selected_option = models.ForeignKey(
        Option,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='selected_in_answers',
    )
    is_correct = models.BooleanField(default=False)
    points_earned = models.DecimalField(max_digits=6, decimal_places=2, default=0)

    class Meta:
        unique_together = ('attempt', 'question')
        ordering = ['question__order', 'id']

    def __str__(self):
        return f'{self.attempt_id} · Q{self.question_id} ({"OK" if self.is_correct else "Wrong"})'
