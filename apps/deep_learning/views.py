from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from apps.accounts.decorators import teacher_required
from .services import (
    LETTER_CLASSES,
    decode_canvas_image,
    get_dl_metadata,
    predict_handwritten_letter,
    validate_uploaded_image,
)


@teacher_required
def ocr_grading(request):
    """Teacher Deep Learning OCR overview & live letter tester backed by the trained EMNIST CNN."""
    meta = dict(get_dl_metadata())
    for metric_key in ('test_accuracy', 'test_precision', 'test_recall', 'test_f1'):
        if metric_key in meta and isinstance(meta[metric_key], (int, float)):
            meta[f'{metric_key}_pct'] = f'{meta[metric_key] * 100:.1f}%'

    cm = meta.get('confusion_matrix') or []
    classes = meta.get('classes') or LETTER_CLASSES
    cm_rows = []
    if cm and len(cm) == len(classes):
        for label, row in zip(classes, cm):
            cm_rows.append({'label': label, 'counts': row})

    return render(
        request,
        'deep_learning/ocr_grading.html',
        {
            'active_nav': 'ocr_grading',
            'page_title': 'Handwritten Answer CNN Recognition',
            'page_subtitle': 'EMNIST Letters (A–D) Convolutional Neural Network Evaluation & Live Tester',
            'aurora_class': 'aurora-radial-mgmt',
            'dl_meta': meta,
            'cm_rows': cm_rows,
            'classes': classes,
        },
    )


@login_required
@require_POST
def predict_letter(request):
    """Classify a handwritten A/B/C/D answer from an uploaded image or canvas drawing."""
    uploaded_file = request.FILES.get('image')
    canvas_data = request.POST.get('canvas_data', '').strip()

    try:
        if uploaded_file is not None:
            pil_img = validate_uploaded_image(uploaded_file)
        elif canvas_data:
            pil_img = decode_canvas_image(canvas_data)
        else:
            return JsonResponse(
                {'error': 'Please either draw a letter on the canvas or upload a PNG/JPG/WEBP photo.'},
                status=400,
            )

        result = predict_handwritten_letter(pil_img)
        return JsonResponse(result, status=200)
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except FileNotFoundError as exc:
        return JsonResponse({'error': str(exc)}, status=503)
