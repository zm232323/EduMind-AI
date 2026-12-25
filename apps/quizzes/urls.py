from django.urls import path
from . import views

app_name = 'quizzes'

urlpatterns = [
    path('', views.quiz_list, name='quiz_list'),
    path('<int:quiz_id>/take/', views.quiz_take, name='quiz_take'),
    path('<int:quiz_id>/result/', views.quiz_result, name='quiz_result'),
    path('attempt/<int:attempt_id>/result/', views.quiz_result, name='quiz_result_attempt'),
    path('manage/', views.quiz_manage, name='quiz_manage'),
    path('manage/create/', views.quiz_create, name='quiz_create'),
    path('manage/<int:quiz_id>/edit/', views.quiz_edit, name='quiz_edit'),
    path('manage/<int:quiz_id>/delete/', views.quiz_delete, name='quiz_delete'),
    path('manage/<int:quiz_id>/questions/add/', views.question_add, name='question_add'),
    path('manage/questions/<int:question_id>/edit/', views.question_edit, name='question_edit'),
    path('manage/questions/<int:question_id>/delete/', views.question_delete, name='question_delete'),
]
