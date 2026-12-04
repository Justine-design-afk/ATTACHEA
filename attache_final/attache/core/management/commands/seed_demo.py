from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import Organisation
from opportunities.models import Opportunity

PASSWORD = 'DemoPass!234'


def make_user(email):
    user, created = User.objects.get_or_create(username=email, defaults={'email': email})
    if created:
        user.set_password(PASSWORD)
        user.save()
    return user


class Command(BaseCommand):
    help = 'Create demo data (an approved organisation with listings, and a student). Development only.'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('seed_demo only runs when DEBUG=True. It creates accounts with a known password.')

        org_user = make_user('demo.org@example.com')
        organisation, _ = Organisation.objects.get_or_create(
            user=org_user, defaults={'name': 'Demo Tech Ltd', 'phone': '0712345678',
                                     'status': Organisation.Status.APPROVED})
        deadline = timezone.localdate() + timedelta(days=30)
        listings = [
            ('Software development', 'Nairobi', 3, '3 months',
             'Help our team build and test web applications. You will learn Python, Django and Git.',
             '3rd year Computer Science or IT student.'),
            ('Accounting and finance', 'Thika', 2, '2 months',
             'Assist the finance team with bookkeeping, reconciliations and reporting.',
             'Commerce or Accounting student with basic Excel.'),
            ('Customer support', 'Mombasa', 4, '3 months',
             'Support customers by phone and email and learn our CRM tools.',
             'Good communication skills.'),
        ]
        for job_type, location, slots, duration, description, requirements in listings:
            Opportunity.objects.get_or_create(
                organisation=organisation, job_type=job_type,
                defaults={'location': location, 'slots': slots, 'duration': duration,
                          'deadline': deadline, 'description': description,
                          'requirements': requirements})

        make_user('demo.student@example.com')

        self.stdout.write(self.style.SUCCESS('Demo data ready.'))
        self.stdout.write(f'  Organisation login: demo.org@example.com / {PASSWORD}')
        self.stdout.write(f'  Student login:      demo.student@example.com / {PASSWORD}')
