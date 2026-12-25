from django.urls import path
from . import views

app_name = 'genai'

urlpatterns = [
    path('assistant/', views.study_assistant, name='assistant'),
    path('assistant/generate/', views.student_generate, name='student_generate'),
    path('assistant/saved/<int:item_id>/', views.student_saved_detail, name='saved_detail'),
    path('assistant/saved/<int:item_id>/delete/', views.student_saved_delete, name='saved_delete'),
    path('teacher/mcqs/', views.teacher_mcq_studio, name='teacher_mcqs'),
    path('teacher/mcqs/generate/', views.teacher_generate_mcqs, name='teacher_generate_mcqs'),
    path('teacher/mcqs/save/', views.teacher_save_mcqs_to_quiz, name='teacher_save_mcqs'),
]
