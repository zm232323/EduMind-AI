from django.urls import path
from . import views

app_name = 'genai'

urlpatterns = [
    path('assistant/', views.study_assistant, name='assistant'),
]
