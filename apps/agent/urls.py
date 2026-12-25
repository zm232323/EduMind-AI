from django.urls import path
from . import views

app_name = 'agent'

urlpatterns = [
    path('', views.ai_agent, name='workspace'),
    path('run/', views.run_agent_stream, name='run_stream'),
    path('runs/<int:run_id>/', views.agent_run_detail, name='run_detail'),
    path('roadmap/', views.study_roadmap, name='roadmap'),
    path('curriculum/', views.teacher_curriculum, name='teacher_curriculum'),
]
