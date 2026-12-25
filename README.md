# EduMind AI — AI-Powered Smart Education Platform

EduMind AI is an end-to-end smart education web platform built with Django, SQLite, and Tailwind CSS, designed to combine **Exploratory Data Analysis (EDA)**, **Machine Learning (ML)**, **Deep Learning (DL)**, **Generative AI**, and **Agentic AI** into one connected learning experience for students and teachers.

---

## Project Structure (Folder Guide)

Here is what each folder in the project is for, in simple words:

### Top-Level Folders

- **`config/`** — The main Django project folder. It holds global settings (`settings.py`), main URL routing (`urls.py`), and server entry points (`wsgi.py`, `asgi.py`).
- **`apps/`** — Contains all the feature modules (Django apps) of the website, organized cleanly by responsibility:
  - **`apps/accounts/`** — Handles user sign-up, login, logout, student/teacher roles, and profile settings.
  - **`apps/dashboard/`** — Serves the landing page, student dashboard, teacher dashboard, and individual student detail pages.
  - **`apps/quizzes/`** — Manages quiz lists, taking quizzes, grading, quiz results, and teacher quiz creation/management.
  - **`apps/ml/`** — Connects trained scikit-learn Machine Learning models to predict student performance and spot at-risk students.
  - **`apps/deep_learning/`** — Connects trained TensorFlow/Keras Deep Learning models (such as handwritten answer or document recognition).
  - **`apps/genai/`** — Powers Generative AI study tools: topic-wise study notes, practice MCQs, simple concept explanations, and summaries.
  - **`apps/agent/`** — Powers the tool-calling Agentic AI that inspects student data, finds weak topics, and builds a personalized study roadmap and plan.
- **`templates/`** — Holds all HTML templates rendered by Django:
  - **`templates/base.html`** — The shared base HTML page with Tailwind CSS configuration, Google Fonts (`Sora` & `Inter`), and dark aurora styling.
  - **`templates/partials/`** — Reusable HTML pieces shared across pages (like navigation bars, sidebars, footers, and alert messages).
  - **`templates/<app_name>/`** — One template folder per app (`accounts/`, `dashboard/`, `quizzes/`, `ml/`, `deep_learning/`, `genai/`, `agent/`).
- **`static/`** — Holds frontend files served directly to the browser:
  - **`static/css/`** — Custom stylesheets (glassmorphism cards, aurora glows, and base theme styles).
  - **`static/js/`** — JavaScript files for interactive UI behavior (menus, modals, charts, and dynamic calls).
  - **`static/images/`** — Images, icons, and illustrations used on the site.
  - **`static/3d/`** — 3D visual assets or interactive 3D scripts for future UI enhancements.
- **`notebooks/`** — Jupyter Notebooks for exploring datasets (EDA), cleaning data, and training/evaluating ML and DL models.
- **`data/`** — Stores datasets used by the AI pipeline:
  - **`data/raw/`** — Original, untouched datasets as downloaded or collected.
  - **`data/processed/`** — Cleaned and prepared datasets ready for ML/DL training.
- **`models/`** — Stores saved, trained Machine Learning (`.joblib`/`.pkl`) and Deep Learning (`.keras`/`.h5`) model files loaded by Django.
- **`Design/`** — Original UI mockups and design system (`edumind_ai_design_system.md` and HTML references). Kept unchanged as visual reference.
- **`Docs/`** — Official project brief and exam requirements (`Final Exam.docx`).

### Key Root Files

- **`manage.py`** — Django's command-line tool for running the server, migrations, and management commands.
- **`requirements.txt`** — List of Python packages needed by the project.
- **`.env.example`** — Sample environment file showing which secret keys and settings to put in your own `.env` file (never commit `.env`).
- **`.gitignore`** — Tells Git which files and folders to ignore (such as `.venv/`, `.env`, and `db.sqlite3`).

---

## Quick Setup (Phase 1 Skeleton)

1. **Create and activate the virtual environment** (Windows PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

3. **Configure environment variables**:
   Copy `.env.example` to `.env` and fill in your own keys (never hardcode API keys in code):
   ```powershell
   Copy-Item .env.example .env
   ```

4. **Run database migrations and start the development server**:
   ```powershell
   python manage.py migrate
   python manage.py runserver
   ```
   Then open `http://127.0.0.1:8000/` in your browser.
