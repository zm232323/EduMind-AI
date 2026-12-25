from django.conf import settings
from django.db import models
from apps.dashboard.models import Subject, Topic
from apps.quizzes.models import Quiz


class GeneratedStudyContent(models.Model):
    """Persisted Generative AI study material generated for a user."""

    class FeatureType(models.TextChoices):
        NOTES = 'notes', 'Topic Study Notes'
        MCQS = 'mcqs', 'Practice MCQs'
        EXPLAIN = 'explain', 'Simple Explanation'
        SUMMARY = 'summary', 'Text Summary'
        QA = 'qa', 'Student Question & Answer'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='genai_contents',
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='genai_contents',
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='genai_contents',
    )
    feature_type = models.CharField(max_length=20, choices=FeatureType.choices)
    title = models.CharField(max_length=200)
    prompt_input = models.TextField()
    rendered_html = models.TextField(blank=True)
    plain_text = models.TextField(blank=True)
    structured_json = models.JSONField(default=dict, blank=True)
    model_name = models.CharField(max_length=80, default='gemini-2.5-flash')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'{self.get_feature_type_display()}: {self.title[:50]}'


class TeacherGeneratedQuizDraft(models.Model):
    """Structured AI-generated MCQ batch awaiting teacher review before saving to a Quiz."""

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='genai_quiz_drafts',
        limit_choices_to={'role': 'teacher'},
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='genai_quiz_drafts',
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='genai_quiz_drafts',
    )
    topic_label = models.CharField(max_length=200)
    difficulty = models.CharField(max_length=16, default='medium')
    questions_json = models.JSONField(default=list)
    saved_quiz = models.ForeignKey(
        Quiz,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='genai_drafts',
    )
    model_name = models.CharField(max_length=80, default='gemini-2.5-flash')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', '-id']

    def __str__(self):
        return f'MCQ Draft ({self.topic_label}) by {self.teacher.display_name}'
