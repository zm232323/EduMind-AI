# EduMind AI — Setup & Operations Guide

## 1. Prerequisites
- **Python**: `3.11+` (verified on Python `3.13.5`)
- **Node.js / npm** *(optional, only needed if modifying Tailwind styles in `static/css/input.css` or templates)*
- **Google Gemini API Key** *(optional for offline browsing/ML/DL, required for live Gemini GenAI generation and autonomous Gemini tool calling)*

## 2. Fresh Environment Installation (Windows PowerShell)

```powershell
# 1. Clone or open the project folder
cd E:\EduMind_AI

# 2. Create and activate an isolated Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install required Python packages
pip install -r requirements.txt

# 4. Create your local .env file (never commit .env to Git)
Copy-Item .env.example .env
```

Edit `.env` with your credentials:
```env
DJANGO_SECRET_KEY=replace-with-a-secure-random-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
GEMINI_API_KEY=your-real-google-ai-studio-api-key
GEMINI_MODEL=gemini-3.1-flash-lite
```

> Note: `apps/genai/services.py` always reads `GEMINI_MODEL` from `.env` first and automatically fails over to healthy Flash models (`gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.5-flash`) if a configured model hits transient `503`/`504`/`429` or `404` availability limits.

## 3. Database Setup & Synthetic Demo Seeding

```powershell
# Run Django migrations across all 7 EduMind apps
python manage.py migrate

# Seed synthetic subjects, topics, teachers, students, quizzes, attempts, academic records, and DB study resources
python manage.py seed_demo

# Verify configuration
python manage.py check
```

## 4. Running the Application & Tests

```powershell
# Start local Django server
python manage.py runserver 127.0.0.1:8000
```
Visit **`http://127.0.0.1:8000/`**.

To run the automated test suite:
```powershell
python manage.py test
```

*(Optional)* If you edit Tailwind utility classes in templates:
```powershell
npm install
npm run build:css
```

## 5. Seeded Demo Accounts (Synthetic Demo Data)

| Role | Email | Password | Intended Demo Scenario |
| :--- | :--- | :--- | :--- |
| **Teacher** | `elena.vance@edumind.demo` | `DemoTeacher123!` | Class Overview, Risk Roster, ML Analytics, OCR Monitor, Quiz CRUD, AI MCQ Studio, Teacher Curriculum Agent |
| **Teacher 2** | `marcus.reed@edumind.demo` | `DemoTeacher123!` | Multi-teacher quiz ownership isolation check |
| **Student (Strong)** | `maya.lin@edumind.demo` | `DemoStudent123!` | High attendance & scores -> ML `Low Risk`, `89.5%` predicted, Mastery & Enrichment plan |
| **Student (At-Risk)** | `jordan.rivera@edumind.demo` | `DemoStudent123!` | Lower attendance & missed topics -> ML `High Risk`, `62.4%` predicted, Intensive Recovery plan |

## 6. Re-Running Jupyter Notebooks (Optional)
Pre-trained models already exist in `models/`. To regenerate datasets or retrain models:
1. Run `notebooks/01_eda_ml.ipynb` (`nbconvert --execute` or Jupyter Lab) to rebuild `data/raw/synthetic_student_records.csv`, `data/processed/student_records_clean.csv`, `models/score_regressor.joblib`, `models/performance_classifier.joblib`, and `models/ml_metadata.json`.
2. Place EMNIST Letters IDX `.gz` archives in `data/raw/emnist/` and run `notebooks/02_deep_learning.ipynb` to retrain `models/letter_cnn.keras` and `models/dl_metadata.json`.
