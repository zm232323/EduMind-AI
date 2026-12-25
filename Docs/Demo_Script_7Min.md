# EduMind AI — 7-Minute Exam Demo Script

**Before Starting (30 seconds pre-check):**
- Open two browser windows/profiles (one for **Student**, one for **Teacher**) and verify `python manage.py runserver 127.0.0.1:8000` is running.
- Have `data/processed/sample_letters/sample_B.png` ready on desktop/folder for the handwriting upload demo, and set a valid `GEMINI_API_KEY` in `.env` if demonstrating live Gemini calls (or use the labeled fallback if offline).

---

### Minute 0:00 – 0:50 | Landing Page & Problem Overview
- **Open:** `http://127.0.0.1:8000/`
- **Show:** Interactive Three.js 3D neural brain, GSAP animations, and role-based entry buttons (`Login` / `Register`).
- **Say:** *"EduMind AI connects 6 required AI components inside one Django + SQLite platform: EDA, Scikit-learn ML, TensorFlow CNN Deep Learning, Google Gemini GenAI, and a 6-tool Gemini Function-Calling Agent."*

### Minute 0:50 – 2:00 | Student Dashboard, ML Prediction & Timed Quiz + CNN Handwriting
- **Login as Strong Student:** `maya.lin@edumind.demo` / `DemoStudent123!` (role: `Student`).
- **Show `/dashboard/student/`:** Real academic record charts (scores, attendance, study hours) and live **ML Prediction (`89.5%`, `Low Risk`)** computed from saved scikit-learn pipelines (`score_regressor.joblib` & `performance_classifier.joblib`).
- **Open `/quizzes/` -> `Integration by Parts & Series` -> `/quizzes/1/take/`:**
  - Point out the server-enforced countdown timer.
  - On the **Handwritten Answer Pad**, draw `A` on the dark canvas -> click **Recognize Letter** -> show predicted letter + confidence % -> **Confirm & Apply** to Q1.
  - Switch to **Upload Photo** tab -> upload `sample_B.png` -> show `B (100%)` recognition -> explain how upload validation (`.png/.jpg/.webp`, `<= 5 MB`, PIL verification) and EMNIST `24×24` normalization work.
  - Click **Submit & Grade Quiz** -> show server-graded score and weak-topic breakdown.

### Minute 2:00 – 3:15 | Generative AI Study Assistant (`/genai/assistant/`)
- **Open `/genai/assistant/`:**
  - Demonstrate the 5 tools: **Study Notes**, **Practice MCQs**, **Explain Simply**, **Summarize Text**, and **Ask Question**.
  - Generate notes or MCQs on a topic (show spinner loading state, `nh3`-sanitized output, interactive self-check MCQ buttons, and the **"AI outputs may contain mistakes"** notice).
  - Click an older entry in the **Saved Study Library** on the right to prove SQLite persistence and instant reopening.

### Minute 3:15 – 4:45 | Agentic AI Diagnostic & Study Roadmap (Strong vs. Weak Contrast)
- **Open `/agent/` (as `maya.lin@edumind.demo`):**
  - Click **Run AI Diagnostic Agent** -> watch the real-time streaming steps execute one by one (`get_student_performance` -> `predict_performance_and_risk` -> `find_weak_topics` -> `recommend_resources` -> `create_study_plan` -> `save_study_plan`).
  - Highlight Maya's output: **`Low Risk` (`89.5%`) -> `Mastery & Enrichment Plan` (`70` weekly min)**.
- **Switch / Login as Weak Student (`jordan.rivera@edumind.demo` / `DemoStudent123!`) -> `/agent/`:**
  - Run the agent again -> show how **Jordan's plan differs completely**: **`High Risk` (`62.4%`) -> 4 weak topics -> `Intensive Recovery Plan` (`245` weekly min)**.
- **Open `/agent/roadmap/`:**
  - Show the newly saved tasks with matched `StudyResource` links from SQLite and click **Mark Done** on a task to show live DB state update.

### Minute 4:45 – 6:15 | Teacher Portal: Class Risk, ML/DL Metrics & AI MCQ Studio
- **Login as Teacher:** `elena.vance@edumind.demo` / `DemoTeacher123!` (role: `Teacher`).
- **Show `/dashboard/teacher/` & `/dashboard/teacher/student/`:** Real cohort metrics, `High Risk` flags, and student drill-down.
- **Show `/ml/analytics/` & `/dl/ocr-grading/`:** Real regression comparison (`Linear Regression` R² `0.8734`), classifier comparison (`Logistic Regression (Balanced)` At-Risk Recall `83.78%`), and EMNIST CNN metrics (`98.97%` accuracy, `33/3,200` errors, confusion matrix + live teacher tester).
- **Open `/genai/teacher/mcqs/`:** Generate 2–3 structured JSON MCQs, edit a question prompt/option, and click **Validate & Save to Quiz**, then open `/quizzes/manage/` to prove the validated questions are live for students.

### Minute 6:15 – 7:00 | Wrap-Up, Limitations & Security Highlights
- **Summarize:**
  - No hardcoded API keys (`.env` gitignored; `GEMINI_API_KEY` read via `settings.py`), strict session `student_id` binding (even if an LLM tries to pass another ID), upload validation, and role isolation (`403` across student/teacher boundaries).
  - Briefly mention documented limitations: ML trained on synthetic `2,000`-row dataset, CNN limited to isolated `A–D` characters under clean lighting, and Gemini API dependency with labeled fallback.
