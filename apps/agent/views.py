import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.decorators import student_required, teacher_required
from apps.accounts.models import StudentProfile, User
from .models import AgentRun, StudyPlan, StudyResource
from .runner import stream_agent_workflow
from .tools import ensure_study_resources_seeded


def _serialize_run(run: AgentRun) -> dict:
    return {
        'id': run.id,
        'student_name': run.student.user.display_name,
        'student_code': run.student.student_code,
        'status': run.status,
        'is_fallback': run.is_fallback,
        'fallback_reason': run.fallback_reason,
        'error_message': run.error_message,
        'summary_text': run.summary_text,
        'model_name': run.model_name,
        'step_count': run.step_count,
        'started_at': run.started_at.strftime('%b %d, %Y %H:%M'),
        'steps': [
            {
                'step_number': s.step_number,
                'tool_name': s.tool_name,
                'input': s.input_json,
                'output': s.output_json,
                'status': s.status,
                'duration_ms': s.duration_ms,
            }
            for s in run.steps.all()
        ],
    }


@student_required
def ai_agent(request):
    """Student AI Performance & Study Planning Agent workspace."""
    ensure_study_resources_seeded()
    profile, _ = StudentProfile.objects.get_or_create(
        user=request.user,
        defaults={'student_code': f'STU-{1000 + request.user.pk}'},
    )
    recent_runs = list(
        AgentRun.objects.filter(student=profile)
        .prefetch_related('steps')
        .order_by('-started_at', '-id')[:10]
    )
    latest_run = recent_runs[0] if recent_runs else None

    return render(
        request,
        'agent/ai_agent.html',
        {
            'active_nav': 'performance',
            'page_title': 'AI Diagnostic & Planning Agent',
            'page_subtitle': 'Autonomous 6-Tool Gemini Function-Calling Academic Planner',
            'aurora_class': 'aurora-radial-agent',
            'student_profile': profile,
            'recent_runs': recent_runs,
            'latest_run_json': _serialize_run(latest_run) if latest_run else None,
            'resource_count': StudyResource.objects.count(),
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

    plans = list(
        StudyPlan.objects.filter(student=profile)
        .select_related('subject', 'topic', 'resource', 'agent_run')
        .order_by('-created_at', 'phase_label', 'id')
    )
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
    """Teacher AI Intervention Agent — run the 6-tool agent for any enrolled student."""
    ensure_study_resources_seeded()
    students = list(
        StudentProfile.objects.filter(user__role=User.Role.STUDENT)
        .select_related('user')
        .order_by('user__first_name', 'user__email')
    )
    recent_runs = list(
        AgentRun.objects.filter(triggered_by=request.user)
        .select_related('student__user')
        .prefetch_related('steps')
        .order_by('-started_at', '-id')[:12]
    )
    latest_run = recent_runs[0] if recent_runs else None

    return render(
        request,
        'agent/teacher_curriculum.html',
        {
            'active_nav': 'curriculum',
            'page_title': 'AI Curriculum & Intervention Agent',
            'page_subtitle': 'Run Multi-Tool Student Diagnostics & Assign Personalized Recovery Plans',
            'aurora_class': 'aurora-radial-agent',
            'students': students,
            'recent_runs': recent_runs,
            'latest_run_json': _serialize_run(latest_run) if latest_run else None,
        },
    )


@login_required
@require_POST
def run_agent_stream(request):
    """Stream real-time NDJSON events as the tool-calling agent runs each step."""
    try:
        payload = json.loads(request.body.decode('utf-8')) if request.content_type == 'application/json' else request.POST
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)

    goal_prompt = (payload.get('goal_prompt') or '').strip()
    raw_fallback = payload.get('allow_fallback', False)
    allow_fallback = raw_fallback in (True, 'true', 'True', '1', 'on')

    if request.user.is_student:
        # Student ID ALWAYS comes from logged-in session; ignore any client-supplied student_id.
        student_profile, _ = StudentProfile.objects.get_or_create(
            user=request.user,
            defaults={'student_code': f'STU-{1000 + request.user.pk}'},
        )
    elif request.user.is_teacher:
        student_id = str(payload.get('student_id') or '').strip()
        if not student_id.isdigit():
            return JsonResponse({'error': 'Please choose a student before running the agent.'}, status=400)
        student_profile = StudentProfile.objects.filter(
            id=int(student_id),
            user__role=User.Role.STUDENT,
        ).select_related('user').first()
        if not student_profile:
            return JsonResponse({'error': 'Selected student account was not found.'}, status=404)
    else:
        return JsonResponse({'error': 'Unauthorized role for AI agent.'}, status=403)

    def event_stream():
        for event in stream_agent_workflow(
            triggered_by=request.user,
            student_profile=student_profile,
            goal_prompt=goal_prompt,
            allow_fallback=allow_fallback,
        ):
            yield json.dumps(event) + '\n'

    response = StreamingHttpResponse(event_stream(), content_type='application/x-ndjson')
    response['Cache-Control'] = 'no-cache'
    response['X-Accel-Buffering'] = 'no'
    return response


@login_required
@require_GET
def agent_run_detail(request, run_id):
    """Retrieve a persisted AgentRun and all logged AgentStep records."""
    if request.user.is_teacher:
        run = get_object_or_404(AgentRun.objects.prefetch_related('steps'), id=run_id)
    else:
        run = get_object_or_404(
            AgentRun.objects.prefetch_related('steps'),
            id=run_id,
            student__user=request.user,
        )
    return JsonResponse({'run': _serialize_run(run)}, status=200)
