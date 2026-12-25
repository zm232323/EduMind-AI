import json
from functools import lru_cache
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from django.conf import settings


@lru_cache(maxsize=1)
def _load_artifacts():
    models_dir = Path(settings.MODELS_DIR)
    reg_path = models_dir / 'score_regressor.joblib'
    clf_path = models_dir / 'performance_classifier.joblib'
    meta_path = models_dir / 'ml_metadata.json'

    if not (reg_path.is_file() and clf_path.is_file()):
        return None, None, {}

    reg_pipe = joblib.load(reg_path)
    clf_pipe = joblib.load(clf_path)
    metadata = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.is_file() else {}
    return reg_pipe, clf_pipe, metadata


def get_ml_metadata():
    """Return saved model comparison metrics, confusion matrix, and at-risk rules."""
    _, _, metadata = _load_artifacts()
    return metadata


def predict_student_performance(records):
    """
    Predict a student's final exam score, performance category, and at-risk status
    from their AcademicRecord entries using the saved scikit-learn Pipelines.
    """
    records = list(records)
    if not records:
        return {
            'has_data': False,
            'predicted_score': None,
            'predicted_category': 'No Records Yet',
            'at_risk_probability': 0.0,
            'risk_status': 'No Data',
            'risk_tier': 'low',
            'reasons': ['Log academic records to generate ML predictions.'],
        }

    reg_pipe, clf_pipe, metadata = _load_artifacts()
    if reg_pipe is None or clf_pipe is None:
        return {
            'has_data': False,
            'predicted_score': None,
            'predicted_category': 'Model Missing',
            'at_risk_probability': 0.0,
            'risk_status': 'Unavailable',
            'risk_tier': 'low',
            'reasons': ['Run notebooks/01_eda_ml.ipynb to train and export ML models.'],
        }

    # Sort chronologically to use recent exam performance as previous_exam_score
    ordered = sorted(records, key=lambda r: (r.recorded_date, r.id))
    study_hours = sum(float(r.study_hours) for r in ordered) / len(ordered)
    attendance = sum(float(r.attendance_rate) for r in ordered) / len(ordered)
    assignment_score = sum(float(r.assignment_score) for r in ordered) / len(ordered)
    recent_slice = ordered[-4:] if len(ordered) >= 4 else ordered
    previous_exam_score = sum(float(r.exam_score) for r in recent_slice) / len(recent_slice)

    row = pd.DataFrame([{
        'study_hours': round(study_hours, 2),
        'attendance': round(attendance, 2),
        'assignment_score': round(assignment_score, 2),
        'previous_exam_score': round(previous_exam_score, 2),
    }])

    pred_score = float(np.clip(reg_pipe.predict(row)[0], 0.0, 100.0))
    pred_cat = str(clf_pipe.predict(row)[0])
    classes = list(clf_pipe.classes_)
    proba = clf_pipe.predict_proba(row)[0]
    at_risk_prob = float(proba[classes.index('At-Risk')]) if 'At-Risk' in classes else 0.0

    # Documented At-Risk Flagging Rules (matching notebooks/01_eda_ml.ipynb)
    reasons = []
    if pred_cat == 'At-Risk':
        reasons.append('ML classifier predicted At-Risk category')
    if at_risk_prob >= 0.40:
        reasons.append(f'At-Risk probability {at_risk_prob:.0%} >= 40% threshold')
    if pred_score < 62.0:
        reasons.append(f'Predicted final score {pred_score:.1f}% < 62.0%')

    if reasons:
        risk_status = 'High Risk'
        risk_tier = 'high'
    else:
        if pred_score < 74.0:
            reasons.append(f'Predicted final score {pred_score:.1f}% < 74.0%')
        if attendance < 80.0:
            reasons.append(f'Attendance {attendance:.1f}% < 80.0%')
        if study_hours < 2.0:
            reasons.append(f'Study hours {study_hours:.1f}h < 2.0h/record')
        if reasons:
            risk_status = 'Watchlist'
            risk_tier = 'watchlist'
        else:
            risk_status = 'Low Risk'
            risk_tier = 'low'
            reasons = ['Strong predicted exam trajectory and attendance']

    return {
        'has_data': True,
        'predicted_score': round(pred_score, 1),
        'predicted_category': pred_cat,
        'at_risk_probability': round(at_risk_prob * 100, 1),
        'risk_status': risk_status,
        'risk_tier': risk_tier,
        'reasons': reasons,
        'best_regressor': metadata.get('best_regressor', 'Linear Regression'),
        'best_classifier': metadata.get('best_classifier', 'Logistic Regression (Balanced)'),
    }
