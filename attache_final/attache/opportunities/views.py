import csv
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, F, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import Organisation, StudentProfile
from core import notifications
from .forms import ApplicationForm, OpportunityForm
from .models import Application, Opportunity

OPPORTUNITIES_PER_PAGE = 9


class NoSlotsLeft(Exception):
    pass


def org_required(view):
    """Only logged-in organisation accounts may open the page."""
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        organisation = Organisation.objects.filter(user=request.user).first()
        if organisation is None:
            messages.error(request, 'That page is only for organisation accounts.')
            return redirect('home')
        request.org = organisation
        return view(request, *args, **kwargs)
    return wrapper


# ============================================================================
# Organisation side
# ============================================================================

@org_required
def org_dashboard(request):
    organisation = request.org
    active = [value for value, _ in Application.Status.choices if value != Application.Status.WITHDRAWN]
    opportunities = list(
        organisation.opportunities.annotate(
            applicant_count=Count('applications', filter=Q(applications__status__in=active))))
    return render(request, 'opportunities/dashboard.html', {
        'org': organisation,
        'opportunities': opportunities,
        'live_count': sum(1 for o in opportunities if o.state == 'Live'),
        'total_applicants': sum(o.applicant_count for o in opportunities),
    })


@org_required
def opportunity_create(request):
    organisation = request.org
    if organisation.status != Organisation.Status.APPROVED:
        messages.warning(request, 'Your organisation is not approved yet. '
                                  'You can post opportunities as soon as it is approved.')
        return redirect('org_dashboard')

    if request.method == 'POST':
        form = OpportunityForm(request.POST)
        if form.is_valid():
            opportunity = form.save(commit=False)
            opportunity.organisation = organisation
            opportunity.status = Opportunity.Status.LIVE
            opportunity.save()
            notifications.opportunity_posted(opportunity)
            messages.success(request, 'Your opportunity is live on the Opportunities page.')
            return redirect('org_dashboard')
    else:
        form = OpportunityForm()
    return render(request, 'opportunities/opportunity_form.html', {
        'form': form,
        'title': 'Post a new attachment opportunity',
        'submit_label': 'Publish opportunity',
    })


@org_required
def opportunity_edit(request, pk):
    opportunity = get_object_or_404(Opportunity, pk=pk, organisation=request.org)
    if request.method == 'POST':
        form = OpportunityForm(request.POST, instance=opportunity)
        if form.is_valid():
            form.save()
            messages.success(request, 'Changes saved.')
            return redirect('org_dashboard')
    else:
        form = OpportunityForm(instance=opportunity)
    return render(request, 'opportunities/opportunity_form.html', {
        'form': form,
        'title': f'Edit: {opportunity.job_type}',
        'submit_label': 'Save changes',
    })


@org_required
@require_POST
def opportunity_toggle(request, pk):
    """Close a live listing, or re-open a closed one."""
    opportunity = get_object_or_404(Opportunity, pk=pk, organisation=request.org)
    if opportunity.status == Opportunity.Status.LIVE:
        opportunity.status = Opportunity.Status.CLOSED
        messages.success(request, 'The listing is closed. Students can no longer see or apply for it.')
    elif opportunity.status == Opportunity.Status.CLOSED:
        opportunity.status = Opportunity.Status.LIVE
        messages.success(request, 'The listing is live again.')
    else:
        messages.error(request, 'This listing was removed by an administrator and cannot be re-opened.')
        return redirect('org_dashboard')
    opportunity.save(update_fields=['status', 'updated_at'])
    return redirect('org_dashboard')


@org_required
def opportunity_applicants(request, pk):
    opportunity = get_object_or_404(Opportunity, pk=pk, organisation=request.org)
    applications = opportunity.applications.select_related('user')
    return render(request, 'opportunities/applicants.html', {
        'opportunity': opportunity,
        'applications': applications,
        'status_choices': [(value, label) for value, label in Application.Status.choices
                           if value != Application.Status.WITHDRAWN],
    })


def _csv_safe(value):
    """Stop spreadsheet programs from running a student's text as a formula."""
    value = str(value or '')
    return "'" + value if value[:1] in ('=', '+', '-', '@') else value


@org_required
def applicants_export(request, pk):
    opportunity = get_object_or_404(Opportunity, pk=pk, organisation=request.org)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="applicants-{opportunity.pk}.csv"'
    writer = csv.writer(response)
    writer.writerow(['Name', 'Email', 'Phone', 'Institution', 'Course', 'Applied', 'Status', 'Message'])
    for a in opportunity.applications.select_related('user'):
        writer.writerow([
            _csv_safe(a.full_name), _csv_safe(a.user.email), a.phone, _csv_safe(a.institution),
            _csv_safe(a.course), a.applied_at.strftime('%Y-%m-%d'), a.get_status_display(),
            _csv_safe(a.message),
        ])
    return response


@org_required
@require_POST
def update_application_status(request, pk):
    application = get_object_or_404(
        Application.objects.select_related('opportunity__organisation__user', 'user'),
        pk=pk, opportunity__organisation=request.org,
    )
    allowed = {value for value, _ in Application.Status.choices} - {Application.Status.WITHDRAWN}
    new_status = request.POST.get('status')
    if application.status == Application.Status.WITHDRAWN:
        messages.error(request, 'This student withdrew their application.')
    elif new_status not in allowed:
        messages.error(request, 'Please choose a valid status.')
    elif new_status != application.status:
        application.status = new_status
        application.save(update_fields=['status', 'updated_at'])
        notifications.application_status_changed(application)
        messages.success(request, f'{application.full_name or application.user.email} is now '
                                  f'"{application.get_status_display()}". They were notified by email.')
    return redirect('opportunity_applicants', pk=application.opportunity_id)


# ============================================================================
# Public and student side
# ============================================================================

def opportunity_list(request):
    opportunities = Opportunity.objects.open().select_related('organisation')
    q = request.GET.get('q', '').strip()
    if q:
        opportunities = opportunities.filter(
            Q(organisation__name__icontains=q) | Q(location__icontains=q) | Q(job_type__icontains=q))
    page = Paginator(opportunities, OPPORTUNITIES_PER_PAGE).get_page(request.GET.get('page'))
    applied_ids = set()
    if request.user.is_authenticated:
        applied_ids = set(
            Application.objects.filter(user=request.user).values_list('opportunity_id', flat=True))
    return render(request, 'opportunities/list.html', {
        'page': page,
        'applied_ids': applied_ids,
        'q': q,
    })


def opportunity_detail(request, pk):
    opportunity = get_object_or_404(
        Opportunity.objects.select_related('organisation__user'), pk=pk)
    user = request.user
    is_owner = user.is_authenticated and opportunity.organisation.user_id == user.id
    privileged = is_owner or user.is_staff
    if not (opportunity.is_open or privileged):
        raise Http404

    my_application = None
    if user.is_authenticated and not privileged:
        my_application = Application.objects.filter(user=user, opportunity=opportunity).first()
    return render(request, 'opportunities/detail.html', {
        'opportunity': opportunity,
        # Logged-in people see everything. Visitors see only the basics.
        'show_details': privileged or user.is_authenticated,
        'show_contact': privileged or user.is_authenticated,
        'my_application': my_application,
        'is_owner': is_owner,
    })


@login_required
def apply(request, pk):
    opportunity = get_object_or_404(
        Opportunity.objects.select_related('organisation__user'), pk=pk)

    if Organisation.objects.filter(user=request.user).exists():
        messages.info(request, 'Organisation accounts cannot apply for opportunities.')
        return redirect('org_dashboard')

    if not opportunity.is_open:
        messages.warning(request, 'This opportunity is no longer accepting applications.')
        return redirect('opportunity_list')

    if Application.objects.filter(user=request.user, opportunity=opportunity).exists():
        messages.info(request, 'You have already applied for this opportunity.')
        return redirect('my_applications')

    if request.method == 'POST':
        form = ApplicationForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    application = form.save(commit=False)
                    application.user = request.user
                    application.opportunity = opportunity
                    application.save()
                    # Take one slot, but only if one is still left (safe when two students apply at once).
                    taken = Opportunity.objects.filter(
                        pk=opportunity.pk, status=Opportunity.Status.LIVE, slots__gt=0,
                    ).update(slots=F('slots') - 1)
                    if not taken:
                        raise NoSlotsLeft
            except IntegrityError:
                messages.info(request, 'You have already applied for this opportunity.')
                return redirect('my_applications')
            except NoSlotsLeft:
                messages.warning(request, 'Sorry, the last slot was just taken.')
                return redirect('opportunity_list')

            StudentProfile.objects.update_or_create(user=request.user, defaults={
                'full_name': application.full_name,
                'phone': application.phone,
                'institution': application.institution,
                'course': application.course,
            })
            opportunity.refresh_from_db()
            notifications.application_submitted(application)
            notifications.new_application(application)
            messages.success(request, f'Application sent to {opportunity.organisation.name}.')
            return redirect('my_applications')
    else:
        profile = StudentProfile.objects.filter(user=request.user).first()
        initial = {}
        if profile:
            initial = {'full_name': profile.full_name, 'phone': profile.phone,
                       'institution': profile.institution, 'course': profile.course}
        form = ApplicationForm(initial=initial)
    return render(request, 'opportunities/apply.html', {'form': form, 'opportunity': opportunity})


@login_required
def my_applications(request):
    applications = Application.objects.filter(user=request.user).select_related(
        'opportunity__organisation')
    return render(request, 'opportunities/mine.html', {
        'applications': applications,
    })


@login_required
@require_POST
def withdraw_application(request, pk):
    application = get_object_or_404(
        Application.objects.select_related('opportunity__organisation__user'),
        pk=pk, user=request.user)
    if application.status not in (Application.Status.SUBMITTED, Application.Status.SHORTLISTED):
        messages.error(request, 'This application can no longer be withdrawn.')
        return redirect('my_applications')

    with transaction.atomic():
        application.status = Application.Status.WITHDRAWN
        application.save(update_fields=['status', 'updated_at'])
        Opportunity.objects.filter(pk=application.opportunity_id).update(slots=F('slots') + 1)
    application.opportunity.refresh_from_db()
    notifications.application_withdrawn(application)
    messages.success(request, 'Your application was withdrawn.')
    return redirect('my_applications')
