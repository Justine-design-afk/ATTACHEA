from django.conf import settings
from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import BootstrapLoginForm, BootstrapPasswordResetForm, BootstrapSetPasswordForm

urlpatterns = [
    path('signup/', views.signup, name='signup'),
    path('organisations/register/', views.org_register, name='org_register'),
    path('after-login/', views.after_login, name='after_login'),
    path('login/', auth_views.LoginView.as_view(
        template_name='registration/login.html',
        authentication_form=BootstrapLoginForm,
        redirect_authenticated_user=True,
    ), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Forgotten password: the link is sent by email.
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='registration/password_reset_form.html',
        email_template_name='registration/password_reset_email.html',
        subject_template_name='registration/password_reset_subject.txt',
        form_class=BootstrapPasswordResetForm,
        extra_email_context={'site_url': settings.SITE_URL},
    ), name='password_reset'),
    path('password-reset/sent/', auth_views.PasswordResetDoneView.as_view(
        template_name='registration/password_reset_done.html',
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='registration/password_reset_confirm.html',
        form_class=BootstrapSetPasswordForm,
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='registration/password_reset_complete.html',
    ), name='password_reset_complete'),
]
