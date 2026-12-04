"""Every email AttachE sends lives here.

Each function is safe to call: if an email cannot be sent, the problem is written to the log and
the page carries on normally.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse

logger = logging.getLogger(__name__)

SIGN_OFF = '\nThe AttachE team'


def _url(name, *args):
    return f'{settings.SITE_URL}{reverse(name, args=args)}'


def send_email(to, subject, body):
    if not to:
        return False
    try:
        send_mail(f'[AttachE] {subject}', body + '\n' + SIGN_OFF, settings.DEFAULT_FROM_EMAIL,
                  [to], fail_silently=False)
        return True
    except Exception:  # deliberately broad: a mail problem must never break the site
        logger.exception('Could not send email to %s', to)
        return False


# ----------------------------- students -----------------------------

def welcome_student(user):
    send_email(user.email, 'Welcome to AttachE', (
        'Hello,\n\n'
        'Your AttachE account is ready. Browse the opportunities and apply.\n\n'
        f'Browse opportunities: {_url("opportunity_list")}\n'
    ))


def application_submitted(application):
    opp = application.opportunity
    send_email(application.user.email, f'Application sent to {opp.organisation.name}', (
        f'Hello {application.full_name},\n\n'
        f'Your application was sent to {opp.organisation.name} for {opp.job_type} in {opp.location}.\n'
        'You will receive an email whenever the organisation updates your application.\n\n'
        f'Track your applications: {_url("my_applications")}\n'
    ))


def application_status_changed(application):
    opp = application.opportunity
    send_email(application.user.email, f'Update on your application to {opp.organisation.name}', (
        f'Hello {application.full_name or "student"},\n\n'
        f'Your application to {opp.organisation.name} ({opp.job_type}, {opp.location}) is now: '
        f'{application.get_status_display()}.\n\n'
        f'See all your applications: {_url("my_applications")}\n'
    ))


# --------------------------- organisations ---------------------------

def organisation_registered(organisation):
    if organisation.status == organisation.Status.APPROVED:
        text = ('Your organisation account is approved. You can post attachment opportunities '
                'and they will appear on the Opportunities page immediately.\n')
    else:
        text = ('Your organisation account was created and is waiting for approval. '
                'We will email you as soon as it is approved. After that, every opportunity '
                'you post goes live immediately.\n')
    send_email(organisation.user.email, 'Your organisation account', (
        f'Hello {organisation.name},\n\n{text}\n'
        f'Your dashboard: {_url("org_dashboard")}\n'
    ))


def organisation_approved(organisation):
    send_email(organisation.user.email, 'Your organisation was approved', (
        f'Hello {organisation.name},\n\n'
        'Good news: your organisation is approved. Opportunities you post now appear on the '
        'Opportunities page immediately.\n\n'
        f'Post your first opportunity: {_url("opportunity_create")}\n'
    ))


def organisation_rejected(organisation):
    send_email(organisation.user.email, 'About your organisation account', (
        f'Hello {organisation.name},\n\n'
        'Unfortunately we could not approve your organisation account. '
        'Reply to this email if you think this is a mistake.\n'
    ))


def opportunity_posted(opportunity):
    send_email(opportunity.organisation.user.email, 'Your opportunity is live', (
        f'Hello {opportunity.organisation.name},\n\n'
        f'Your opportunity "{opportunity.job_type}" in {opportunity.location} '
        f'({opportunity.slots} slot(s)) is now visible to students.\n\n'
        f'Your dashboard: {_url("org_dashboard")}\n'
    ))


def new_application(application):
    opp = application.opportunity
    send_email(opp.organisation.user.email, f'New applicant for {opp.job_type}', (
        f'Hello {opp.organisation.name},\n\n'
        f'{application.full_name} has applied for your "{opp.job_type}" opportunity in {opp.location}.\n\n'
        f'Email: {application.user.email}\n'
        f'Phone: {application.phone}\n'
        f'Institution: {application.institution}\n'
        f'Course: {application.course or "-"}\n'
        f'Message: {application.message or "-"}\n\n'
        f'Slots remaining: {opp.slots}\n'
        f'See all applicants: {_url("opportunity_applicants", opp.pk)}\n'
    ))


def application_withdrawn(application):
    opp = application.opportunity
    send_email(opp.organisation.user.email, f'An applicant withdrew from {opp.job_type}', (
        f'Hello {opp.organisation.name},\n\n'
        f'{application.full_name} withdrew their application for "{opp.job_type}" in {opp.location}. '
        'The slot is available again.\n\n'
        f'Slots remaining: {opp.slots}\n'
        f'See all applicants: {_url("opportunity_applicants", opp.pk)}\n'
    ))
