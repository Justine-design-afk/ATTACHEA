from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.models import User
from django.shortcuts import render

from accounts.models import Organisation
from opportunities.models import Application, Opportunity


def home(request):
    open_now = Opportunity.objects.open()
    return render(request, 'core/home.html', {
        'live_count': open_now.count(),
        'org_count': Organisation.objects.filter(status=Organisation.Status.APPROVED).count(),
        'latest': open_now.select_related('organisation')[:3],
    })


def about(request):
    return render(request, 'core/about.html')


def organisations(request):
    return render(request, 'core/organisations.html')


@staff_member_required
def staff_overview(request):
    """A one-page summary for the people running AttachE (staff accounts only)."""
    return render(request, 'core/staff_overview.html', {
        'students': User.objects.filter(organisation__isnull=True, is_staff=False).count(),
        'orgs_approved': Organisation.objects.filter(status=Organisation.Status.APPROVED).count(),
        'orgs_pending': Organisation.objects.filter(status=Organisation.Status.PENDING).count(),
        'live_listings': Opportunity.objects.open().count(),
        'all_listings': Opportunity.objects.count(),
        'applications': Application.objects.count(),
        'recent_applications': Application.objects.select_related(
            'user', 'opportunity__organisation')[:10],
    })
