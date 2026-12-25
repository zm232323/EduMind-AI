from django.shortcuts import render
from apps.accounts.decorators import student_required, teacher_required


@student_required
def ai_agent(request):
    """AI Performance Agent screen for students."""
    return render(
        request,
        'agent/ai_agent.html',
        {
            'active_nav': 'performance',
            'page_title': 'AI Performance Agent',
            'page_subtitle': 'Autonomous Academic Diagnostic & Recovery Planner (Sample Data)',
            'aurora_class': 'aurora-radial-agent',
        },
    )


@student_required
def study_roadmap(request):
    """Personalized Study Roadmap screen for students."""
    return render(
        request,
        'agent/study_roadmap.html',
        {
            'active_nav': 'roadmap',
            'page_title': 'Personalized Study Roadmap',
            'page_subtitle': 'AP Finals Sprint · 4-Week Adaptive Schedule (Sample Data)',
            'aurora_class': 'aurora-radial-roadmap',
        },
    )


@teacher_required
def teacher_curriculum(request):
    """Placeholder Teacher AI Curriculum Agent view (Phase 5 integration)."""
    return render(
        request,
        'agent/teacher_curriculum.html',
        {
            'active_nav': 'curriculum',
            'page_title': 'AI Curriculum Agent',
            'page_subtitle': 'Automated Cohort Intervention & Lesson Planner (Sample Placeholder)',
            'aurora_class': 'aurora-radial-agent',
        },
    )
