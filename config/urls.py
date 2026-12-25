"""
URL configuration for EduMind AI project.
"""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('quizzes/', include('apps.quizzes.urls')),
    path('genai/', include('apps.genai.urls')),
    path('agent/', include('apps.agent.urls')),
    path('ml/', include('apps.ml.urls')),
    path('dl/', include('apps.deep_learning.urls')),
    path('', include('apps.dashboard.urls')),
]
