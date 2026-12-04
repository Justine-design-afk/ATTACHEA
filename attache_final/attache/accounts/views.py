from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from core import notifications
from .forms import OrganisationSignUpForm, SignUpForm
from .models import Organisation


def signup(request):
    if request.user.is_authenticated:
        return redirect('after_login')
    if request.method == 'POST':
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            notifications.welcome_student(user)
            return redirect('opportunity_list')
    else:
        form = SignUpForm()
    return render(request, 'registration/signup.html', {'form': form})


def org_register(request):
    if request.user.is_authenticated:
        if Organisation.objects.filter(user=request.user).exists():
            return redirect('org_dashboard')
        messages.info(request, 'You are logged in with a student account. '
                               'Log out first if you want to register an organisation.')
        return redirect('home')

    if request.method == 'POST':
        form = OrganisationSignUpForm(request.POST)
        if form.is_valid():
            organisation = form.save()
            login(request, organisation.user)
            notifications.organisation_registered(organisation)
            if organisation.status == Organisation.Status.APPROVED:
                messages.success(request, 'Your organisation account is ready. '
                                          'You can post your first opportunity now.')
            else:
                messages.success(request, 'Your account was created and is waiting for approval. '
                                          'We will email you as soon as it is approved.')
            return redirect('org_dashboard')
    else:
        form = OrganisationSignUpForm()
    return render(request, 'registration/org_register.html', {'form': form})


@login_required
def after_login(request):
    """Organisations land on their dashboard, students on the home page."""
    if Organisation.objects.filter(user=request.user).exists():
        return redirect('org_dashboard')
    return redirect('home')
