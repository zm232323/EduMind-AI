from functools import wraps
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.template.loader import render_to_string
from django.urls import reverse


def get_dashboard_url_for_user(user):
    """Return the home dashboard URL matching the user's role."""
    if getattr(user, 'is_teacher', False):
        return reverse('dashboard:teacher_dashboard')
    return reverse('dashboard:student_dashboard')


def role_required(allowed_role):
    """Require authentication and restrict access to a single user role."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if request.user.role != allowed_role:
                html = render_to_string(
                    'partials/403.html',
                    {
                        'required_role': allowed_role.title(),
                        'own_dashboard_url': get_dashboard_url_for_user(request.user),
                    },
                    request=request,
                )
                return HttpResponseForbidden(html)
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


student_required = role_required('student')
teacher_required = role_required('teacher')
