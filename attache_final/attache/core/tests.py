from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Organisation
from opportunities.models import Application, Opportunity
from .sample_data import APPLY_DATA, PASSWORD, make_opportunity, make_org, make_student


class PublicPageTests(TestCase):
    def test_public_pages_load(self):
        for name in ['home', 'about', 'organisations', 'signup', 'login', 'opportunity_list',
                     'org_register', 'password_reset']:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_there_is_no_services_or_payment_page(self):
        for path in ['/payments/services/', '/payments/history/', '/services/']:
            self.assertEqual(self.client.get(path).status_code, 404, path)
        for name in ('home', 'about', 'organisations', 'opportunity_list'):
            page = self.client.get(reverse(name))
            self.assertNotContains(page, 'Services', msg_prefix=name)
            self.assertNotContains(page, 'M-Pesa', msg_prefix=name)

    def test_home_counts_only_open_listings(self):
        org = make_org()
        make_opportunity(org)
        make_opportunity(org, status=Opportunity.Status.CLOSED)
        make_opportunity(org, slots=0)
        response = self.client.get(reverse('home'))
        self.assertEqual(response.context['live_count'], 1)
        self.assertEqual(response.context['org_count'], 1)


class StaffOverviewTests(TestCase):
    def test_anonymous_and_students_are_turned_away(self):
        self.assertEqual(self.client.get(reverse('staff_overview')).status_code, 302)
        make_student()
        self.client.login(username='stu@example.com', password=PASSWORD)
        self.assertEqual(self.client.get(reverse('staff_overview')).status_code, 302)

    def test_staff_sees_the_counts(self):
        student = make_student()
        org = make_org()
        make_org('pending@example.com', 'Pending Ltd', status=Organisation.Status.PENDING)
        opp = make_opportunity(org)
        Application.objects.create(user=student, opportunity=opp, **APPLY_DATA)
        User.objects.create_user('boss@example.com', 'boss@example.com', PASSWORD, is_staff=True)
        self.client.login(username='boss@example.com', password=PASSWORD)
        response = self.client.get(reverse('staff_overview'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['students'], 1)
        self.assertEqual(response.context['orgs_approved'], 1)
        self.assertEqual(response.context['orgs_pending'], 1)
        self.assertEqual(response.context['applications'], 1)
        self.assertContains(response, 'stu@example.com')


class SeedDemoTests(TestCase):
    def test_refuses_when_not_in_debug(self):
        with self.assertRaises(CommandError):
            call_command('seed_demo', stdout=StringIO())

    @override_settings(DEBUG=True)
    def test_creates_demo_data_once(self):
        for _ in range(2):
            call_command('seed_demo', stdout=StringIO())
        org = Organisation.objects.get(name='Demo Tech Ltd')
        self.assertEqual(org.status, Organisation.Status.APPROVED)
        self.assertEqual(Opportunity.objects.filter(organisation=org).count(), 3)
        self.assertTrue(User.objects.filter(username='demo.student@example.com').exists())
