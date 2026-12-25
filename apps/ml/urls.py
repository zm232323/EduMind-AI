from django.urls import path
from . import views

app_name = 'ml'

urlpatterns = [
    path('analytics/', views.performance_charts, name='analytics'),
]
