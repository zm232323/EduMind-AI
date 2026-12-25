"""Gemini Function-Calling Agent Runner with streaming trace & labeled fallback."""

import time
from typing import Iterator
from django.utils import timezone
from google.genai import types

from apps.accounts.models import StudentProfile
from apps.genai.services import (
    GenAIServiceError,
    create_gemini_client,
    generate_content_with_failover,
    map_gemini_exception,
    sanitize_plain_text,
)
from .models import AgentRun, AgentStep
from .tools import execute_validated_tool


MAX_AGENT_STEPS = 10

SYSTEM_INSTRUCTION = (
    'You are the EduMind AI Academic Diagnostic & Study Planning Agent. '
    'You MUST use the provided function tools step by step to analyze the current student '
    '(already bound from the server session — never ask for or invent a student_id): '
    '1) Call get_student_performance to inspect database records and quiz scores. '
    '2) Call predict_performance_and_risk to obtain ML score prediction and risk classification. '
    '3) Call find_weak_topics to isolate weak topics from quiz answers. '
    '4) Call recommend_resources with the weak topic names to look up verified StudyResource records in the DB (never invent links). '
    '5) Call create_study_plan using the weak topics, available daily_focus_hours, and risk_status. '
    '6) Call save_study_plan passing the exact plan_items returned by create_study_plan. '
    'After save_study_plan succeeds, write a concise, encouraging diagnostic summary citing ONLY observed facts, '
    'predicted score, risk tier, weak topics, and recommended resources.'
)

AGENT_TOOL_DECLARATIONS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name='get_student_performance',
            description='Fetch academic records, study hours, attendance, exam scores, and recent quiz results for the session student.',
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    'limit_records': types.Schema(type=types.Type.INTEGER, description='Max recent academic records to inspect (1-50).'),
                },
            ),
        ),
        types.FunctionDeclaration(
            name='predict_performance_and_risk',
            description='Run the trained scikit-learn ML regression and classification pipelines to predict final exam score and at-risk status.',
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    'include_reasons': types.Schema(type=types.Type.BOOLEAN, description='Include documented risk trigger reasons.'),
                },
            ),
        ),
        types.FunctionDeclaration(
            name='find_weak_topics',
            description='Inspect quiz attempt answers by topic and identify topics scoring below threshold_pct.',
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    'threshold_pct': types.Schema(type=types.Type.INTEGER, description='Accuracy percentage below which a topic is weak (default 80).'),
                },
            ),
        ),
        types.FunctionDeclaration(
            name='recommend_resources',
            description='Look up curated study resources from the SQLite StudyResource table for the specified topic names.',
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    'topic_names': types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING),
                        description='Topic names to match against database resources.',
                    ),
                    'max_per_topic': types.Schema(type=types.Type.INTEGER, description='Max resources per topic (1-4).'),
                },
            ),
        ),
        types.FunctionDeclaration(
            name='create_study_plan',
            description='Build a personalized weekly study plan adapted to weak topics, available study hours, and risk status.',
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    'weak_topics': types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING),
                        description='Weak topic names to prioritize.',
                    ),
                    'available_hours_per_day': types.Schema(type=types.Type.NUMBER, description='Student daily study hours available.'),
                    'risk_status': types.Schema(type=types.Type.STRING, description='ML risk status (High Risk, Watchlist, or Low Risk).'),
                },
            ),
        ),
        types.FunctionDeclaration(
            name='save_study_plan',
            description='Persist the generated weekly study plan items into the StudyPlan database table for the Study Roadmap.',
            parameters=types.Schema(
                type=types.Type.OBJECT,
                required=['plan_items'],
                properties={
                    'replace_previous_agent_tasks': types.Schema(type=types.Type.BOOLEAN),
                    'plan_items': types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(
                            type=types.Type.OBJECT,
                            required=['title', 'phase_label', 'recommended_minutes'],
                            properties={
                                'title': types.Schema(type=types.Type.STRING),
                                'description': types.Schema(type=types.Type.STRING),
                                'phase_label': types.Schema(type=types.Type.STRING),
                                'recommended_minutes': types.Schema(type=types.Type.INTEGER),
                                'subject_code': types.Schema(type=types.Type.STRING),
                                'topic_name': types.Schema(type=types.Type.STRING),
                                'resource_id': types.Schema(type=types.Type.INTEGER),
                            },
                        ),
                    ),
                },
            ),
        ),
    ]
)


def _record_and_run_step(
    *,
    run: AgentRun,
    step_number: int,
    tool_name: str,
    raw_args: dict,
    student_profile: StudentProfile,
) -> tuple[dict, AgentStep, list[dict]]:
    """Execute one validated tool, persist AgentStep in DB, and return streaming events + result."""
    clean_args = raw_args if isinstance(raw_args, dict) else {}
    events = [{
        'type': 'step_started',
        'step_number': step_number,
        'tool_name': tool_name,
        'input': clean_args,
    }]

    t0 = time.perf_counter()
    try:
        output = execute_validated_tool(
            tool_name,
            clean_args,
            student_profile=student_profile,
            agent_run=run,
        )
        status = AgentStep.Status.SUCCESS
    except Exception as exc:
        output = {'error': str(exc)}
        status = AgentStep.Status.ERROR

    elapsed_ms = max(1, int(round((time.perf_counter() - t0) * 1000)))
    step_obj = AgentStep.objects.create(
        run=run,
        step_number=step_number,
        tool_name=tool_name[:80],
        input_json=clean_args,
        output_json=output,
        status=status,
        duration_ms=elapsed_ms,
    )
    events.append({
        'type': 'step_completed',
        'step_number': step_number,
        'tool_name': tool_name,
        'input': clean_args,
        'output': output,
        'status': status,
        'duration_ms': elapsed_ms,
    })
    return output, step_obj, events


def _run_labeled_fallback(
    *,
    run: AgentRun,
    student_profile: StudentProfile,
    reason: str,
) -> Iterator[dict]:
    """Explicitly labeled rule-based fallback invoking all 6 real tools when Gemini API is unavailable."""
    run.is_fallback = True
    run.fallback_reason = sanitize_plain_text(reason)[:300]
    run.save(update_fields=['is_fallback', 'fallback_reason'])

    yield {
        'type': 'fallback_notice',
        'message': f'Rule-Based Fallback active ({run.fallback_reason}). Executing real database & ML tools directly.',
    }

    step_num = 1
    perf_out, _, evs = _record_and_run_step(
        run=run, step_number=step_num, tool_name='get_student_performance', raw_args={'limit_records': 12}, student_profile=student_profile
    )
    for ev in evs:
        yield ev

    step_num += 1
    ml_out, _, evs = _record_and_run_step(
        run=run, step_number=step_num, tool_name='predict_performance_and_risk', raw_args={'include_reasons': True}, student_profile=student_profile
    )
    for ev in evs:
        yield ev

    step_num += 1
    weak_out, _, evs = _record_and_run_step(
        run=run, step_number=step_num, tool_name='find_weak_topics', raw_args={'threshold_pct': 80}, student_profile=student_profile
    )
    for ev in evs:
        yield ev

    weak_names = weak_out.get('weak_topic_names', [])
    step_num += 1
    res_out, _, evs = _record_and_run_step(
        run=run, step_number=step_num, tool_name='recommend_resources', raw_args={'topic_names': weak_names, 'max_per_topic': 2}, student_profile=student_profile
    )
    for ev in evs:
        yield ev

    step_num += 1
    plan_out, _, evs = _record_and_run_step(
        run=run,
        step_number=step_num,
        tool_name='create_study_plan',
        raw_args={
            'weak_topics': weak_names,
            'available_hours_per_day': perf_out.get('daily_focus_hours', 2.5),
            'risk_status': ml_out.get('risk_status', 'Low Risk'),
        },
        student_profile=student_profile,
    )
    for ev in evs:
        yield ev

    step_num += 1
    save_out, _, evs = _record_and_run_step(
        run=run,
        step_number=step_num,
        tool_name='save_study_plan',
        raw_args={
            'plan_items': plan_out.get('plan_items', []),
            'replace_previous_agent_tasks': True,
        },
        student_profile=student_profile,
    )
    for ev in evs:
        yield ev

    pred_score = ml_out.get('predicted_final_score')
    risk_status = ml_out.get('risk_status', 'Low Risk')
    weak_label = ', '.join(weak_names) if weak_names else 'None (<80%)'
    summary = (
        f"[Rule-Based Fallback Summary] {student_profile.user.display_name}: "
        f"Predicted Final Score = {pred_score if pred_score is not None else 'N/A'}% ({risk_status}). "
        f"Weak Topics (<80%): {weak_label}. "
        f"Matched {res_out.get('count', 0)} curated database resource(s) and saved "
        f"{save_out.get('saved_count', 0)} tasks ({plan_out.get('plan_mode')}) to your Study Roadmap."
    )

    run.status = AgentRun.Status.COMPLETED
    run.step_count = step_num
    run.summary_text = summary
    run.completed_at = timezone.now()
    run.save(update_fields=['status', 'step_count', 'summary_text', 'completed_at'])

    yield {
        'type': 'completed',
        'run_id': run.id,
        'is_fallback': True,
        'fallback_reason': run.fallback_reason,
        'summary': summary,
        'step_count': step_num,
        'performance': perf_out,
        'prediction': ml_out,
        'weak_topics': weak_out,
        'resources': res_out,
        'plan': plan_out,
        'saved': save_out,
    }


def stream_agent_workflow(
    *,
    triggered_by,
    student_profile: StudentProfile,
    goal_prompt: str = '',
    allow_fallback: bool = False,
) -> Iterator[dict]:
    """Execute the Gemini tool-calling agent loop and yield live step events as they occur."""
    clean_goal = sanitize_plain_text(
        goal_prompt or (
            'Analyze this student\'s academic performance, ML risk prediction, and weak topics, '
            'recommend real database study resources, and create and save a personalized weekly study plan.'
        )
    )

    run = AgentRun.objects.create(
        triggered_by=triggered_by,
        student=student_profile,
        goal_prompt=clean_goal,
        status=AgentRun.Status.RUNNING,
    )
    yield {
        'type': 'run_started',
        'run_id': run.id,
        'student_name': student_profile.user.display_name,
        'student_code': student_profile.student_code,
    }

    try:
        client, model_name = create_gemini_client()
        run.model_name = model_name
        run.save(update_fields=['model_name'])
    except GenAIServiceError as exc:
        if allow_fallback:
            yield from _run_labeled_fallback(run=run, student_profile=student_profile, reason=exc.user_message)
            return
        run.status = AgentRun.Status.FAILED
        run.error_message = exc.user_message
        run.completed_at = timezone.now()
        run.save(update_fields=['status', 'error_message', 'completed_at'])
        yield {'type': 'error', 'run_id': run.id, 'code': exc.code, 'error': exc.user_message, 'can_fallback': True}
        return

    contents = [types.Content(role='user', parts=[types.Part.from_text(text=clean_goal)])]
    step_count = 0
    latest_outputs = {}
    current_model = model_name

    try:
        while step_count < MAX_AGENT_STEPS:
            response, active_model = generate_content_with_failover(
                client,
                current_model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    tools=[AGENT_TOOL_DECLARATIONS],
                    temperature=0.2,
                ),
                # Stay pinned to the winning model after Turn 1 so Gemini thought_signatures stay valid.
                allow_failover=(step_count == 0),
            )
            current_model = active_model
            if active_model != run.model_name:
                run.model_name = active_model
                run.save(update_fields=['model_name'])

            fn_calls = getattr(response, 'function_calls', None) or []
            if not fn_calls:
                final_summary = sanitize_plain_text(getattr(response, 'text', '') or '')
                if not final_summary:
                    final_summary = 'Agent completed diagnostic analysis and saved the personalized study plan.'
                run.status = AgentRun.Status.COMPLETED
                run.step_count = step_count
                run.summary_text = final_summary
                run.completed_at = timezone.now()
                run.save(update_fields=['status', 'step_count', 'summary_text', 'completed_at'])
                yield {
                    'type': 'completed',
                    'run_id': run.id,
                    'is_fallback': False,
                    'summary': final_summary,
                    'step_count': step_count,
                    'performance': latest_outputs.get('get_student_performance'),
                    'prediction': latest_outputs.get('predict_performance_and_risk'),
                    'weak_topics': latest_outputs.get('find_weak_topics'),
                    'resources': latest_outputs.get('recommend_resources'),
                    'plan': latest_outputs.get('create_study_plan'),
                    'saved': latest_outputs.get('save_study_plan'),
                }
                return

            candidate_content = response.candidates[0].content if getattr(response, 'candidates', None) else None
            tool_response_parts = []
            for call in fn_calls:
                if step_count >= MAX_AGENT_STEPS:
                    break
                step_count += 1
                tool_name = getattr(call, 'name', '')
                raw_args = dict(getattr(call, 'args', {}) or {})

                output, _, evs = _record_and_run_step(
                    run=run,
                    step_number=step_count,
                    tool_name=tool_name,
                    raw_args=raw_args,
                    student_profile=student_profile,
                )
                for ev in evs:
                    yield ev

                latest_outputs[tool_name] = output
                tool_response_parts.append(
                    types.Part.from_function_response(name=tool_name, response=output)
                )

            if candidate_content is not None:
                contents.append(candidate_content)
            contents.append(types.Content(role='tool', parts=tool_response_parts))

        # Step budget exhausted cleanly
        summary = (
            'Agent reached the maximum tool-call step limit '
            f'({MAX_AGENT_STEPS} steps). Review the logged steps above.'
        )
        run.status = AgentRun.Status.COMPLETED
        run.step_count = step_count
        run.summary_text = summary
        run.completed_at = timezone.now()
        run.save(update_fields=['status', 'step_count', 'summary_text', 'completed_at'])
        yield {
            'type': 'completed',
            'run_id': run.id,
            'is_fallback': False,
            'summary': summary,
            'step_count': step_count,
            'performance': latest_outputs.get('get_student_performance'),
            'prediction': latest_outputs.get('predict_performance_and_risk'),
            'weak_topics': latest_outputs.get('find_weak_topics'),
            'resources': latest_outputs.get('recommend_resources'),
            'plan': latest_outputs.get('create_study_plan'),
            'saved': latest_outputs.get('save_study_plan'),
        }
    except Exception as exc:
        err = map_gemini_exception(exc)
        if allow_fallback:
            yield from _run_labeled_fallback(run=run, student_profile=student_profile, reason=err.user_message)
            return
        run.status = AgentRun.Status.FAILED
        run.step_count = step_count
        run.error_message = err.user_message
        run.completed_at = timezone.now()
        run.save(update_fields=['status', 'step_count', 'error_message', 'completed_at'])
        yield {'type': 'error', 'run_id': run.id, 'code': err.code, 'error': err.user_message, 'can_fallback': True}
