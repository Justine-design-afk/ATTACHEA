import re

from django.conf import settings
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from core.sample_data import PASSWORD, make_org, make_student
from .models import Organisation


class StudentAccountTests(TestCase):
    def test_signup_creates_user_logs_in_and_sends_welcome_email(self):
        response = self.client.post(reverse('signup'), {
            'email': 'Student@Example.com', 'password': PASSWORD, 'confirm_password': PASSWORD})
        self.assertRedirects(response, reverse('opportunity_list'))
        self.assertTrue(User.objects.filter(username='student@example.com').exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['student@example.com'])

    def test_signup_rejects_mismatched_passwords(self):
        response = self.client.post(reverse('signup'), {
            'email': 'a@example.com', 'password': PASSWORD, 'confirm_password': 'Different!234'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username='a@example.com').exists())

    def test_signup_rejects_duplicate_email(self):
        make_student('dup@example.com')
        response = self.client.post(reverse('signup'), {
            'email': 'DUP@example.com', 'password': PASSWORD, 'confirm_password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(email__iexact='dup@example.com').count(), 1)

    def test_login_is_case_insensitive_and_student_lands_on_home(self):
        make_student('stu@example.com')
        response = self.client.post(reverse('login'), {
            'username': 'STU@Example.com', 'password': PASSWORD}, follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse('home'))


class OrganisationAccountTests(TestCase):
    data = {'name': 'NewCo', 'email': 'NewCo@Example.com', 'phone': '0712345678',
            'password': PASSWORD, 'confirm_password': PASSWORD}

    def test_signup_creates_pending_organisation_and_emails_it(self):
        response = self.client.post(reverse('org_register'), self.data)
        self.assertRedirects(response, reverse('org_dashboard'))
        org = Organisation.objects.get(name='NewCo')
        self.assertEqual(org.status, Organisation.Status.PENDING)
        self.assertEqual(org.user.email, 'newco@example.com')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['newco@example.com'])

    @override_settings(AUTO_APPROVE_ORGANISATIONS=True)
    def test_auto_approve_switch(self):
        self.client.post(reverse('org_register'), self.data)
        self.assertEqual(Organisation.objects.get(name='NewCo').status, Organisation.Status.APPROVED)

    def test_bad_phone_is_rejected_and_no_account_is_made(self):
        response = self.client.post(reverse('org_register'), dict(self.data, phone='abc'))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Organisation.objects.exists())
        self.assertFalse(User.objects.filter(username='newco@example.com').exists())

    def test_organisation_login_lands_on_dashboard(self):
        make_org()
        response = self.client.post(reverse('login'), {
            'username': 'org@example.com', 'password': PASSWORD}, follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse('org_dashboard'))

    def test_student_cannot_register_an_organisation_while_logged_in(self):
        make_student('stu@example.com')
        self.client.login(username='stu@example.com', password=PASSWORD)
        response = self.client.get(reverse('org_register'))
        self.assertRedirects(response, reverse('home'))


class PasswordResetTests(TestCase):
    def test_reset_email_is_sent_with_a_link(self):
        make_student('stu@example.com')
        response = self.client.post(reverse('password_reset'), {'email': 'stu@example.com'})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/reset/', mail.outbox[0].body)
        self.assertIn(settings.SITE_URL, mail.outbox[0].body)

    def test_unknown_email_sends_nothing(self):
        response = self.client.post(reverse('password_reset'), {'email': 'nobody@example.com'})
        self.assertRedirects(response, reverse('password_reset_done'))
        self.assertEqual(len(mail.outbox), 0)

    def test_full_reset_flow(self):
        make_student('stu@example.com')
        self.client.post(reverse('password_reset'), {'email': 'stu@example.com'})
        link = re.search(r'(/reset/\S+)', mail.outbox[0].body).group(1)
        response = self.client.get(link, follow=True)
        set_password_url = response.redirect_chain[-1][0]
        response = self.client.post(set_password_url, {
            'new_password1': 'BrandNew!98765', 'new_password2': 'BrandNew!98765'})
        self.assertRedirects(response, reverse('password_reset_complete'))
        self.client.logout()
        self.assertTrue(self.client.login(username='stu@example.com', password='BrandNew!98765'))
