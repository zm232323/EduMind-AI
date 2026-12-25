from django.urls import path
from . import views

app_name = 'agent'

urlpatterns = [
    path('', views.ai_agent, name='workspace'),
    path('roadmap/', views.study_roadmap, name='roadmap'),
    path('curriculum/', views.teacher_curriculum, name='teacher_curriculum'),
]
