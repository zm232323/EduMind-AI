from django.contrib import admin
from .models import AgentRun, AgentStep, StudyPlan, StudyResource


@admin.register(StudyResource)
class StudyResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject', 'topic', 'resource_type', 'estimated_minutes', 'is_synthetic')
    list_filter = ('resource_type', 'subject', 'is_synthetic')
    search_fields = ('title', 'summary', 'url')


class AgentStepInline(admin.TabularInline):
    model = AgentStep
    extra = 0
    readonly_fields = ('step_number', 'tool_name', 'input_json', 'output_json', 'status', 'duration_ms', 'created_at')


@admin.register(AgentRun)
class AgentRunAdmin(admin.ModelAdmin):
    list_display = ('id', 'student', 'triggered_by', 'status', 'is_fallback', 'step_count', 'started_at')
    list_filter = ('status', 'is_fallback', 'model_name')
    search_fields = ('student__student_code', 'student__user__email', 'summary_text')
    readonly_fields = ('started_at', 'completed_at')
    inlines = [AgentStepInline]


@admin.register(StudyPlan)
class StudyPlanAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'subject', 'topic', 'recommended_minutes', 'phase_label', 'status', 'is_synthetic')
    list_filter = ('status', 'phase_label', 'subject', 'is_synthetic')
    search_fields = ('title', 'student__student_code', 'student__user__email')
