from django.shortcuts import render
from apps.accounts.decorators import teacher_required


@teacher_required
def performance_charts(request):
    """Placeholder ML Performance Analytics view for teachers (Phase 3 integration)."""
    return render(
        request,
        'ml/performance_charts.html',
        {
            'active_nav': 'ml_charts',
            'page_title': 'Performance Charts & Risk Models',
            'page_subtitle': 'Scikit-Learn Cohort Predictions & Telemetry (Sample Placeholder)',
            'aurora_class': 'aurora-radial-teacher',
        },
    )
