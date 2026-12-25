from django.conf import settings
from django.db import models
from apps.accounts.models import StudentProfile
from apps.dashboard.models import Subject, Topic


class StudyResource(models.Model):
    """Curated study resource stored in the database (never invented by AI)."""

    class ResourceType(models.TextChoices):
        NOTES = 'notes', 'Study Guide'
        PRACTICE = 'practice', 'Practice Drill'
        VIDEO = 'video', 'Video Lesson'
        SIMULATION = 'simulation', 'Interactive Lab'

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name='study_resources',
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_resources',
    )
    title = models.CharField(max_length=200)
    resource_type = models.CharField(
        max_length=24,
        choices=ResourceType.choices,
        default=ResourceType.NOTES,
    )
    url = models.CharField(max_length=400)
    summary = models.TextField(blank=True)
    estimated_minutes = models.PositiveIntegerField(default=20)
    is_synthetic = models.BooleanField(default=False)

    class Meta:
        ordering = ['subject__name', 'topic__order', 'title']

    def __str__(self):
        return f'{self.subject.code}: {self.title}'


class AgentRun(models.Model):
    """Persistent execution log of one tool-calling Agentic AI workflow."""

    class Status(models.TextChoices):
        RUNNING = 'running', 'Running'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='triggered_agent_runs',
    )
    student = models.ForeignKey(
        StudentProfile,
        on_delete=models.CASCADE,
        related_name='agent_runs',
    )
    goal_prompt = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.RUNNING)
    is_fallback = models.BooleanField(default=False)
    fallback_reason = models.CharField(max_length=300, blank=True)
    error_message = models.TextField(blank=True)
    summary_text = models.TextField(blank=True)
    model_name = models.CharField(max_length=80, default='gemini-2.5-flash')
    step_count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-started_at', '-id']

    def __str__(self):
        mode = 'Fallback' if self.is_fallback else 'Gemini'
        return f'Run #{self.id} ({mode}) -> {self.student.student_code} [{self.status}]'


class AgentStep(models.Model):
    """Individual tool invocation logged during an AgentRun."""

    class Status(models.TextChoices):
        SUCCESS = 'success', 'Success'
        ERROR = 'error', 'Error'

    run = models.ForeignKey(
        AgentRun,
        on_delete=models.CASCADE,
        related_name='steps',
    )
    step_number = models.PositiveIntegerField()
    tool_name = models.CharField(max_length=80)
    input_json = models.JSONField(default=dict, blank=True)
    output_json = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUCCESS)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['step_number', 'id']

    def __str__(self):
        return f'Run #{self.run_id} Step {self.step_number}: {self.tool_name} ({self.status})'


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
    resource = models.ForeignKey(
        StudyResource,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='study_plans',
    )
    agent_run = models.ForeignKey(
        AgentRun,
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
