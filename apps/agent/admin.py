from django.contrib import admin
from .models import StudyPlan


@admin.register(StudyPlan)
class StudyPlanAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'subject', 'topic', 'recommended_minutes', 'phase_label', 'status', 'is_synthetic')
    list_filter = ('status', 'phase_label', 'subject', 'is_synthetic')
    search_fields = ('title', 'student__student_code', 'student__user__email')
