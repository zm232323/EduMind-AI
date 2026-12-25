from django.contrib import admin
from .models import GeneratedStudyContent, TeacherGeneratedQuizDraft


@admin.register(GeneratedStudyContent)
class GeneratedStudyContentAdmin(admin.ModelAdmin):
    list_display = ('title', 'feature_type', 'user', 'subject', 'topic', 'model_name', 'created_at')
    list_filter = ('feature_type', 'model_name', 'subject')
    search_fields = ('title', 'prompt_input', 'plain_text', 'user__email')
    readonly_fields = ('created_at',)


@admin.register(TeacherGeneratedQuizDraft)
class TeacherGeneratedQuizDraftAdmin(admin.ModelAdmin):
    list_display = ('topic_label', 'teacher', 'subject', 'difficulty', 'saved_quiz', 'created_at')
    list_filter = ('difficulty', 'subject')
    search_fields = ('topic_label', 'teacher__email')
    readonly_fields = ('created_at', 'updated_at')
