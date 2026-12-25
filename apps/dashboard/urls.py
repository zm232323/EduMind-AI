from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/student/', views.student_dashboard, name='student_dashboard'),
    path('dashboard/teacher/', views.teacher_dashboard, name='teacher_dashboard'),
    path('dashboard/teacher/student/', views.student_detail, name='student_detail'),
    path('dashboard/teacher/student/<int:student_id>/', views.student_detail, name='student_detail_by_id'),
]
