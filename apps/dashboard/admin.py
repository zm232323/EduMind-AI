from django.contrib import admin
from .models import AcademicRecord, Subject, Topic


class TopicInline(admin.TabularInline):
    model = Topic
    extra = 1


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'teacher', 'is_synthetic')
    list_filter = ('is_synthetic',)
    search_fields = ('code', 'name')
    inlines = [TopicInline]


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = ('name', 'subject', 'order')
    list_filter = ('subject',)
    search_fields = ('name', 'subject__name')


@admin.register(AcademicRecord)
class AcademicRecordAdmin(admin.ModelAdmin):
    list_display = (
        'student',
        'subject',
        'week_label',
        'recorded_date',
        'study_hours',
        'attendance_rate',
        'assignment_score',
        'exam_score',
        'is_synthetic',
    )
    list_filter = ('subject', 'week_label', 'is_synthetic')
    search_fields = ('student__student_code', 'student__user__email', 'subject__name')
