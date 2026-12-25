from django.shortcuts import get_object_or_404, redirect, render
from apps.accounts.decorators import student_required, teacher_required
from apps.accounts.models import StudentProfile
from .models import StudyPlan


@student_required
def ai_agent(request):
    """AI Performance Agent screen (Phase 5 tool-calling agent placeholder)."""
    return render(
        request,
        'agent/ai_agent.html',
        {
            'active_nav': 'performance',
            'page_title': 'AI Performance Agent',
            'page_subtitle': 'Autonomous Academic Diagnostic & Recovery Planner (Coming in Phase 5)',
            'aurora_class': 'aurora-radial-agent',
        },
    )


@student_required
def study_roadmap(request):
    """Personalized Study Roadmap backed by the logged-in student's real StudyPlan records."""
    profile, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={'student_code': f'STU-{1000 + request.user.pk}'},
    )

    if request.method == 'POST':
        plan_id = request.POST.get('plan_id')
        if plan_id and plan_id.isdigit():
            plan = get_object_or_404(StudyPlan, id=int(plan_id), student=profile)
            plan.status = (
                StudyPlan.Status.PENDING
                if plan.status == StudyPlan.Status.COMPLETED
                else StudyPlan.Status.COMPLETED
            )
            plan.save(update_fields=['status'])
        return redirect('agent:roadmap')

    plans = list(StudyPlan.objects.filter(student=profile).select_related('subject', 'topic'))
    total_plans = len(plans)
    completed_plans = sum(1 for p in plans if p.status == StudyPlan.Status.COMPLETED)
    progress_pct = round((completed_plans / total_plans) * 100) if total_plans else 0

    return render(
        request,
        'agent/study_roadmap.html',
        {
            'active_nav': 'roadmap',
            'page_title': 'Personalized Study Roadmap',
            'page_subtitle': f'{completed_plans} of {total_plans} Study Milestones Completed',
            'aurora_class': 'aurora-radial-roadmap',
            'plans': plans,
            'total_plans': total_plans,
            'completed_plans': completed_plans,
            'progress_pct': progress_pct,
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
            'page_subtitle': 'Automated Cohort Intervention & Lesson Planner (Coming in Phase 5)',
            'aurora_class': 'aurora-radial-agent',
        },
    )
