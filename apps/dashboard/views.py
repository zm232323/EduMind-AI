from pathlib import Path
from django.conf import settings
from django.shortcuts import render
from apps.accounts.decorators import student_required, teacher_required
from .placeholder_data import STUDENT_PLACEHOLDER_DATA, TEACHER_STUDENTS_PLACEHOLDER


def home(request):
    """Render the EduMind AI landing page at '/'."""
    brain_glb_exists = (Path(settings.BASE_DIR) / 'static' / '3d' / 'brain.glb').is_file()
    return render(
        request,
        'dashboard/landing.html',
        {'has_brain_glb': brain_glb_exists},
    )


@student_required
def student_dashboard(request):
    """Student Overview dashboard (Phase 2 placeholder data)."""
    return render(
        request,
        'dashboard/student_dashboard.html',
        {
            'active_nav': 'overview',
            'page_title': f'Welcome back, {request.user.display_name.split()[0]}',
            'page_subtitle': STUDENT_PLACEHOLDER_DATA['semester_label'],
            'aurora_class': 'aurora-radial-dash',
            'student_data': STUDENT_PLACEHOLDER_DATA,
        },
    )


@teacher_required
def teacher_dashboard(request):
    """Teacher Command Center dashboard (Phase 2 placeholder data)."""
    return render(
        request,
        'dashboard/teacher_dashboard.html',
        {
            'active_nav': 'overview',
            'page_title': 'Teacher Command Center',
            'page_subtitle': 'AP Calculus BC & Physics C · 112 Students (Sample Data)',
            'aurora_class': 'aurora-radial-teacher',
            'students': TEACHER_STUDENTS_PLACEHOLDER,
        },
    )


@teacher_required
def student_detail(request, student_id=2049):
    """Individual Student Detail & Risk Diagnosis view for teachers."""
    student = next(
        (s for s in TEACHER_STUDENTS_PLACEHOLDER if s['id'] == student_id),
        TEACHER_STUDENTS_PLACEHOLDER[0],
    )
    return render(
        request,
        'dashboard/student_detail.html',
        {
            'active_nav': 'student_detail',
            'page_title': student['name'],
            'page_subtitle': f"ID #{student['id']} · {student['section']} (Sample Data)",
            'aurora_class': 'aurora-radial-detail',
            'student': student,
        },
    )
