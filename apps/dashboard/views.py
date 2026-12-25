from collections import defaultdict
from pathlib import Path
from django.conf import settings
from django.shortcuts import get_object_or_404, render
from apps.accounts.decorators import student_required, teacher_required
from apps.accounts.models import StudentProfile
from apps.agent.models import StudyPlan
from apps.ml.services import predict_student_performance
from apps.quizzes.models import AttemptAnswer, Quiz, QuizAttempt
from .models import AcademicRecord


def _get_or_create_profile(user):
    profile, _ = StudentProfile.objects.get_or_create(
        user=user,
        defaults={'student_code': f'STU-{1000 + user.pk}'},
    )
    return profile


def _build_weekly_series(records):
    """Aggregate AcademicRecords by week_label into chart-friendly points."""
    by_week = {}
    for rec in records:
        bucket = by_week.setdefault(
            rec.week_label,
            {
                'label': rec.week_label,
                'date': rec.recorded_date,
                'exams': [],
                'assigns': [],
                'atts': [],
                'hours': 0.0,
            },
        )
        bucket['exams'].append(float(rec.exam_score))
        bucket['assigns'].append(float(rec.assignment_score))
        bucket['atts'].append(float(rec.attendance_rate))
        bucket['hours'] += float(rec.study_hours)

    ordered = sorted(by_week.values(), key=lambda x: (x['date'], x['label']))
    points = []
    n = len(ordered)
    max_hours = max((w['hours'] for w in ordered), default=1.0) or 1.0
    for idx, w in enumerate(ordered):
        exam_avg = round(sum(w['exams']) / len(w['exams']), 1)
        assign_avg = round(sum(w['assigns']) / len(w['assigns']), 1)
        att_avg = round(sum(w['atts']) / len(w['atts']), 1)
        hrs = round(w['hours'], 1)
        x = round(40 + (idx * (540 / max(1, n - 1)) if n > 1 else 270), 1)
        score_y = round(170 - (max(0.0, min(100.0, exam_avg)) / 100.0) * 140, 1)
        assign_y = round(170 - (max(0.0, min(100.0, assign_avg)) / 100.0) * 140, 1)
        att_y = round(140 - (max(0.0, min(100.0, att_avg)) / 100.0) * 110, 1)
        hrs_pct = max(12, min(100, round((hrs / max_hours) * 100)))
        points.append({
            'label': w['label'],
            'exam_avg': exam_avg,
            'assign_avg': assign_avg,
            'att_avg': att_avg,
            'hours': hrs,
            'x': x,
            'score_y': score_y,
            'assign_y': assign_y,
            'att_y': att_y,
            'hrs_pct': hrs_pct,
        })
    return points


def _student_weak_topics(user):
    """Compute real weak topics from a single student's completed quiz answers."""
    answers = AttemptAnswer.objects.filter(
        attempt__student=user,
        attempt__is_completed=True,
        question__topic__isnull=False,
    ).select_related('question__topic', 'question__topic__subject')

    stats = {}
    for ans in answers:
        t = ans.question.topic
        b = stats.setdefault(t.id, {'topic': t.name, 'subject': t.subject.name, 'total': 0, 'correct': 0})
        b['total'] += 1
        if ans.is_correct:
            b['correct'] += 1

    weak = []
    for item in stats.values():
        acc = round((item['correct'] / item['total']) * 100) if item['total'] else 0
        if acc < 80:
            weak.append({**item, 'accuracy': acc})
    weak.sort(key=lambda x: x['accuracy'])
    return weak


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
    """Student Overview dashboard powered strictly by the logged-in student's DB data & ML predictions."""
    profile = _get_or_create_profile(request.user)
    records = list(
        AcademicRecord.objects.filter(student=profile)
        .select_related('subject')
        .order_by('recorded_date', 'id')
    )
    attempts = list(
        QuizAttempt.objects.filter(student=request.user, is_completed=True)
        .select_related('quiz', 'quiz__subject')
        .order_by('-submitted_at', '-id')
    )

    weekly_points = _build_weekly_series(records)
    if records:
        avg_att = round(sum(float(r.attendance_rate) for r in records) / len(records), 1)
        avg_exam = round(sum(float(r.exam_score) for r in records) / len(records), 1)
        avg_assign = round(sum(float(r.assignment_score) for r in records) / len(records), 1)
        total_hours = round(sum(float(r.study_hours) for r in records), 1)
        latest_week_hours = weekly_points[-1]['hours'] if weekly_points else 0.0
    else:
        avg_att = 0.0
        avg_exam = 0.0
        avg_assign = 0.0
        total_hours = 0.0
        latest_week_hours = 0.0

    quiz_avg = round(sum(float(a.percentage) for a in attempts) / len(attempts), 1) if attempts else None

    subj_buckets = defaultdict(lambda: {'exams': [], 'assigns': [], 'hours': 0.0})
    for r in records:
        b = subj_buckets[r.subject.name]
        b['exams'].append(float(r.exam_score))
        b['assigns'].append(float(r.assignment_score))
        b['hours'] += float(r.study_hours)

    subject_scores = []
    for subj_name, b in subj_buckets.items():
        score = round(sum(b['exams']) / len(b['exams']), 1)
        if score >= 90:
            bar_cls = 'bg-gradient-to-r from-tertiary-container to-success'
            txt_cls = 'text-success'
        elif score >= 78:
            bar_cls = 'bg-gradient-to-r from-primary-container to-tertiary-container'
            txt_cls = 'text-tertiary'
        else:
            bar_cls = 'bg-warning'
            txt_cls = 'text-warning'
        subject_scores.append({
            'name': subj_name,
            'score': score,
            'bar_class': bar_cls,
            'text_class': txt_cls,
        })
    subject_scores.sort(key=lambda x: x['score'], reverse=True)

    weak_topics = _student_weak_topics(request.user)
    study_plans_count = StudyPlan.objects.filter(student=profile).exclude(status=StudyPlan.Status.COMPLETED).count()
    ml_pred = predict_student_performance(records)

    return render(
        request,
        'dashboard/student_dashboard.html',
        {
            'active_nav': 'overview',
            'page_title': f'Welcome back, {request.user.display_name.split()[0]}',
            'page_subtitle': f'{profile.student_code} · {profile.section}',
            'aurora_class': 'aurora-radial-dash',
            'profile': profile,
            'has_records': bool(records),
            'avg_att': avg_att,
            'avg_exam': avg_exam,
            'avg_assign': avg_assign,
            'quiz_avg': quiz_avg,
            'attempts_count': len(attempts),
            'recent_attempts': attempts[:4],
            'total_hours': total_hours,
            'latest_week_hours': latest_week_hours,
            'weekly_points': weekly_points,
            'subject_scores': subject_scores,
            'weak_topics': weak_topics[:4],
            'study_plans_count': study_plans_count,
            'ml_pred': ml_pred,
        },
    )


@teacher_required
def teacher_dashboard(request):
    """Teacher Command Center powered by real database records and live ML risk predictions."""
    profiles = list(
        StudentProfile.objects.select_related('user', 'advisor')
        .prefetch_related('academic_records__subject')
        .order_by('student_code')
    )
    all_records = list(AcademicRecord.objects.select_related('subject', 'student').order_by('recorded_date', 'id'))
    weekly_points = _build_weekly_series(all_records)

    teacher_quizzes = Quiz.objects.filter(created_by=request.user)
    completed_attempts = QuizAttempt.objects.filter(is_completed=True)

    if all_records:
        class_avg = round(sum(float(r.exam_score) for r in all_records) / len(all_records), 1)
        class_att = round(sum(float(r.attendance_rate) for r in all_records) / len(all_records), 1)
    else:
        class_avg = 0.0
        class_att = 0.0

    bands = {'90_100': 0, '80_89': 0, '70_79': 0, 'under_70': 0}
    student_rows = []
    high_risk_count = 0
    watchlist_count = 0

    for prof in profiles:
        recs = list(prof.academic_records.all())
        ml_pred = predict_student_performance(recs)

        if recs:
            s_avg = round(sum(float(r.exam_score) for r in recs) / len(recs), 1)
            s_att = round(sum(float(r.attendance_rate) for r in recs) / len(recs), 1)
            s_hrs = round(sum(float(r.study_hours) for r in recs), 1)
            subj_avgs = defaultdict(list)
            for r in recs:
                subj_avgs[r.subject.name].append(float(r.exam_score))
            weakest_subj, weakest_vals = min(
                subj_avgs.items(),
                key=lambda kv: sum(kv[1]) / len(kv[1]),
            )
            weak_summary = f"{weakest_subj} ({round(sum(weakest_vals)/len(weakest_vals), 1)}%)"
        else:
            s_avg, s_att, s_hrs = 0.0, 0.0, 0.0
            weak_summary = 'No records yet'

        if s_avg >= 90:
            bands['90_100'] += 1
        elif s_avg >= 80:
            bands['80_89'] += 1
        elif s_avg >= 70:
            bands['70_79'] += 1
        elif recs:
            bands['under_70'] += 1

        if ml_pred['has_data']:
            if ml_pred['risk_tier'] == 'high':
                high_risk_count += 1
            elif ml_pred['risk_tier'] == 'watchlist':
                watchlist_count += 1

        student_rows.append({
            'profile': prof,
            'avg_score': s_avg,
            'attendance': s_att,
            'study_hours': s_hrs,
            'weak_summary': weak_summary,
            'has_records': bool(recs),
            'ml_pred': ml_pred,
        })

    max_band = max(bands.values(), default=1) or 1
    band_bars = [
        {'label': '90–100%', 'count': bands['90_100'], 'pct': max(10, round((bands['90_100'] / max_band) * 100)) if bands['90_100'] else 6},
        {'label': '80–89%', 'count': bands['80_89'], 'pct': max(10, round((bands['80_89'] / max_band) * 100)) if bands['80_89'] else 6},
        {'label': '70–79%', 'count': bands['70_79'], 'pct': max(10, round((bands['70_79'] / max_band) * 100)) if bands['70_79'] else 6},
        {'label': '<70%', 'count': bands['under_70'], 'pct': max(10, round((bands['under_70'] / max_band) * 100)) if bands['under_70'] else 6},
    ]

    return render(
        request,
        'dashboard/teacher_dashboard.html',
        {
            'active_nav': 'overview',
            'page_title': 'Teacher Command Center',
            'page_subtitle': f'{len(profiles)} Enrolled Students · {teacher_quizzes.count()} Your Quizzes',
            'aurora_class': 'aurora-radial-teacher',
            'class_avg': class_avg,
            'class_att': class_att,
            'student_count': len(profiles),
            'quiz_count': teacher_quizzes.count(),
            'attempts_count': completed_attempts.count(),
            'high_risk_count': high_risk_count,
            'watchlist_count': watchlist_count,
            'at_risk_total': high_risk_count + watchlist_count,
            'weekly_points': weekly_points,
            'band_bars': band_bars,
            'student_rows': student_rows,
        },
    )


@teacher_required
def student_detail(request, student_id=None):
    """Detailed view for a single student's real academic records, quiz history, and ML risk forecast."""
    if student_id is not None:
        profile = get_object_or_404(StudentProfile.objects.select_related('user'), id=student_id)
    else:
        profile = StudentProfile.objects.select_related('user').order_by('student_code').first()
        if profile is None:
            return render(
                request,
                'dashboard/student_detail.html',
                {
                    'active_nav': 'student_detail',
                    'page_title': 'Student Detail',
                    'page_subtitle': 'No student profiles found in database yet',
                    'aurora_class': 'aurora-radial-detail',
                    'profile': None,
                },
            )

    records = list(
        AcademicRecord.objects.filter(student=profile)
        .select_related('subject')
        .order_by('recorded_date', 'id')
    )
    weekly_points = _build_weekly_series(records)
    attempts = list(
        QuizAttempt.objects.filter(student=profile.user, is_completed=True)
        .select_related('quiz', 'quiz__subject')
        .order_by('-submitted_at', '-id')
    )
    weak_topics = _student_weak_topics(profile.user)
    study_plans = list(StudyPlan.objects.filter(student=profile).select_related('subject', 'topic'))
    ml_pred = predict_student_performance(records)

    if records:
        course_avg = round(sum(float(r.exam_score) for r in records) / len(records), 1)
        attendance = round(sum(float(r.attendance_rate) for r in records) / len(records), 1)
        total_hours = round(sum(float(r.study_hours) for r in records), 1)
    else:
        course_avg, attendance, total_hours = 0.0, 0.0, 0.0

    return render(
        request,
        'dashboard/student_detail.html',
        {
            'active_nav': 'student_detail',
            'page_title': profile.user.display_name,
            'page_subtitle': f'{profile.student_code} · {profile.section}',
            'aurora_class': 'aurora-radial-detail',
            'profile': profile,
            'course_avg': course_avg,
            'attendance': attendance,
            'total_hours': total_hours,
            'weekly_points': weekly_points,
            'attempts': attempts[:6],
            'weak_topics': weak_topics,
            'study_plans': study_plans,
            'ml_pred': ml_pred,
        },
    )
