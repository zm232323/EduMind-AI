from datetime import timedelta
from decimal import Decimal
from django.contrib import messages
from django.db import transaction
from django.db.models import Avg, Count, Max
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from apps.accounts.decorators import student_required, teacher_required
from apps.dashboard.models import Subject, Topic
from .models import AttemptAnswer, Option, Question, Quiz, QuizAttempt


def _finalize_expired_attempt(attempt):
    """Mark an expired incomplete attempt as timed out on the server."""
    attempt.timed_out = True
    attempt.is_completed = True
    attempt.submitted_at = timezone.now()
    attempt.max_score = Decimal(str(attempt.quiz.total_points))
    attempt.score = Decimal('0')
    attempt.percentage = Decimal('0')
    attempt.save(update_fields=['timed_out', 'is_completed', 'submitted_at', 'max_score', 'score', 'percentage'])


@student_required
def quiz_list(request):
    """Adaptive Quizzes list populated from real published quizzes and student's own attempts."""
    quizzes = list(
        Quiz.objects.filter(is_published=True)
        .select_related('subject', 'created_by')
        .prefetch_related('questions')
        .order_by('-created_at', 'id')
    )
    subjects = Subject.objects.order_by('name')

    user_completed = QuizAttempt.objects.filter(student=request.user, is_completed=True).select_related('quiz')
    best_by_quiz = {}
    latest_by_quiz = {}
    for att in user_completed.order_by('-submitted_at', '-id'):
        qid = att.quiz_id
        if qid not in latest_by_quiz:
            latest_by_quiz[qid] = att
        if qid not in best_by_quiz or att.percentage > best_by_quiz[qid].percentage:
            best_by_quiz[qid] = att

    active_quiz_ids = set(
        QuizAttempt.objects.filter(
            student=request.user,
            is_completed=False,
            expires_at__gt=timezone.now(),
        ).values_list('quiz_id', flat=True)
    )

    quiz_cards = []
    for q in quizzes:
        best = best_by_quiz.get(q.id)
        latest = latest_by_quiz.get(q.id)
        in_progress = q.id in active_quiz_ids
        quiz_cards.append({
            'quiz': q,
            'question_count': q.questions.count(),
            'best_percentage': round(float(best.percentage), 1) if best else None,
            'latest_attempt': latest,
            'in_progress': in_progress,
        })

    completed_count = user_completed.values('quiz_id').distinct().count()
    avg_score = user_completed.aggregate(avg=Avg('percentage'))['avg']
    avg_score_val = round(float(avg_score), 1) if avg_score is not None else 0.0
    total_quizzes = len(quizzes)
    completion_pct = int(round((completed_count / total_quizzes) * 100)) if total_quizzes else 0

    recent_attempts = list(user_completed.order_by('submitted_at', 'id')[:6])
    chart_points = []
    if recent_attempts:
        step_x = 520 / max(1, len(recent_attempts) - 1) if len(recent_attempts) > 1 else 0
        for idx, att in enumerate(recent_attempts):
            x = 40 + (idx * step_x if len(recent_attempts) > 1 else 260)
            pct = float(att.percentage)
            y = 125 - (max(0.0, min(100.0, pct)) / 100.0) * 95
            chart_points.append({
                'x': round(x, 1),
                'y': round(y, 1),
                'pct': round(pct, 1),
                'label': att.quiz.subject.code,
            })

    return render(
        request,
        'quizzes/quiz_list.html',
        {
            'active_nav': 'quizzes',
            'page_title': 'Adaptive Quizzes & Assessments',
            'page_subtitle': f'{total_quizzes} Published Assessments · Server-Timed & Auto-Graded',
            'aurora_class': 'aurora-radial-quiz',
            'quiz_cards': quiz_cards,
            'subjects': subjects,
            'completed_count': completed_count,
            'total_quizzes': total_quizzes,
            'completion_pct': completion_pct,
            'avg_score_val': avg_score_val,
            'chart_points': chart_points,
        },
    )


@student_required
@transaction.atomic
def quiz_take(request, quiz_id):
    """Server-timed quiz attempt view and grading submission for students."""
    quiz = get_object_or_404(
        Quiz.objects.select_related('subject', 'created_by'),
        id=quiz_id,
        is_published=True,
    )
    questions = list(quiz.questions.select_related('topic').prefetch_related('options'))

    if not questions:
        messages.error(request, 'This quiz has no questions yet.')
        return redirect('quizzes:quiz_list')

    if request.method == 'POST':
        attempt_id = request.POST.get('attempt_id')
        attempt = get_object_or_404(
            QuizAttempt,
            id=attempt_id,
            quiz=quiz,
            student=request.user,
        )
        if attempt.is_completed:
            return redirect('quizzes:quiz_result_attempt', attempt_id=attempt.id)

        now = timezone.now()
        # Server-side time limit check (2s network grace)
        is_late = now > (attempt.expires_at + timedelta(seconds=2))
        if is_late:
            _finalize_expired_attempt(attempt)
            for q in questions:
                AttemptAnswer.objects.get_or_create(
                    attempt=attempt,
                    question=q,
                    defaults={'selected_option': None, 'is_correct': False, 'points_earned': Decimal('0')},
                )
            messages.error(request, 'Time limit exceeded on server. This attempt was marked timed out.')
            return redirect('quizzes:quiz_result_attempt', attempt_id=attempt.id)

        earned = Decimal('0')
        max_score = Decimal('0')
        for q in questions:
            max_score += Decimal(str(q.points))
            selected_id = request.POST.get(f'question_{q.id}')
            selected_opt = None
            if selected_id and selected_id.isdigit():
                selected_opt = Option.objects.filter(id=int(selected_id), question=q).first()

            is_correct = bool(selected_opt and selected_opt.is_correct)
            pts = Decimal(str(q.points)) if is_correct else Decimal('0')
            earned += pts
            AttemptAnswer.objects.update_or_create(
                attempt=attempt,
                question=q,
                defaults={
                    'selected_option': selected_opt,
                    'is_correct': is_correct,
                    'points_earned': pts,
                },
            )

        pct = round((earned / max_score) * Decimal('100'), 2) if max_score > 0 else Decimal('0')
        attempt.score = earned
        attempt.max_score = max_score
        attempt.percentage = pct
        attempt.timed_out = False
        attempt.is_completed = True
        attempt.submitted_at = now
        attempt.save(update_fields=['score', 'max_score', 'percentage', 'timed_out', 'is_completed', 'submitted_at'])

        messages.success(request, f'Quiz submitted! You scored {earned}/{max_score} ({pct}%).')
        return redirect('quizzes:quiz_result_attempt', attempt_id=attempt.id)

    # GET: reuse valid active attempt or finalize expired & start a new one
    attempt = QuizAttempt.objects.filter(
        quiz=quiz,
        student=request.user,
        is_completed=False,
    ).order_by('-started_at').first()

    if attempt and timezone.now() > attempt.expires_at:
        _finalize_expired_attempt(attempt)
        attempt = None

    if attempt is None:
        now = timezone.now()
        attempt = QuizAttempt.objects.create(
            quiz=quiz,
            student=request.user,
            expires_at=now + timedelta(minutes=quiz.time_limit_minutes),
            max_score=Decimal(str(quiz.total_points)),
        )

    return render(
        request,
        'quizzes/quiz_take.html',
        {
            'active_nav': 'quizzes',
            'page_title': quiz.title,
            'page_subtitle': f'{quiz.subject.name} · {len(questions)} Questions · {quiz.time_limit_minutes} min Time Limit',
            'aurora_class': 'aurora-radial-active-quiz',
            'quiz': quiz,
            'attempt': attempt,
            'questions': questions,
            'remaining_seconds': attempt.remaining_seconds,
        },
    )


@student_required
def quiz_result(request, quiz_id=None, attempt_id=None):
    """Display quiz score, answer review, and weak topics for the student's own attempt."""
    if attempt_id is not None:
        attempt = get_object_or_404(
            QuizAttempt.objects.select_related('quiz', 'quiz__subject'),
            id=attempt_id,
            student=request.user,
        )
    else:
        quiz = get_object_or_404(Quiz, id=quiz_id)
        attempt = (
            QuizAttempt.objects.filter(quiz=quiz, student=request.user, is_completed=True)
            .select_related('quiz', 'quiz__subject')
            .order_by('-submitted_at', '-id')
            .first()
        )
        if attempt is None:
            messages.info(request, 'Complete this quiz first to view your results.')
            return redirect('quizzes:quiz_take', quiz_id=quiz.id)

    answers = list(
        attempt.answers.select_related('question', 'question__topic', 'selected_option')
        .prefetch_related('question__options')
        .order_by('question__order', 'id')
    )
    correct_count = sum(1 for a in answers if a.is_correct)
    wrong_count = len(answers) - correct_count

    # Compute per-topic breakdown and weak topics (< 80% accuracy)
    topic_stats = {}
    review_items = []
    for ans in answers:
        correct_opt = next((o for o in ans.question.options.all() if o.is_correct), None)
        review_items.append({
            'answer': ans,
            'question': ans.question,
            'selected_option': ans.selected_option,
            'correct_option': correct_opt,
        })
        topic_name = ans.question.topic.name if ans.question.topic else ans.question.quiz.subject.name
        bucket = topic_stats.setdefault(topic_name, {'topic': topic_name, 'total': 0, 'correct': 0, 'missed': 0})
        bucket['total'] += 1
        if ans.is_correct:
            bucket['correct'] += 1
        else:
            bucket['missed'] += 1

    topic_breakdown = []
    weak_topics = []
    for t_name, data in topic_stats.items():
        acc = round((data['correct'] / data['total']) * 100) if data['total'] else 0
        entry = {**data, 'accuracy': acc, 'is_weak': acc < 80}
        topic_breakdown.append(entry)
        if entry['is_weak']:
            weak_topics.append(entry)
    weak_topics.sort(key=lambda x: x['accuracy'])

    ring_circumference = 264
    ring_offset = round(ring_circumference * (1 - float(attempt.percentage) / 100.0), 1)

    return render(
        request,
        'quizzes/quiz_result.html',
        {
            'active_nav': 'quizzes',
            'page_title': 'Quiz Results & Diagnosis',
            'page_subtitle': f'{attempt.quiz.subject.name} · {attempt.quiz.title}',
            'aurora_class': 'aurora-radial-result',
            'attempt': attempt,
            'quiz': attempt.quiz,
            'review_items': review_items,
            'correct_count': correct_count,
            'wrong_count': wrong_count,
            'total_questions': len(answers),
            'topic_breakdown': topic_breakdown,
            'weak_topics': weak_topics,
            'ring_offset': ring_offset,
        },
    )


@teacher_required
def quiz_manage(request):
    """Teacher Quiz Management & Question Studio (strictly scoped to teacher's own quizzes)."""
    teacher_quizzes = list(
        Quiz.objects.filter(created_by=request.user)
        .select_related('subject')
        .prefetch_related('questions__options', 'questions__topic')
        .order_by('-created_at', 'id')
    )
    subjects = Subject.objects.prefetch_related('topics').order_by('name')
    topics = Topic.objects.select_related('subject').order_by('subject__name', 'order')

    selected_id = request.GET.get('quiz')
    active_quiz = None
    if selected_id and selected_id.isdigit():
        active_quiz = next((q for q in teacher_quizzes if q.id == int(selected_id)), None)
    if active_quiz is None and teacher_quizzes:
        active_quiz = teacher_quizzes[0]

    edit_question = None
    edit_q_id = request.GET.get('edit_q')
    if active_quiz and edit_q_id and edit_q_id.isdigit():
        edit_question = next((q for q in active_quiz.questions.all() if q.id == int(edit_q_id)), None)

    total_questions = sum(q.questions.count() for q in teacher_quizzes)
    published_count = sum(1 for q in teacher_quizzes if q.is_published)
    attempts_qs = QuizAttempt.objects.filter(quiz__created_by=request.user, is_completed=True)
    avg_score = attempts_qs.aggregate(avg=Avg('percentage'))['avg']
    avg_score_val = round(float(avg_score), 1) if avg_score is not None else 0.0

    # Pass rate by difficulty from real AttemptAnswers
    diff_rates = []
    for diff_key, diff_label in Question.Difficulty.choices:
        ans_qs = AttemptAnswer.objects.filter(
            attempt__quiz__created_by=request.user,
            attempt__is_completed=True,
            question__difficulty=diff_key,
        )
        total_ans = ans_qs.count()
        correct_ans = ans_qs.filter(is_correct=True).count()
        rate = round((correct_ans / total_ans) * 100) if total_ans else 0
        diff_rates.append({'label': f'{diff_label} MCQ', 'rate': rate, 'count': total_ans})

    return render(
        request,
        'quizzes/quiz_management.html',
        {
            'active_nav': 'quiz_manage',
            'page_title': 'Quiz Management & Studio',
            'page_subtitle': 'Create, Edit, Delete Quizzes & Questions',
            'aurora_class': 'aurora-radial-mgmt',
            'quizzes': teacher_quizzes,
            'active_quiz': active_quiz,
            'edit_question': edit_question,
            'subjects': subjects,
            'topics': topics,
            'total_questions': total_questions,
            'published_count': published_count,
            'avg_score_val': avg_score_val,
            'attempts_count': attempts_qs.count(),
            'diff_rates': diff_rates,
        },
    )


@teacher_required
@require_POST
def quiz_create(request):
    title = request.POST.get('title', '').strip()
    subject_id = request.POST.get('subject_id')
    description = request.POST.get('description', '').strip()
    time_limit = request.POST.get('time_limit_minutes', '20').strip()
    is_published = request.POST.get('is_published') == 'on'

    subject = Subject.objects.filter(id=subject_id).first() if subject_id and subject_id.isdigit() else None
    if not title or not subject:
        messages.error(request, 'Please provide a quiz title and subject.')
        return redirect('quizzes:quiz_manage')

    try:
        minutes = max(1, min(180, int(time_limit)))
    except ValueError:
        minutes = 20

    quiz = Quiz.objects.create(
        title=title,
        subject=subject,
        description=description,
        created_by=request.user,
        time_limit_minutes=minutes,
        is_published=is_published,
    )
    messages.success(request, f'Created quiz "{quiz.title}".')
    return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz.id}")


@teacher_required
@require_POST
def quiz_edit(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, created_by=request.user)
    title = request.POST.get('title', '').strip()
    subject_id = request.POST.get('subject_id')
    description = request.POST.get('description', '').strip()
    time_limit = request.POST.get('time_limit_minutes', str(quiz.time_limit_minutes)).strip()
    is_published = request.POST.get('is_published') == 'on'

    if title:
        quiz.title = title
    if subject_id and subject_id.isdigit():
        subj = Subject.objects.filter(id=int(subject_id)).first()
        if subj:
            quiz.subject = subj
    quiz.description = description
    try:
        quiz.time_limit_minutes = max(1, min(180, int(time_limit)))
    except ValueError:
        pass
    quiz.is_published = is_published
    quiz.save()
    messages.success(request, f'Updated quiz "{quiz.title}".')
    return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz.id}")


@teacher_required
@require_POST
def quiz_delete(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, created_by=request.user)
    title = quiz.title
    quiz.delete()
    messages.success(request, f'Deleted quiz "{title}".')
    return redirect('quizzes:quiz_manage')


@teacher_required
@require_POST
@transaction.atomic
def question_add(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id, created_by=request.user)
    prompt = request.POST.get('prompt', '').strip()
    topic_id = request.POST.get('topic_id')
    difficulty = request.POST.get('difficulty', Question.Difficulty.MEDIUM)
    points_raw = request.POST.get('points', '4')
    explanation = request.POST.get('explanation', '').strip()
    correct_idx_raw = request.POST.get('correct_option', '0')

    option_texts = [request.POST.get(f'option_{i}', '').strip() for i in range(4)]
    if not prompt or sum(1 for t in option_texts if t) < 2:
        messages.error(request, 'Provide a question prompt and at least two answer options.')
        return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz.id}")

    topic = Topic.objects.filter(id=int(topic_id)).first() if topic_id and topic_id.isdigit() else None
    try:
        points = max(1, min(50, int(points_raw)))
    except ValueError:
        points = 4
    try:
        correct_idx = int(correct_idx_raw)
    except ValueError:
        correct_idx = 0

    next_order = (quiz.questions.aggregate(m=Max('order'))['m'] or 0) + 1
    question = Question.objects.create(
        quiz=quiz,
        topic=topic,
        prompt=prompt,
        difficulty=difficulty if difficulty in dict(Question.Difficulty.choices) else Question.Difficulty.MEDIUM,
        points=points,
        explanation=explanation,
        order=next_order,
    )
    non_empty = [(i, txt) for i, txt in enumerate(option_texts) if txt]
    if not any(i == correct_idx for i, _ in non_empty):
        correct_idx = non_empty[0][0]
    for order_idx, (orig_idx, txt) in enumerate(non_empty, start=1):
        Option.objects.create(
            question=question,
            text=txt,
            is_correct=(orig_idx == correct_idx),
            order=order_idx,
        )

    messages.success(request, 'Question added to quiz.')
    return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz.id}")


@teacher_required
@require_POST
@transaction.atomic
def question_edit(request, question_id):
    question = get_object_or_404(Question, id=question_id, quiz__created_by=request.user)
    quiz = question.quiz
    prompt = request.POST.get('prompt', '').strip()
    topic_id = request.POST.get('topic_id')
    difficulty = request.POST.get('difficulty', question.difficulty)
    points_raw = request.POST.get('points', str(question.points))
    explanation = request.POST.get('explanation', '').strip()
    correct_idx_raw = request.POST.get('correct_option', '0')
    option_texts = [request.POST.get(f'option_{i}', '').strip() for i in range(4)]

    if not prompt or sum(1 for t in option_texts if t) < 2:
        messages.error(request, 'Question prompt and at least two options are required.')
        return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz.id}&edit_q={question.id}")

    question.prompt = prompt
    question.topic = Topic.objects.filter(id=int(topic_id)).first() if topic_id and topic_id.isdigit() else None
    if difficulty in dict(Question.Difficulty.choices):
        question.difficulty = difficulty
    try:
        question.points = max(1, min(50, int(points_raw)))
    except ValueError:
        pass
    question.explanation = explanation
    question.save()

    try:
        correct_idx = int(correct_idx_raw)
    except ValueError:
        correct_idx = 0

    question.options.all().delete()
    non_empty = [(i, txt) for i, txt in enumerate(option_texts) if txt]
    if not any(i == correct_idx for i, _ in non_empty):
        correct_idx = non_empty[0][0]
    for order_idx, (orig_idx, txt) in enumerate(non_empty, start=1):
        Option.objects.create(
            question=question,
            text=txt,
            is_correct=(orig_idx == correct_idx),
            order=order_idx,
        )

    messages.success(request, 'Question updated.')
    return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz.id}")


@teacher_required
@require_POST
def question_delete(request, question_id):
    question = get_object_or_404(Question, id=question_id, quiz__created_by=request.user)
    quiz_id = question.quiz_id
    question.delete()
    messages.success(request, 'Question deleted.')
    return redirect(f"{redirect('quizzes:quiz_manage').url}?quiz={quiz_id}")
