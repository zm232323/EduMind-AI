from django.shortcuts import render
from apps.accounts.decorators import teacher_required


@teacher_required
def ocr_grading(request):
    """Placeholder Deep Learning OCR Grading view for teachers (Phase 4 integration)."""
    return render(
        request,
        'deep_learning/ocr_grading.html',
        {
            'active_nav': 'ocr_grading',
            'page_title': 'Handwritten OCR Grading Queue',
            'page_subtitle': 'Deep Learning Handwriting Recognition & Rubric Review (Sample Placeholder)',
            'aurora_class': 'aurora-radial-mgmt',
        },
    )
