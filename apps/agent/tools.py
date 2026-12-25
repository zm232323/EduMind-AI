"""Six real, database-backed & ML-backed Python tools for the EduMind AI Agent."""

from typing import Any, List, Optional
from django.db import transaction
from pydantic import BaseModel, Field, ValidationError, field_validator

from apps.accounts.models import StudentProfile
from apps.dashboard.models import AcademicRecord, Subject, Topic
from apps.genai.services import sanitize_plain_text
from apps.ml.services import predict_student_performance
from apps.quizzes.models import AttemptAnswer, QuizAttempt
from .models import AgentRun, StudyPlan, StudyResource


# ---------------------------------------------------------------------------
# Strict Pydantic Argument Validators (student_profile always comes from session)
# ---------------------------------------------------------------------------

class GetPerformanceArgs(BaseModel):
    limit_records: int = Field(default=12, ge=1, le=50)


class PredictRiskArgs(BaseModel):
    include_reasons: bool = True


class FindWeakTopicsArgs(BaseModel):
    threshold_pct: int = Field(default=80, ge=40, le=95)


class RecommendResourcesArgs(BaseModel):
    topic_names: List[str] = Field(default_factory=list, max_length=8)
    max_per_topic: int = Field(default=2, ge=1, le=4)

    @field_validator('topic_names')
    @classmethod
    def _clean_topics(cls, items: List[str]) -> List[str]:
        return [sanitize_plain_text(t) for t in items if sanitize_plain_text(t)]


class CreateStudyPlanArgs(BaseModel):
    weak_topics: List[str] = Field(default_factory=list, max_length=8)
    available_hours_per_day: Optional[float] = Field(default=None, ge=0.5, le=10.0)
    risk_status: str = Field(default='Low Risk', max_length=40)

    @field_validator('weak_topics')
    @classmethod
    def _clean_weak(cls, items: List[str]) -> List[str]:
        return [sanitize_plain_text(t) for t in items if sanitize_plain_text(t)]


class PlanTaskItem(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default='', max_length=600)
    phase_label: str = Field(default='Day 1', max_length=40)
    recommended_minutes: int = Field(default=30, ge=10, le=180)
    subject_code: str = Field(default='', max_length=24)
    topic_name: str = Field(default='', max_length=140)
    resource_id: Optional[int] = None

    @field_validator('title', 'description', 'phase_label', 'subject_code', 'topic_name')
    @classmethod
    def _clean_fields(cls, v: str) -> str:
        return sanitize_plain_text(v)


class SaveStudyPlanArgs(BaseModel):
    plan_items: List[PlanTaskItem] = Field(min_length=1, max_length=10)
    replace_previous_agent_tasks: bool = True


# ---------------------------------------------------------------------------
# Curated DB Resource Seeder (ensures real DB StudyResource rows exist)
# ---------------------------------------------------------------------------

def ensure_study_resources_seeded() -> int:
    """Populate curated StudyResource records in SQLite for existing Subjects/Topics if missing."""
    created_count = 0
    for topic in Topic.objects.select_related('subject').all():
        subj = topic.subject
        specs = [
            (
                f'{topic.name} — Core Study Guide',
                StudyResource.ResourceType.NOTES,
                f'/genai/assistant/?topic={topic.id}',
                f'Review structured concepts, formulas, and common pitfalls for {topic.name} ({subj.name}).',
                20,
            ),
            (
                f'{subj.code}: {topic.name} Practice Quiz Bank',
                StudyResource.ResourceType.PRACTICE,
                '/quizzes/',
                f'Timed diagnostic MCQ practice targeting {topic.name} mastery.',
                25,
            ),
        ]
        for title, r_type, url, summary, mins in specs:
            _, created = StudyResource.objects.get_or_create(
                subject=subj,
                topic=topic,
                title=title,
                defaults={
                    'resource_type': r_type,
                    'url': url,
                    'summary': summary,
                    'estimated_minutes': mins,
                    'is_synthetic': True,
                },
            )
            if created:
                created_count += 1
    return created_count


# ---------------------------------------------------------------------------
# 6 Real Agent Tools
# ---------------------------------------------------------------------------

def tool_get_student_performance(student_profile: StudentProfile, args: dict) -> dict:
    """1. Fetch real AcademicRecord summaries and completed QuizAttempt scores from SQLite."""
    parsed = GetPerformanceArgs.model_validate(args or {})
    records = list(
        AcademicRecord.objects.filter(student=student_profile)
        .select_related('subject')
        .order_by('-recorded_date', '-id')[: parsed.limit_records]
    )
    attempts = list(
        QuizAttempt.objects.filter(student=student_profile.user, is_completed=True)
        .select_related('quiz', 'quiz__subject')
        .order_by('-submitted_at', '-id')[:10]
    )

    if records:
        avg_study = round(sum(float(r.study_hours) for r in records) / len(records), 2)
        avg_attendance = round(sum(float(r.attendance_rate) for r in records) / len(records), 1)
        avg_assignment = round(sum(float(r.assignment_score) for r in records) / len(records), 1)
        avg_exam = round(sum(float(r.exam_score) for r in records) / len(records), 1)
    else:
        avg_study = avg_attendance = avg_assignment = avg_exam = 0.0

    quiz_history = [
        {
            'quiz_title': att.quiz.title,
            'subject_code': att.quiz.subject.code,
            'percentage': float(att.percentage),
            'timed_out': att.timed_out,
        }
        for att in attempts
    ]
    avg_quiz = round(sum(q['percentage'] for q in quiz_history) / len(quiz_history), 1) if quiz_history else None

    return {
        'student_name': student_profile.user.display_name,
        'student_code': student_profile.student_code,
        'daily_focus_hours': float(student_profile.user.daily_focus_hours),
        'academic_records_count': len(records),
        'averages': {
            'study_hours_per_record': avg_study,
            'attendance_rate_pct': avg_attendance,
            'assignment_score_pct': avg_assignment,
            'exam_score_pct': avg_exam,
            'quiz_average_pct': avg_quiz,
        },
        'recent_quizzes': quiz_history[:5],
    }


def tool_predict_performance_and_risk(student_profile: StudentProfile, args: dict) -> dict:
    """2. Run the trained Phase 4 scikit-learn Pipelines on the student's AcademicRecords."""
    parsed = PredictRiskArgs.model_validate(args or {})
    records = AcademicRecord.objects.filter(student=student_profile).order_by('recorded_date', 'id')
    pred = predict_student_performance(records)
    result = {
        'has_data': pred['has_data'],
        'predicted_final_score': pred['predicted_score'],
        'predicted_category': pred['predicted_category'],
        'at_risk_probability_pct': pred['at_risk_probability'],
        'risk_status': pred['risk_status'],
        'risk_tier': pred['risk_tier'],
    }
    if parsed.include_reasons:
        result['reasons'] = pred['reasons']
    return result


def tool_find_weak_topics(student_profile: StudentProfile, args: dict) -> dict:
    """3. Aggregate AttemptAnswers per Topic to identify weak areas (< threshold_pct) & strong areas."""
    parsed = FindWeakTopicsArgs.model_validate(args or {})
    answers = list(
        AttemptAnswer.objects.filter(
            attempt__student=student_profile.user,
            attempt__is_completed=True,
        ).select_related('question__topic', 'question__quiz__subject')
    )

    stats = {}
    for ans in answers:
        topic_obj = ans.question.topic
        subj_obj = topic_obj.subject if topic_obj else ans.question.quiz.subject
        t_name = topic_obj.name if topic_obj else subj_obj.name
        key = (subj_obj.code, subj_obj.name, t_name)
        bucket = stats.setdefault(
            key,
            {
                'subject_code': subj_obj.code,
                'subject_name': subj_obj.name,
                'topic_name': t_name,
                'total': 0,
                'correct': 0,
            },
        )
        bucket['total'] += 1
        if ans.is_correct:
            bucket['correct'] += 1

    weak_topics = []
    strong_topics = []
    for entry in stats.values():
        acc = round((entry['correct'] / entry['total']) * 100, 1) if entry['total'] else 0.0
        row = {**entry, 'accuracy_pct': acc}
        if acc < parsed.threshold_pct:
            weak_topics.append(row)
        else:
            strong_topics.append(row)

    # Also inspect low-scoring AcademicRecord subjects when no quiz answers exist for a struggling subject
    if not weak_topics:
        low_recs = (
            AcademicRecord.objects.filter(student=student_profile, exam_score__lt=parsed.threshold_pct)
            .select_related('subject')
            .order_by('exam_score')[:3]
        )
        seen = set()
        for rec in low_recs:
            first_topic = rec.subject.topics.first()
            t_name = first_topic.name if first_topic else rec.subject.name
            if t_name in seen:
                continue
            seen.add(t_name)
            weak_topics.append({
                'subject_code': rec.subject.code,
                'subject_name': rec.subject.name,
                'topic_name': t_name,
                'total': 1,
                'correct': 0,
                'accuracy_pct': float(rec.exam_score),
            })

    weak_topics.sort(key=lambda x: x['accuracy_pct'])
    strong_topics.sort(key=lambda x: x['accuracy_pct'], reverse=True)
    return {
        'threshold_pct': parsed.threshold_pct,
        'weak_topics': weak_topics,
        'strong_topics': strong_topics,
        'weak_topic_names': [w['topic_name'] for w in weak_topics],
    }


def tool_recommend_resources(student_profile: StudentProfile, args: dict) -> dict:
    """4. Fetch genuine study resources from the StudyResource DB table (never invented URLs)."""
    parsed = RecommendResourcesArgs.model_validate(args or {})
    ensure_study_resources_seeded()

    matched = []
    seen_ids = set()
    for t_name in parsed.topic_names:
        qs = StudyResource.objects.filter(topic__name__icontains=t_name).select_related('subject', 'topic')[: parsed.max_per_topic]
        for res in qs:
            if res.id in seen_ids:
                continue
            seen_ids.add(res.id)
            matched.append({
                'resource_id': res.id,
                'title': res.title,
                'resource_type': res.get_resource_type_display(),
                'subject_code': res.subject.code,
                'topic_name': res.topic.name if res.topic else res.subject.name,
                'url': res.url,
                'estimated_minutes': res.estimated_minutes,
            })

    if not matched:
        # Fallback for strong students without weak topics: select enrichment resources from DB
        for res in StudyResource.objects.select_related('subject', 'topic').order_by('id')[:3]:
            matched.append({
                'resource_id': res.id,
                'title': res.title,
                'resource_type': res.get_resource_type_display(),
                'subject_code': res.subject.code,
                'topic_name': res.topic.name if res.topic else res.subject.name,
                'url': res.url,
                'estimated_minutes': res.estimated_minutes,
            })

    return {'resources': matched, 'count': len(matched)}


def tool_create_study_plan(student_profile: StudentProfile, args: dict) -> dict:
    """5. Build a tailored weekly study plan adapted to risk level, weak topics, and daily hours."""
    parsed = CreateStudyPlanArgs.model_validate(args or {})
    ensure_study_resources_seeded()

    hours_per_day = parsed.available_hours_per_day or float(student_profile.user.daily_focus_hours or 2.5)
    daily_minutes_cap = max(30, min(240, int(round(hours_per_day * 60))))
    risk_lower = parsed.risk_status.lower()
    is_intensive = ('high' in risk_lower) or ('watch' in risk_lower) or (len(parsed.weak_topics) >= 3)

    # Query DB weak topics if none passed explicitly
    weak_names = list(parsed.weak_topics)
    if not weak_names:
        weak_info = tool_find_weak_topics(student_profile, {'threshold_pct': 80})
        weak_names = weak_info['weak_topic_names']

    # Match real DB resources
    res_lookup = {}
    for t_name in weak_names:
        res = StudyResource.objects.filter(topic__name__icontains=t_name).select_related('subject', 'topic').first()
        if res:
            res_lookup[t_name] = res

    tasks = []
    if is_intensive and weak_names:
        # High-intensity multi-day recovery sprint for struggling/at-risk students
        block_mins = min(daily_minutes_cap, 50)
        for idx, t_name in enumerate(weak_names[:4], start=1):
            res = res_lookup.get(t_name)
            subj_code = res.subject.code if res else ''
            tasks.append({
                'title': f'Recovery Drill: {t_name}',
                'description': (
                    f'Intensive error-repair session on {t_name} using guided notes followed by '
                    'timed practice problems.'
                ),
                'phase_label': f'Day {idx} · Recovery',
                'recommended_minutes': block_mins,
                'subject_code': subj_code,
                'topic_name': t_name,
                'resource_id': res.id if res else None,
            })
        # Add attendance/checkpoint consolidation block at end of week
        tasks.append({
            'title': 'Full Timed Diagnostic Re-Check',
            'description': 'Re-attempt weak-topic quiz questions under exam timer to verify >80% mastery.',
            'phase_label': 'Day 6 · Checkpoint',
            'recommended_minutes': min(daily_minutes_cap, 45),
            'subject_code': tasks[0]['subject_code'] if tasks else '',
            'topic_name': weak_names[0],
            'resource_id': res_lookup.get(weak_names[0]).id if res_lookup.get(weak_names[0]) else None,
        })
        plan_mode = 'Intensive Recovery Plan'
    else:
        # Targeted light polish + enrichment plan for strong/on-track students
        block_mins = min(daily_minutes_cap, 25)
        for idx, t_name in enumerate(weak_names[:2], start=1):
            res = res_lookup.get(t_name)
            tasks.append({
                'title': f'Quick Tune-Up: {t_name}',
                'description': f'Brief targeted review of missed items in {t_name} to lock in 95%+ mastery.',
                'phase_label': f'Day {idx} · Tune-Up',
                'recommended_minutes': block_mins,
                'subject_code': res.subject.code if res else '',
                'topic_name': t_name,
                'resource_id': res.id if res else None,
            })
        enrichment_res = StudyResource.objects.select_related('subject', 'topic').first()
        tasks.append({
            'title': 'AP Mixed Timed Mastery Sprint',
            'description': 'Stay sharp with cross-topic challenge sets while maintaining current cadence.',
            'phase_label': 'Day 5 · Enrichment',
            'recommended_minutes': 20,
            'subject_code': enrichment_res.subject.code if enrichment_res else '',
            'topic_name': enrichment_res.topic.name if (enrichment_res and enrichment_res.topic) else '',
            'resource_id': enrichment_res.id if enrichment_res else None,
        })
        plan_mode = 'Mastery & Enrichment Plan'

    total_weekly_minutes = sum(t['recommended_minutes'] for t in tasks)
    return {
        'plan_mode': plan_mode,
        'risk_status': parsed.risk_status,
        'available_hours_per_day': hours_per_day,
        'total_tasks': len(tasks),
        'total_weekly_minutes': total_weekly_minutes,
        'plan_items': tasks,
    }


@transaction.atomic
def tool_save_study_plan(student_profile: StudentProfile, args: dict, agent_run: Optional[AgentRun] = None) -> dict:
    """6. Persist generated weekly study plan tasks into StudyPlan table for Study Roadmap."""
    parsed = SaveStudyPlanArgs.model_validate(args or {})

    if parsed.replace_previous_agent_tasks:
        # Remove only uncompleted prior agent-generated tasks; preserve student-completed history & seeded records
        StudyPlan.objects.filter(
            student=student_profile,
            agent_run__isnull=False,
            status=StudyPlan.Status.PENDING,
        ).delete()

    created_ids = []
    for item in parsed.plan_items:
        subj = Subject.objects.filter(code=item.subject_code).first() if item.subject_code else None
        topic = Topic.objects.filter(name=item.topic_name).first() if item.topic_name else None
        if topic and not subj:
            subj = topic.subject
        resource = StudyResource.objects.filter(id=item.resource_id).first() if item.resource_id else None
        if resource and not subj:
            subj = resource.subject
        if resource and resource.topic and not topic:
            topic = resource.topic

        plan = StudyPlan.objects.create(
            student=student_profile,
            subject=subj,
            topic=topic,
            resource=resource,
            agent_run=agent_run,
            title=item.title,
            description=item.description,
            recommended_minutes=item.recommended_minutes,
            phase_label=item.phase_label,
            status=StudyPlan.Status.PENDING,
            is_synthetic=False,
        )
        created_ids.append(plan.id)

    return {
        'saved_count': len(created_ids),
        'study_plan_ids': created_ids,
        'roadmap_url': '/agent/roadmap/',
    }


ALLOWED_TOOLS = {
    'get_student_performance': tool_get_student_performance,
    'predict_performance_and_risk': tool_predict_performance_and_risk,
    'find_weak_topics': tool_find_weak_topics,
    'recommend_resources': tool_recommend_resources,
    'create_study_plan': tool_create_study_plan,
    'save_study_plan': tool_save_study_plan,
}


def execute_validated_tool(
    tool_name: str,
    raw_args: Any,
    *,
    student_profile: StudentProfile,
    agent_run: Optional[AgentRun] = None,
) -> dict:
    """Validate tool name and arguments and run the real Python tool bound to session student_profile."""
    if tool_name not in ALLOWED_TOOLS:
        raise ValueError(f'Unknown or disallowed tool: "{tool_name}"')
    if raw_args is None:
        raw_args = {}
    if not isinstance(raw_args, dict):
        raise ValueError(f'Arguments for "{tool_name}" must be a JSON object.')

    fn = ALLOWED_TOOLS[tool_name]
    try:
        if tool_name == 'save_study_plan':
            return fn(student_profile, raw_args, agent_run=agent_run)
        return fn(student_profile, raw_args)
    except ValidationError as exc:
        msg = exc.errors()[0].get('msg', 'Invalid tool arguments.') if exc.errors() else 'Invalid tool arguments.'
        raise ValueError(f'Validation failed for {tool_name}: {msg}') from exc
