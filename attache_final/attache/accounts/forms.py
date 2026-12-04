from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from core.forms import BootstrapMixin, clean_phone_number
from .models import Organisation


class SignUpForm(BootstrapMixin, forms.Form):
    email = forms.EmailField(label='Email')
    password = forms.CharField(widget=forms.PasswordInput, label='Password')
    confirm_password = forms.CharField(widget=forms.PasswordInput, label='Confirm password')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError('An account with this email already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm = cleaned.get('confirm_password')
        if password and confirm:
            if password != confirm:
                self.add_error('confirm_password', 'Passwords do not match.')
            else:
                try:
                    validate_password(password)
                except forms.ValidationError as error:
                    self.add_error('password', error)
        return cleaned

    def save(self):
        email = self.cleaned_data['email']
        user = User(username=email, email=email)
        user.set_password(self.cleaned_data['password'])
        user.save()
        return user


class OrganisationSignUpForm(SignUpForm):
    """Creates the login account AND the Organisation record in one step."""
    name = forms.CharField(label='Organisation name', max_length=150)
    phone = forms.CharField(label='Phone number', max_length=20)

    field_order = ['name', 'email', 'phone', 'password', 'confirm_password']

    def clean_name(self):
        return self.cleaned_data['name'].strip()

    def clean_phone(self):
        return clean_phone_number(self.cleaned_data['phone'])

    @transaction.atomic
    def save(self):
        user = super().save()
        status = (Organisation.Status.APPROVED if settings.AUTO_APPROVE_ORGANISATIONS
                  else Organisation.Status.PENDING)
        return Organisation.objects.create(
            user=user, name=self.cleaned_data['name'], phone=self.cleaned_data['phone'], status=status)


class BootstrapLoginForm(BootstrapMixin, AuthenticationForm):
    """Login form where the 'username' is the email address (case-insensitive)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'Email'

    def clean_username(self):
        return self.cleaned_data['username'].strip().lower()


class BootstrapPasswordResetForm(BootstrapMixin, PasswordResetForm):
    pass


class BootstrapSetPasswordForm(BootstrapMixin, SetPasswordForm):
    pass
