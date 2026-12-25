# EduMind AI — AI-Powered Smart Education Platform

EduMind AI is a full-stack smart education platform built with **Django**, **SQLite**, **Tailwind CSS**, **Scikit-learn**, **TensorFlow/Keras**, and the **Google Gemini SDK (`google-genai`)**. It brings together **EDA**, **Machine Learning**, **Deep Learning**, **Generative AI**, and **Agentic AI** into one integrated role-based learning platform for **students** and **teachers**.

---

## Core Capabilities

1. **Role-Based Web Platform (`apps/accounts/`, `apps/dashboard/`, `apps/quizzes/`)**
   - Separate Student & Teacher registration, login, role guards, dashboards, and server-timed auto-graded quizzes with weak-topic diagnosis.
2. **EDA & Machine Learning (`notebooks/01_eda_ml.ipynb`, `apps/ml/`)**
   - Analyzes `2,000` cleaned synthetic student academic records, trains regression & classification pipelines, and predicts Final Exam Score and At-Risk status directly on dashboards.
3. **Deep Learning Handwriting Recognition (`notebooks/02_deep_learning.ipynb`, `apps/deep_learning/`)**
   - Trains a TensorFlow/Keras CNN on EMNIST Letters (`A–D`, `98.97%` test accuracy) and lets students draw on an HTML5 canvas or upload photos to answer quiz MCQs.
4. **Generative AI Suite (`apps/genai/`)**
   - Single `google-genai` service layer using `.env` (`GEMINI_API_KEY`, `GEMINI_MODEL`), strict Pydantic structured JSON, `nh3` HTML sanitization, saved study library reopening, and a teacher MCQ review/edit/save studio.
5. **Agentic AI Diagnostic & Study Planner (`apps/agent/`)**
   - 6-tool Gemini function-calling workflow (`get_student_performance`, `predict_performance_and_risk`, `find_weak_topics`, `recommend_resources`, `create_study_plan`, `save_study_plan`) with live NDJSON step streaming, database step logging, labeled rule-based fallback, and interactive Study Roadmap task tracking.

---

## Quick Setup & Run Commands (Windows PowerShell)

1. **Create and activate a virtual environment**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install Python dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure environment variables** (`.env` is gitignored):
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` and set `GEMINI_API_KEY=<your-google-ai-studio-key>` and `GEMINI_MODEL=gemini-2.5-flash`.
4. **Apply database migrations & seed demo data**:
   ```powershell
   python manage.py migrate
   python manage.py seed_demo
   ```
5. **Run the development server & open in browser**:
   ```powershell
   python manage.py runserver 127.0.0.1:8000
   ```
   Open `http://127.0.0.1:8000/`.
6. **Run the automated test suite**:
   ```powershell
   python manage.py test
   ```

---

## Seeded Demo Accounts (Synthetic Data)

| Role | Email | Password | Notes |
| :--- | :--- | :--- | :--- |
| **Teacher** | `elena.vance@edumind.demo` | `DemoTeacher123!` | Quiz Studio, ML Analytics, OCR Monitor, AI MCQ Studio, Curriculum Agent |
| **Student (Strong)** | `maya.lin@edumind.demo` | `DemoStudent123!` | High attendance & scores (`Low Risk`, Mastery & Enrichment plan) |
| **Student (At-Risk)** | `jordan.rivera@edumind.demo` | `DemoStudent123!` | Low exam/quiz trajectory (`High Risk`, Intensive Recovery plan) |

---

## Project Folder Guide

- `config/` — Django project settings (`settings.py`), root URLs (`urls.py`), WSGI/ASGI.
- `apps/accounts/` — Custom `User` model (`student`/`teacher`), `StudentProfile`, registration, login, role decorators.
- `apps/dashboard/` — Landing page, student/teacher dashboards, `Subject`, `Topic`, `AcademicRecord`.
- `apps/quizzes/` — Timed quizzes, `Question`, `Option`, `QuizAttempt`, `AttemptAnswer`, teacher quiz CRUD.
- `apps/ml/` — Cached scikit-learn `.joblib` prediction service (`predict_student_performance`) & analytics view.
- `apps/deep_learning/` — Cached Keras CNN loader, image validation/EMNIST preprocessing, `/dl/predict/`, teacher OCR view.
- `apps/genai/` — Single Gemini API service, student 5-tool AI Study Assistant + DB persistence, teacher MCQ generator.
- `apps/agent/` — 6-tool Gemini function-calling runner, streaming trace, `AgentRun`/`AgentStep`/`StudyResource`/`StudyPlan`.
- `templates/` & `static/` — Offline-ready Tailwind CSS (`static/css/tailwind.css`), Three.js/GSAP landing animations, OCR/GenAI/Agent JS.
- `notebooks/` — `01_eda_ml.ipynb` and `02_deep_learning.ipynb`.
- `data/` & `models/` — Synthetic CSVs, EMNIST sample letters, saved `.joblib` pipelines, and `.keras` CNN.
- `Docs/` — Official exam brief plus full setup, architecture, DB diagram, results, agent workflow, limitations, demo script, `.pptx` slides, and Roman Urdu viva Q&As.

See [Docs/Setup_Guide.md](Docs/Setup_Guide.md) for detailed instructions and troubleshooting.
