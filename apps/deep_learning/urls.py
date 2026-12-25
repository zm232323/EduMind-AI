from django.urls import path
from . import views

app_name = 'deep_learning'

urlpatterns = [
    path('ocr-grading/', views.ocr_grading, name='ocr_grading'),
]
