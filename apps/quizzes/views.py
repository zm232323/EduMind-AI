from django.shortcuts import render
from apps.accounts.decorators import student_required, teacher_required
from apps.dashboard.placeholder_data import QUIZZES_PLACEHOLDER


@student_required
def quiz_list(request):
    """Adaptive Quizzes & Handwritten Scans list for students."""
    return render(
        request,
        'quizzes/quiz_list.html',
        {
            'active_nav': 'quizzes',
            'page_title': 'Adaptive Quizzes & Scans',
            'page_subtitle': 'AI-Graded Practice Sets · Handwritten OCR Enabled (Sample Data)',
            'aurora_class': 'aurora-radial-quiz',
            'quizzes': QUIZZES_PLACEHOLDER,
        },
    )


@student_required
def quiz_take(request, quiz_id=1):
    """Active Quiz & Handwritten Upload screen for students."""
    quiz = next((q for q in QUIZZES_PLACEHOLDER if q['id'] == quiz_id), QUIZZES_PLACEHOLDER[0])
    return render(
        request,
        'quizzes/quiz_take.html',
        {
            'active_nav': 'quizzes',
            'page_title': quiz['title'],
            'page_subtitle': f"{quiz['subject']} · AI-Proctored & Handwritten OCR (Sample Data)",
            'aurora_class': 'aurora-radial-active-quiz',
            'quiz': quiz,
        },
    )


@student_required
def quiz_result(request, quiz_id=1):
    """Quiz Results & Topic Diagnosis screen for students."""
    quiz = next((q for q in QUIZZES_PLACEHOLDER if q['id'] == quiz_id), QUIZZES_PLACEHOLDER[0])
    return render(
        request,
        'quizzes/quiz_result.html',
        {
            'active_nav': 'quizzes',
            'page_title': 'Quiz Results & Diagnosis',
            'page_subtitle': f"{quiz['subject']} · {quiz['title']} (Sample Data)",
            'aurora_class': 'aurora-radial-result',
            'quiz': quiz,
        },
    )


@teacher_required
def quiz_manage(request):
    """Quiz Management & Studio screen for teachers."""
    return render(
        request,
        'quizzes/quiz_management.html',
        {
            'active_nav': 'quiz_manage',
            'page_title': 'Quiz Management & Studio',
            'page_subtitle': 'Create, Edit, Delete & AI-Generate Assessments (Sample Data)',
            'aurora_class': 'aurora-radial-mgmt',
            'quizzes': QUIZZES_PLACEHOLDER[:3],
        },
    )
