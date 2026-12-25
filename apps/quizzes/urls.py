from django.urls import path
from . import views

app_name = 'quizzes'

urlpatterns = [
    path('', views.quiz_list, name='quiz_list'),
    path('<int:quiz_id>/take/', views.quiz_take, name='quiz_take'),
    path('<int:quiz_id>/result/', views.quiz_result, name='quiz_result'),
    path('manage/', views.quiz_manage, name='quiz_manage'),
]
