# EduMind AI — Agentic AI Workflow, Datasets & References

## 1. Agentic AI Tool-Calling Architecture (`apps/agent/`)

Unlike a plain text chatbot, EduMind AI's diagnostic planner runs a **step-limited Gemini function-calling loop** (`MAX_AGENT_STEPS = 10`) in [apps/agent/runner.py](runner.py) backed by 6 validated Python tools in [apps/agent/tools.py](tools.py):

```mermaid
sequenceDiagram
    participant UI as Browser (NDJSON Stream)
    participant View as Django /agent/run/
    participant Loop as Agent Runner (MAX=10)
    participant Gemini as Gemini SDK (google-genai)
    participant Tools as 6 Real Python Tools + ML + DB

    UI->>View: POST /agent/run/ (session user)
    View->>Loop: Bind student_profile from session
    loop Step 1..N (until summary or MAX_AGENT_STEPS)
        Loop->>Gemini: Contents + AGENT_TOOL_DECLARATIONS
        Gemini-->>Loop: function_call(tool_name, args)
        Loop->>Tools: Validate Pydantic args & execute real DB/ML fn
        Tools-->>Loop: Structured result JSON
        Loop->>UI: Stream step_completed (tool, input, output, ms)
        Loop->>Gemini: types.Part.from_function_response(...)
    end
    Gemini-->>Loop: Final diagnostic summary
    Loop-->>UI: Stream completed + save AgentRun & AgentStep to SQLite
```

### Registered Tools
1. `get_student_performance`: Reads `AcademicRecord` averages, `daily_focus_hours`, and `QuizAttempt` scores from SQLite.
2. `predict_performance_and_risk`: Runs saved scikit-learn `.joblib` pipelines (`apps/ml/services.py`).
3. `find_weak_topics`: Computes per-topic accuracy from `AttemptAnswer` records (`< 80%` flagged weak).
4. `recommend_resources`: Queries curated `StudyResource` database rows only (never invented URLs).
5. `create_study_plan`: Generates an `Intensive Recovery Plan` for struggling/high-risk students vs a lightweight `Mastery & Enrichment Plan` for strong students.
6. `save_study_plan`: Writes `StudyPlan` tasks linked to `AgentRun` and `StudyResource` into SQLite for `/agent/roadmap/`.

### Observed Behavior: Weak vs. Strong Student Comparison (Live Gemini Function Calling on Seeded DB)
Verified with `allow_fallback=False` against the live Google Gemini API (`model=gemini-3.1-flash-lite`, `is_fallback=False`, all 6 real tools logged sequentially in `AgentStep`):
- **At-Risk Student (`jordan.rivera@edumind.demo`, `AgentRun #13`)**: ML risk = `High Risk`, predicted final score = `62.4%`, weak topics = `["Gauss's Law & Flux", "Rotational Torque", "Taylor Remainder & Error", "Ratio Test & Series"]` -> Agent chose all 6 tools (`get_student_performance` -> `predict_performance_and_risk` -> `find_weak_topics` -> `recommend_resources` -> `create_study_plan` -> `save_study_plan`) and saved an **`Intensive Recovery Plan` (`5` tasks, `245` weekly minutes)**.
- **Strong Student (`maya.lin@edumind.demo`, `AgentRun #16`)**: ML risk = `Low Risk`, predicted final score = `89.5%`, weak topics = `["Taylor Remainder & Error", "SN1 / SN2 Mechanisms"]` -> Agent chose all 6 tools (`is_fallback=False`) and saved a **`Mastery & Enrichment Plan` (`3` tasks, `70` weekly minutes)**.

---

## 2. Datasets & Attribution

1. **Synthetic Student Academic Performance Dataset (`data/raw/synthetic_student_records.csv`)**:
   - **Type**: Synthetic dataset generated programmatically in `notebooks/01_eda_ml.ipynb` (`RANDOM_STATE = 42`, `2,040` raw rows with realistic noise, injected missing values, and `40` duplicates; cleaned to `2,000` rows in `data/processed/student_records_clean.csv`).
   - **Usage**: EDA visualizations and training/evaluating scikit-learn regression and classification pipelines.
2. **EMNIST Letters Dataset (`data/raw/emnist/`)**:
   - **Reference**: Cohen, G., Afshar, S., Tapson, J., & van Schaik, A. (2017). *EMNIST: Extending MNIST to handwritten letters.* International Joint Conference on Neural Networks (IJCNN), IEEE. [NIST Special Database 19 / EMNIST].
   - **Usage**: Subset of classes `1–4` (`A, B, C, D` merged uppercase/lowercase, `19,200` train + `3,200` test), orientation-corrected via matrix transpose.
3. **Curated Study Resources (`StudyResource` DB table)**:
   - Seeded internally via `ensure_study_resources_seeded()` linking each curriculum `Topic` to EduMind Study Assistant guides (`/genai/assistant/?topic=...`) and Practice Quizzes (`/quizzes/`).

## 3. Software & Framework References
- **Django 5.x** — Web framework, ORM, authentication, CSRF protection (`https://docs.djangoproject.com/`)
- **Scikit-learn** — Pipelines, `SimpleImputer`, `StandardScaler`, regression/classification (`https://scikit-learn.org/`)
- **TensorFlow / Keras** — CNN training & inference (`https://www.tensorflow.org/`)
- **Google GenAI Python SDK (`google-genai`)** — Gemini structured outputs & manual function calling (`https://ai.google.dev/`)
- **nh3 & Pydantic** — HTML sanitization & strict schema validation
- **Tailwind CSS, Three.js, GSAP** — Local offline UI styling and landing animations
