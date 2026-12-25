from django.shortcuts import render
from apps.accounts.decorators import teacher_required
from apps.accounts.models import StudentProfile
from .services import get_ml_metadata, predict_student_performance


@teacher_required
def performance_charts(request):
    """Display trained ML regression & classification evaluation metrics and live cohort risk breakdown."""
    metadata = get_ml_metadata()
    profiles = StudentProfile.objects.select_related('user').prefetch_related('academic_records').order_by('student_code')

    risk_counts = {'high': 0, 'watchlist': 0, 'low': 0}
    for prof in profiles:
        pred = predict_student_performance(prof.academic_records.all())
        if pred['has_data']:
            risk_counts[pred['risk_tier']] = risk_counts.get(pred['risk_tier'], 0) + 1

    cm_rows = []
    class_order = metadata.get('class_order', [])
    raw_cm = metadata.get('confusion_matrix', [])
    for label, row_vals in zip(class_order, raw_cm):
        cm_rows.append({'label': label, 'values': row_vals})

    return render(
        request,
        'ml/performance_charts.html',
        {
            'active_nav': 'ml_charts',
            'page_title': 'Performance Charts & ML Models',
            'page_subtitle': f"Trained Scikit-Learn Pipelines · {metadata.get('best_regressor', 'Regressor')} & {metadata.get('best_classifier', 'Classifier')}",
            'aurora_class': 'aurora-radial-teacher',
            'metadata': metadata,
            'cm_rows': cm_rows,
            'risk_counts': risk_counts,
        },
    )
