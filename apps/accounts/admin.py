from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import StudentProfile, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('email', 'username', 'first_name', 'last_name', 'role', 'is_staff')
    list_filter = ('role', 'is_staff', 'is_active')
    search_fields = ('email', 'username', 'first_name', 'last_name')
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            'EduMind Profile',
            {
                'fields': (
                    'role',
                    'academic_track',
                    'target_exam_date',
                    'study_goal',
                    'daily_focus_hours',
                )
            },
        ),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('EduMind Profile', {'fields': ('email', 'role')}),
    )


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('student_code', 'user', 'grade_level', 'section', 'advisor', 'is_synthetic')
    list_filter = ('grade_level', 'section', 'is_synthetic')
    search_fields = ('student_code', 'user__email', 'user__first_name', 'user__last_name')
