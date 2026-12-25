import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.accounts.decorators import student_required, teacher_required
from apps.dashboard.models import Subject, Topic
from apps.quizzes.models import Option, Question, Quiz
from .models import GeneratedStudyContent, TeacherGeneratedQuizDraft
from .services import (
    GenAIServiceError,
    answer_student_question,
    explain_concept_simply,
    generate_practice_mcqs,
    generate_topic_notes,
    sanitize_plain_text,
    summarize_study_text,
    validate_mcq_draft_payload,
)


def _serialize_study_item(item: GeneratedStudyContent) -> dict:
    return {
        'id': item.id,
        'feature_type': item.feature_type,
        'feature_label': item.get_feature_type_display(),
        'title': item.title,
        'prompt_input': item.prompt_input,
        'rendered_html': item.rendered_html,
        'plain_text': item.plain_text,
        'structured_json': item.structured_json,
        'subject_name': item.subject.name if item.subject else '',
        'topic_name': item.topic.name if item.topic else '',
        'model_name': item.model_name,
        'created_at': item.created_at.strftime('%b %d, %Y %H:%M'),
    }


@student_required
def study_assistant(request):
    """AI Study Assistant workspace for students with saved history reopening."""
    subjects = Subject.objects.prefetch_related('topics').order_by('name')
    topics = Topic.objects.select_related('subject').order_by('subject__name', 'order')
    saved_items = list(
        GeneratedStudyContent.objects.filter(user=request.user)
        .select_related('subject', 'topic')[:25]
    )

    selected_id = request.GET.get('item')
    active_item = None
    if selected_id and selected_id.isdigit():
        active_item = next((x for x in saved_items if x.id == int(selected_id)), None)
    if active_item is None and saved_items:
        active_item = saved_items[0]

    return render(
        request,
        'genai/study_assistant.html',
        {
            'active_nav': 'genai',
            'page_title': 'AI Study Assistant',
            'page_subtitle': 'Gemini-Powered Study Notes, MCQs, Concept Explainer, Summaries & Q&A',
            'aurora_class': 'aurora-radial-assist',
            'subjects': subjects,
            'topics': topics,
            'saved_items': saved_items,
            'active_item': active_item,
            'active_item_json': _serialize_study_item(active_item) if active_item else None,
        },
    )


@student_required
@require_POST
def student_generate(request):
    """Generate and persist AI study notes, MCQs, explanations, summaries, or Q&A answers."""
    try:
        payload = json.loads(request.body.decode('utf-8')) if request.content_type == 'application/json' else request.POST
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid request payload.'}, status=400)

    feature = (payload.get('feature_type') or '').strip()
    user_input = (payload.get('prompt_input') or '').strip()
    subject_id = str(payload.get('subject_id') or '').strip()
    topic_id = str(payload.get('topic_id') or '').strip()
    mcq_count = payload.get('mcq_count') or 4
    difficulty = (payload.get('difficulty') or 'medium').strip()

    subject = Subject.objects.filter(id=int(subject_id)).first() if subject_id.isdigit() else None
    topic = Topic.objects.filter(id=int(topic_id)).first() if topic_id.isdigit() else None
    if topic and not subject:
        subject = topic.subject

    subject_name = subject.name if subject else ''
    effective_topic_text = user_input or (topic.name if topic else '')

    try:
        if feature == GeneratedStudyContent.FeatureType.NOTES:
            result = generate_topic_notes(effective_topic_text, subject_name=subject_name)
        elif feature == GeneratedStudyContent.FeatureType.MCQS:
            try:
                count_val = int(mcq_count)
            except (TypeError, ValueError):
                count_val = 4
            result = generate_practice_mcqs(
                effective_topic_text,
                count=count_val,
                difficulty=difficulty,
                subject_name=subject_name,
            )
        elif feature == GeneratedStudyContent.FeatureType.EXPLAIN:
            result = explain_concept_simply(effective_topic_text, subject_name=subject_name)
        elif feature == GeneratedStudyContent.FeatureType.SUMMARY:
            result = summarize_study_text(user_input)
        elif feature == GeneratedStudyContent.FeatureType.QA:
            result = answer_student_question(user_input, subject_name=subject_name)
        else:
            return JsonResponse({'error': 'Unsupported AI study tool selected.'}, status=400)
    except GenAIServiceError as exc:
        return JsonResponse({'error': exc.user_message, 'code': exc.code}, status=exc.http_status)

    saved = GeneratedStudyContent.objects.create(
        user=request.user,
        subject=subject,
        topic=topic,
        feature_type=feature,
        title=result['title'][:200],
        prompt_input=sanitize_plain_text(effective_topic_text or user_input),
        rendered_html=result['rendered_html'],
        plain_text=result['plain_text'],
        structured_json=result['structured_json'],
        model_name=result['model_name'],
    )
    return JsonResponse({'item': _serialize_study_item(saved)}, status=201)


@student_required
@require_GET
def student_saved_detail(request, item_id):
    """Fetch a single saved GenAI study item owned by the logged-in student."""
    item = get_object_or_404(GeneratedStudyContent, id=item_id, user=request.user)
    return JsonResponse({'item': _serialize_study_item(item)}, status=200)


@student_required
@require_POST
def student_saved_delete(request, item_id):
    """Delete a saved GenAI study item owned by the logged-in student."""
    item = get_object_or_404(GeneratedStudyContent, id=item_id, user=request.user)
    item.delete()
    return JsonResponse({'deleted': True, 'id': item_id}, status=200)


@teacher_required
def teacher_mcq_studio(request):
    """Teacher workspace for generating structured MCQs with Gemini, editing them, and saving to a Quiz."""
    subjects = Subject.objects.prefetch_related('topics').order_by('name')
    topics = Topic.objects.select_related('subject').order_by('subject__name', 'order')
    teacher_quizzes = Quiz.objects.filter(created_by=request.user).select_related('subject').order_by('-created_at', 'id')
    recent_drafts = TeacherGeneratedQuizDraft.objects.filter(teacher=request.user).select_related('subject', 'topic', 'saved_quiz')[:12]

    draft_id = request.GET.get('draft')
    active_draft = None
    if draft_id and draft_id.isdigit():
        active_draft = TeacherGeneratedQuizDraft.objects.filter(id=int(draft_id), teacher=request.user).first()

    return render(
        request,
        'genai/teacher_mcqs.html',
        {
            'active_nav': 'teacher_genai',
            'page_title': 'AI MCQ Generator Studio',
            'page_subtitle': 'Generate Structured MCQs with Gemini, Review & Edit, then Save to Quiz',
            'aurora_class': 'aurora-radial-mgmt',
            'subjects': subjects,
            'topics': topics,
            'teacher_quizzes': teacher_quizzes,
            'recent_drafts': recent_drafts,
            'active_draft': active_draft,
            'active_draft_questions_json': active_draft.questions_json if active_draft else [],
        },
    )


@teacher_required
@require_POST
def teacher_generate_mcqs(request):
    """Call Gemini structured JSON generation and store an editable draft for teacher review."""
    try:
        payload = json.loads(request.body.decode('utf-8')) if request.content_type == 'application/json' else request.POST
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid request payload.'}, status=400)

    subject_id = str(payload.get('subject_id') or '').strip()
    topic_id = str(payload.get('topic_id') or '').strip()
    topic_text = (payload.get('topic_text') or '').strip()
    difficulty = (payload.get('difficulty') or 'medium').strip()
    try:
        count = max(1, min(8, int(payload.get('count') or 4)))
    except (TypeError, ValueError):
        count = 4

    subject = Subject.objects.filter(id=int(subject_id)).first() if subject_id.isdigit() else None
    topic = Topic.objects.filter(id=int(topic_id)).first() if topic_id.isdigit() else None
    if topic and not subject:
        subject = topic.subject

    effective_topic = topic_text or (topic.name if topic else '')
    subject_name = subject.name if subject else ''

    try:
        result = generate_practice_mcqs(
            effective_topic,
            count=count,
            difficulty=difficulty,
            subject_name=subject_name,
        )
    except GenAIServiceError as exc:
        return JsonResponse({'error': exc.user_message, 'code': exc.code}, status=exc.http_status)

    questions = result['structured_json'].get('questions', [])
    draft = TeacherGeneratedQuizDraft.objects.create(
        teacher=request.user,
        subject=subject,
        topic=topic,
        topic_label=sanitize_plain_text(effective_topic)[:200],
        difficulty=difficulty if difficulty in ('easy', 'medium', 'hard') else 'medium',
        questions_json=questions,
        model_name=result['model_name'],
    )
    return JsonResponse(
        {
            'draft_id': draft.id,
            'topic_label': draft.topic_label,
            'model_name': draft.model_name,
            'questions': draft.questions_json,
        },
        status=201,
    )


@teacher_required
@require_POST
@transaction.atomic
def teacher_save_mcqs_to_quiz(request):
    """Validate teacher-reviewed MCQ JSON and save questions into a new or existing Quiz."""
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)

    try:
        validated_questions = validate_mcq_draft_payload(payload.get('questions'))
    except GenAIServiceError as exc:
        return JsonResponse({'error': exc.user_message, 'code': exc.code}, status=exc.http_status)

    save_mode = payload.get('save_mode') or 'new'
    topic_id = str(payload.get('topic_id') or '').strip()
    topic = Topic.objects.filter(id=int(topic_id)).first() if topic_id.isdigit() else None
    draft_id = str(payload.get('draft_id') or '').strip()
    draft = (
        TeacherGeneratedQuizDraft.objects.filter(id=int(draft_id), teacher=request.user).first()
        if draft_id.isdigit()
        else None
    )

    if save_mode == 'existing':
        quiz_id = str(payload.get('existing_quiz_id') or '').strip()
        if not quiz_id.isdigit():
            return JsonResponse({'error': 'Please choose an existing quiz to append questions to.'}, status=400)
        quiz = Quiz.objects.filter(id=int(quiz_id), created_by=request.user).first()
        if not quiz:
            return JsonResponse({'error': 'Selected quiz was not found or belongs to another teacher.'}, status=404)
    else:
        title = sanitize_plain_text(payload.get('quiz_title') or '')
        subject_id = str(payload.get('subject_id') or '').strip()
        subject = Subject.objects.filter(id=int(subject_id)).first() if subject_id.isdigit() else None
        if not subject and topic:
            subject = topic.subject
        if not title or not subject:
            return JsonResponse({'error': 'Please provide both a quiz title and subject.'}, status=400)
        try:
            time_limit = max(1, min(180, int(payload.get('time_limit_minutes') or 20)))
        except (TypeError, ValueError):
            time_limit = 20
        is_published = bool(payload.get('is_published', True))
        quiz = Quiz.objects.create(
            title=title[:200],
            description='Created with EduMind AI Teacher MCQ Studio.',
            subject=subject,
            created_by=request.user,
            time_limit_minutes=time_limit,
            is_published=is_published,
        )

    next_order = (quiz.questions.aggregate(m=Max('order'))['m'] or 0) + 1
    try:
        points_each = max(1, min(50, int(payload.get('points_per_question') or 4)))
    except (TypeError, ValueError):
        points_each = 4

    created_count = 0
    for q_data in validated_questions:
        question = Question.objects.create(
            quiz=quiz,
            topic=topic,
            prompt=q_data['prompt'],
            difficulty=q_data['difficulty'],
            points=points_each,
            explanation=q_data['explanation'],
            order=next_order,
        )
        next_order += 1
        correct_idx = q_data['correct_index']
        for opt_order, opt_text in enumerate(q_data['options'], start=1):
            Option.objects.create(
                question=question,
                text=opt_text[:400],
                is_correct=((opt_order - 1) == correct_idx),
                order=opt_order,
            )
        created_count += 1

    if draft:
        draft.questions_json = validated_questions
        draft.saved_quiz = quiz
        draft.save(update_fields=['questions_json', 'saved_quiz', 'updated_at'])

    return JsonResponse(
        {
            'quiz_id': quiz.id,
            'quiz_title': quiz.title,
            'questions_added': created_count,
            'manage_url': f"{reverse('quizzes:quiz_manage')}?quiz={quiz.id}",
        },
        status=201,
    )
