from django.contrib import admin
from .models import AttemptAnswer, Option, Question, Quiz, QuizAttempt


class OptionInline(admin.TabularInline):
    model = Option
    extra = 4


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = ('title', 'subject', 'created_by', 'time_limit_minutes', 'is_published', 'is_synthetic')
    list_filter = ('subject', 'is_published', 'is_synthetic')
    search_fields = ('title', 'subject__name')
    inlines = [QuestionInline]


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('prompt', 'quiz', 'topic', 'difficulty', 'points', 'order')
    list_filter = ('quiz', 'difficulty', 'topic')
    search_fields = ('prompt',)
    inlines = [OptionInline]


@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    list_display = ('text', 'question', 'is_correct', 'order')
    list_filter = ('is_correct',)


class AttemptAnswerInline(admin.TabularInline):
    model = AttemptAnswer
    extra = 0
    readonly_fields = ('question', 'selected_option', 'is_correct', 'points_earned')


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ('student', 'quiz', 'score', 'max_score', 'percentage', 'timed_out', 'is_completed', 'is_synthetic')
    list_filter = ('quiz', 'timed_out', 'is_completed', 'is_synthetic')
    search_fields = ('student__email', 'quiz__title')
    inlines = [AttemptAnswerInline]


@admin.register(AttemptAnswer)
class AttemptAnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'selected_option', 'is_correct', 'points_earned')
    list_filter = ('is_correct',)
