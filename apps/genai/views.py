from django.shortcuts import render
from apps.accounts.decorators import student_required


@student_required
def study_assistant(request):
    """AI Study Assistant (GenAI Notes & MCQs) screen for students."""
    return render(
        request,
        'genai/study_assistant.html',
        {
            'active_nav': 'genai',
            'page_title': 'AI Study Assistant',
            'page_subtitle': 'Organic Chemistry · Stereoisomers & Chirality (Sample Data)',
            'aurora_class': 'aurora-radial-assist',
        },
    )
