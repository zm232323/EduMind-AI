from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from .decorators import get_dashboard_url_for_user
from .forms import LoginForm, ProfileUpdateForm, RegisterForm
from .models import User


def _auth_context(mode='login', role='student', form=None, error_title='', error_detail='', email_error=''):
    return {
        'auth_mode': mode,
        'selected_role': role if role in (User.Role.STUDENT, User.Role.TEACHER) else User.Role.STUDENT,
        'form': form,
        'error_title': error_title,
        'error_detail': error_detail,
        'email_error': email_error,
    }


def login_view(request):
    if request.user.is_authenticated:
        return redirect(get_dashboard_url_for_user(request.user))

    selected_role = request.GET.get('role', User.Role.STUDENT)
    if request.method == 'POST':
        form = LoginForm(request.POST)
        selected_role = request.POST.get('role', User.Role.STUDENT)
        if form.is_valid():
            email = form.cleaned_data['email'].strip().lower()
            password = form.cleaned_data['password']
            role = form.cleaned_data['role']

            user_obj = User.objects.filter(email__iexact=email).first()
            user = authenticate(
                request,
                username=user_obj.username if user_obj else email,
                password=password,
            )
            if user is None:
                return render(
                    request,
                    'accounts/auth.html',
                    _auth_context(
                        mode='login',
                        role=role,
                        form=form,
                        error_title='Invalid email or password',
                        error_detail='Please check your email address and password, then try again.',
                    ),
                )
            if user.role != role:
                return render(
                    request,
                    'accounts/auth.html',
                    _auth_context(
                        mode='login',
                        role=role,
                        form=form,
                        error_title='Role mismatch for this account',
                        error_detail=f'This account is registered as a {user.get_role_display()}. Switch the role selector above and sign in again.',
                    ),
                )

            login(request, user)
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect(get_dashboard_url_for_user(user))

        email_errs = form.errors.get('email', [])
        return render(
            request,
            'accounts/auth.html',
            _auth_context(
                mode='login',
                role=selected_role,
                form=form,
                error_title='Please check your sign-in details',
                error_detail='Enter a valid email address and your password.',
                email_error=email_errs[0] if email_errs else '',
            ),
        )

    return render(request, 'accounts/auth.html', _auth_context(mode='login', role=selected_role))


def register_view(request):
    if request.user.is_authenticated:
        return redirect(get_dashboard_url_for_user(request.user))

    selected_role = request.GET.get('role', User.Role.STUDENT)
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        selected_role = request.POST.get('role', User.Role.STUDENT)
        if form.is_valid():
            full_name = form.cleaned_data['full_name'].strip()
            parts = full_name.split(None, 1)
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            role = form.cleaned_data['role']

            user = User.objects.create_user(
                username=email,
                email=email,
                password=password,
                role=role,
                first_name=parts[0] if parts else '',
                last_name=parts[1] if len(parts) > 1 else '',
                academic_track='AP STEM Lead · 4 Classes' if role == User.Role.TEACHER else 'Grade 11 · AP STEM Track',
            )
            login(request, user)
            return redirect(get_dashboard_url_for_user(user))

        email_errs = form.errors.get('email', [])
        pw_errs = form.errors.get('password', [])
        detail = ' '.join(list(email_errs) + list(pw_errs)) or 'Please review the highlighted fields below.'
        return render(
            request,
            'accounts/auth.html',
            _auth_context(
                mode='register',
                role=selected_role,
                form=form,
                error_title='Could not create account',
                error_detail=detail,
                email_error=email_errs[0] if email_errs else '',
            ),
        )

    return render(request, 'accounts/auth.html', _auth_context(mode='register', role=selected_role))


@require_POST
def logout_view(request):
    logout(request)
    return redirect('dashboard:home')


@login_required
def post_login_redirect(request):
    return redirect(get_dashboard_url_for_user(request.user))


@login_required
def profile_view(request):
    profile_form = ProfileUpdateForm(instance=request.user)
    password_form = PasswordChangeForm(request.user)

    if request.method == 'POST':
        action = request.POST.get('action', 'profile')
        if action == 'password':
            password_form = PasswordChangeForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Password updated successfully.')
                return redirect('accounts:profile')
            messages.error(request, 'Please correct the password fields below.')
        else:
            profile_form = ProfileUpdateForm(request.POST, instance=request.user)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, 'Profile settings saved.')
                return redirect('accounts:profile')
            messages.error(request, 'Please fix the highlighted profile fields.')

    return render(
        request,
        'accounts/profile_settings.html',
        {
            'profile_form': profile_form,
            'password_form': password_form,
            'active_nav': 'profile',
            'page_title': 'Profile & Settings',
            'page_subtitle': 'Personal Info, Security & AI Learning Preferences',
            'aurora_class': 'aurora-radial-settings',
        },
    )
