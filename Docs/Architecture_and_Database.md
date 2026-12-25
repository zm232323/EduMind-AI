# EduMind AI — System Architecture & Database Design

## 1. High-Level System Architecture

```mermaid
flowchart TB
    Browser["Student / Teacher Browser (Tailwind CSS, Three.js, GSAP, Canvas OCR, NDJSON Stream)"]
    Django["Django Backend (Views, Role Decorators, CSRF, Session Auth)"]

    subgraph Apps["Modular EduMind Apps"]
        Acc["apps.accounts (Custom User, StudentProfile)"]
        Dash["apps.dashboard (Role Dashboards, AcademicRecord)"]
        Quiz["apps.quizzes (Timed Quizzes, Auto-Grading)"]
        ML["apps.ml (Scikit-learn Pipelines)"]
        DL["apps.deep_learning (TensorFlow/Keras EMNIST CNN)"]
        GenAI["apps.genai (Single google-genai Service + nh3 Sanitizer)"]
        Agent["apps.agent (6-Tool Function-Calling Runner + Fallback)"]
    end

    DB[("SQLite Database (db.sqlite3)")]
    Models[("Saved Models (models/*.joblib, letter_cnn.keras)")]
    Gemini["Google Gemini API (google-genai SDK, .env GEMINI_API_KEY)"]

    Browser <-->|HTTP / JSON / NDJSON Stream| Django
    Django --> Apps
    Acc & Dash & Quiz & GenAI & Agent <--> DB
    ML & DL --> Models
    GenAI --> Gemini
    Agent -->|Reuses Client & Error Mapping| GenAI
    Agent -->|Reads Records & Quizzes| Dash & Quiz
    Agent -->|Runs Risk Model| ML
```

## 2. Database Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--o| StudentProfile : "has_profile (if student)"
    User ||--o{ Quiz : "creates (teacher)"
    User ||--o{ QuizAttempt : "attempts (student)"
    User ||--o{ GeneratedStudyContent : "generates"
    User ||--o{ TeacherGeneratedQuizDraft : "reviews"
    User ||--o{ AgentRun : "triggers"

    Subject ||--o{ Topic : "contains"
    Subject ||--o{ Quiz : "categorizes"
    Subject ||--o{ AcademicRecord : "tracks"
    Subject ||--o{ StudyResource : "lists"

    Topic ||--o{ Question : "tags"
    Topic ||--o{ StudyResource : "targets"
    Topic ||--o{ StudyPlan : "focuses"

    StudentProfile ||--o{ AcademicRecord : "logs"
    StudentProfile ||--o{ AgentRun : "analyzed_in"
    StudentProfile ||--o{ StudyPlan : "receives"

    Quiz ||--o{ Question : "contains"
    Quiz ||--o{ QuizAttempt : "graded_on"
    Question ||--o{ Option : "has_choices"
    QuizAttempt ||--o{ AttemptAnswer : "records"

    AgentRun ||--o{ AgentStep : "logs_tool_calls"
    AgentRun ||--o{ StudyPlan : "saves"
    StudyResource ||--o{ StudyPlan : "linked_in"
```

## 3. Core Security & Isolation Boundaries
- **Role Enforcement**: Custom decorators (`@student_required`, `@teacher_required`) return HTTP `403` when accessing another role's views.
- **Session-Bound Student Identity**: Dashboards, quiz attempts, saved GenAI items, Study Roadmap tasks, and Student Agent runs always scope queries to `request.user` / `request.user.student_profile`—never trusting client- or LLM-supplied `student_id`.
- **Upload & Output Hardening**: Handwritten uploads are restricted to `.png/.jpg/.jpeg/.webp`, max `5 MB`, and PIL-verified (`probe.verify()` + EXIF transpose). All Gemini outputs pass strict Pydantic validation and `nh3` HTML scrubbing before DB persistence or rendering.
