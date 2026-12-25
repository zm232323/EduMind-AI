# EduMind AI — ML & Deep Learning Results and Real Limitations

> **Dataset Transparency Note:** Tabular academic telemetry (`data/raw/synthetic_student_records.csv` and demo classroom records seeded via `seed_demo`) is **synthetic data** generated with fixed random seed `42` for reproducibility. Handwriting images come from the public **EMNIST Letters** benchmark (`A–D` subset).

---

## 1. Machine Learning Results (`notebooks/01_eda_ml.ipynb`, `models/ml_metadata.json`)

- **Dataset Size**: `2,040` raw synthetic student rows -> `40` exact duplicates removed -> **`2,000` clean rows** (`1,600` train / `400` held-out test).
- **Features Used (Leakage-Free)**: `study_hours`, `attendance`, `assignment_score`, `previous_exam_score` (preprocessing fitted inside scikit-learn `Pipeline` on training split only).

### Regression Models (Target: `final_exam_score`)

| Model | MAE | RMSE | R² | Selected |
| :--- | :---: | :---: | :---: | :---: |
| **Linear Regression** | **3.664** | **4.739** | **0.8734** | **Yes (`score_regressor.joblib`)** |
| Ridge Regression | 3.665 | 4.739 | 0.8734 | — |
| Random Forest Regressor | 3.791 | 4.885 | 0.8655 | — |
| Gradient Boosting Regressor | 3.810 | 4.886 | 0.8655 | — |

### Classification Models (Classes: `At-Risk`, `Developing`, `Proficient`, `Excellent`)

| Model | Accuracy | Precision (W) | Recall (W) | F1 (W) | At-Risk Recall | At-Risk F1 | Selected |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression (Balanced)** | 0.7100 | 0.7275 | 0.7100 | 0.7110 | **0.8378** | 0.7750 | **Yes (`performance_classifier.joblib`)** |
| Random Forest (Balanced) | 0.7450 | 0.7499 | 0.7450 | 0.7454 | 0.8243 | 0.7922 | — |
| HistGradientBoosting (Balanced) | 0.7400 | 0.7418 | 0.7400 | 0.7404 | 0.8108 | 0.8000 | — |
| Gradient Boosting Classifier | 0.7350 | 0.7362 | 0.7350 | 0.7352 | 0.7432 | 0.7692 | — |

**Selection Rationale**: `Logistic Regression (Balanced)` achieved the **highest At-Risk Recall (`83.78%`)**, prioritizing catching struggling students over raw overall accuracy across middle bands (`Developing` vs `Proficient`).

**Test Set Confusion Matrix (`400` samples; rows = True `[At-Risk, Developing, Proficient, Excellent]`)**:
```
[[ 62,  12,   0,   0],
 [ 24, 116,  25,   0],
 [  0,  22,  79,  29],
 [  0,   0,   4,  27]]
```

---

## 2. Deep Learning CNN Results (`notebooks/02_deep_learning.ipynb`, `models/dl_metadata.json`)

- **Dataset**: Official NIST **EMNIST Letters** filtered to `A, B, C, D` (merged upper & lowercase), transposed `(0, 2, 1)` to restore upright reading orientation.
- **Splits**: `16,320` train (`32,640` with 1× training-only light rotation/shift/zoom), `2,880` validation, `3,200` held-out test (`800` per class).
- **Training**: `14` epochs with `EarlyStopping(patience=3, restore_best_weights=True)` restoring **Epoch 11** (`val_accuracy = 0.9944`, `val_loss = 0.0217`).
- **Held-Out Test Metrics (`3,200` images)**:
  - **Accuracy**: **98.97%** (`0.9897`, `33` misclassified out of `3,200`)
  - **Weighted Precision / Recall / F1**: `0.9897` / `0.9897` / `0.9897`
- **Confusion Matrix (`A, B, C, D`)**:
  ```
  [[792,   2,   2,   4],
   [  4, 788,   2,   6],
   [  2,   1, 795,   2],
   [  4,   3,   1, 792]]
  ```

---

## 3. Documented System Limitations

1. **Synthetic Student Records**: Both `synthetic_student_records.csv` and `seed_demo` classroom telemetry are synthetic (`seed=42`). While noise, missing values, and duplicates were modeled realistically, real institutional grading policies and socio-academic factors are not represented without retraining on actual anonymized school records.
2. **ML Multi-Class Boundary Overlap (`71.0%` overall accuracy)**: Prioritizing **At-Risk Recall (`83.78%`)** reduces missed at-risk students but produces modest confusion between adjacent performance bands (`Developing` vs `Proficient`). Predictions are decision-support indicators, not final grades.
3. **Handwriting Recognition on Real Photos (`A–D` Single-Character Constraint)**:
   - The CNN classifies **only isolated single letters `A`, `B`, `C`, or `D`** centered in a `28×28` frame.
   - Real camera photos with uneven lighting, heavy shadows, ruled/grid notebook lines, tilted perspective skew, or multiple letters/words in one crop can degrade segmentation and trigger low-confidence warnings (`< 65%`) or misclassifications (`a` vs `d` loops). That is why the quiz UI lets students confirm or override before submission.
4. **Live Gemini API Dependency & Free-Tier Limits**:
   - Live Generative AI content and autonomous Gemini tool selection require a valid `GEMINI_API_KEY` in `.env` and outbound internet access.
   - During live verification, Google AI Free Tier imposed per-model daily/minute quotas (e.g., `20` RPD free-tier quota on `gemini-3.8-flash` triggering `429 RESOURCE_EXHAUSTED`, `15` RPM burst limits, and transient `503 UNAVAILABLE` / `504 DEADLINE_EXCEEDED` server errors on overloaded models). `apps/genai/services.py` mitigates this with a bounded `35s` HTTP timeout + automatic failover across healthy Flash models (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`), while `apps/agent/runner.py` pins the winning Turn-1 model for subsequent tool turns so Gemini `thought_signature` tokens remain valid. Without an active key or if all models hit quota/network failure, GenAI returns friendly HTTP errors (`503`/`429`/`504`) and the Agent offers a clearly labeled deterministic rule-based fallback (`is_fallback=True`).
