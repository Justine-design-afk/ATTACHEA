from datetime import timedelta

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organisation, StudentProfile
from core.sample_data import APPLY_DATA, PASSWORD, make_opportunity, make_org, make_student
from .models import Application, Opportunity


class StateTests(TestCase):
    def test_state_and_open_queryset(self):
        org = make_org()
        today = timezone.localdate()
        live = make_opportunity(org, job_type='LiveJob')
        today_ok = make_opportunity(org, job_type='TodayJob', deadline=today)
        full = make_opportunity(org, job_type='FullJob', slots=0)
        closed = make_opportunity(org, job_type='ClosedJob', status=Opportunity.Status.CLOSED)
        expired = make_opportunity(org, job_type='ExpiredJob', deadline=today - timedelta(days=1))
        removed = make_opportunity(org, job_type='RemovedJob', status=Opportunity.Status.REMOVED)
        self.assertEqual({o.job_type for o in Opportunity.objects.open()}, {'LiveJob', 'TodayJob'})
        self.assertEqual([o.state for o in (live, today_ok, full, closed, expired, removed)],
                         ['Live', 'Live', 'Full', 'Closed', 'Expired', 'Removed'])


class ListingTests(TestCase):
    def test_only_open_listings_are_shown(self):
        org = make_org()
        make_opportunity(org, job_type='ShownJob')
        make_opportunity(org, job_type='ClosedJob', status=Opportunity.Status.CLOSED)
        make_opportunity(org, job_type='FullJob', slots=0)
        make_opportunity(org, job_type='ExpiredJob', deadline=timezone.localdate() - timedelta(days=1))
        response = self.client.get(reverse('opportunity_list'))
        self.assertContains(response, 'ShownJob')
        for hidden in ('ClosedJob', 'FullJob', 'ExpiredJob'):
            self.assertNotContains(response, hidden)

    def test_search_matches_job_location_and_organisation(self):
        make_opportunity(make_org(name='Alpha Ltd'), job_type='Welding', location='Thika')
        make_opportunity(make_org('b@example.com', 'Beta Ltd'), job_type='Baking', location='Mombasa')
        self.assertContains(self.client.get(reverse('opportunity_list'), {'q': 'alpha'}), 'Welding')
        self.assertNotContains(self.client.get(reverse('opportunity_list'), {'q': 'alpha'}), 'Baking')
        self.assertContains(self.client.get(reverse('opportunity_list'), {'q': 'mombasa'}), 'Baking')
        self.assertContains(self.client.get(reverse('opportunity_list'), {'q': 'weld'}), 'Welding')

    def test_pagination(self):
        org = make_org()
        for i in range(10):
            make_opportunity(org, job_type=f'Job {i}')
        first = self.client.get(reverse('opportunity_list'))
        second = self.client.get(reverse('opportunity_list'), {'page': 2})
        self.assertEqual(len(first.context['page']), 9)
        self.assertEqual(len(second.context['page']), 1)


class DetailTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.opp = make_opportunity(self.org)
        self.url = reverse('opportunity_detail', args=[self.opp.pk])

    def test_visitor_sees_basics_only(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'Acme Ltd')
        self.assertNotContains(response, 'Build things.')
        self.assertNotContains(response, 'org@example.com')

    def test_logged_in_student_sees_everything_without_paying(self):
        make_student()
        self.client.login(username='stu@example.com', password=PASSWORD)
        response = self.client.get(self.url)
        self.assertContains(response, 'org@example.com')
        self.assertContains(response, 'Build things.')
        self.assertContains(response, 'Apply now')

    def test_visitor_is_asked_to_log_in(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'Log in')
        self.assertNotContains(response, 'Build things.')

    def test_closed_listing_is_hidden_from_public_but_not_from_owner_or_staff(self):
        self.opp.status = Opportunity.Status.CLOSED
        self.opp.save()
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.login(username='org@example.com', password=PASSWORD)
        owner_view = self.client.get(self.url)
        self.assertEqual(owner_view.status_code, 200)
        self.assertContains(owner_view, 'Build things.')
        self.client.logout()
        User.objects.create_user('boss@example.com', 'boss@example.com', PASSWORD, is_staff=True)
        self.client.login(username='boss@example.com', password=PASSWORD)
        self.assertEqual(self.client.get(self.url).status_code, 200)


class OrganisationPostingTests(TestCase):
    form = {'job_type': 'Accounting', 'location': 'Thika', 'slots': 3, 'duration': '3 months',
            'deadline': '', 'description': 'Help with the books.', 'requirements': ''}

    def test_pending_organisation_cannot_post(self):
        make_org(status=Organisation.Status.PENDING)
        self.client.login(username='org@example.com', password=PASSWORD)
        response = self.client.post(reverse('opportunity_create'), self.form)
        self.assertRedirects(response, reverse('org_dashboard'))
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_approved_organisation_post_goes_live_immediately(self):
        org = make_org()
        self.client.login(username='org@example.com', password=PASSWORD)
        response = self.client.post(reverse('opportunity_create'), self.form)
        self.assertRedirects(response, reverse('org_dashboard'))
        opp = Opportunity.objects.get()
        self.assertEqual((opp.organisation, opp.status, opp.slots), (org, Opportunity.Status.LIVE, 3))
        self.client.logout()
        listing = self.client.get(reverse('opportunity_list'))
        self.assertContains(listing, 'Accounting')
        self.assertContains(listing, 'Acme Ltd')
        self.assertEqual([m.to for m in mail.outbox], [['org@example.com']])

    def test_deadline_in_the_past_is_rejected(self):
        make_org()
        self.client.login(username='org@example.com', password=PASSWORD)
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.client.post(reverse('opportunity_create'), dict(self.form, deadline=yesterday))
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_description_is_required(self):
        make_org()
        self.client.login(username='org@example.com', password=PASSWORD)
        self.client.post(reverse('opportunity_create'), dict(self.form, description=''))
        self.assertEqual(Opportunity.objects.count(), 0)

    def test_close_and_reopen(self):
        org = make_org()
        opp = make_opportunity(org)
        self.client.login(username='org@example.com', password=PASSWORD)
        url = reverse('opportunity_toggle', args=[opp.pk])
        self.client.post(url)
        opp.refresh_from_db()
        self.assertEqual(opp.status, Opportunity.Status.CLOSED)
        self.assertNotContains(self.client.get(reverse('opportunity_list')), 'Acme Ltd')
        self.client.post(url)
        opp.refresh_from_db()
        self.assertEqual(opp.status, Opportunity.Status.LIVE)

    def test_removed_listing_cannot_be_reopened_by_the_organisation(self):
        org = make_org()
        opp = make_opportunity(org, status=Opportunity.Status.REMOVED)
        self.client.login(username='org@example.com', password=PASSWORD)
        self.client.post(reverse('opportunity_toggle', args=[opp.pk]))
        opp.refresh_from_db()
        self.assertEqual(opp.status, Opportunity.Status.REMOVED)

    def test_edit_own_listing_only(self):
        org = make_org()
        make_org('other@example.com', 'Other Ltd')
        opp = make_opportunity(org)
        url = reverse('opportunity_edit', args=[opp.pk])
        self.client.login(username='other@example.com', password=PASSWORD)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.logout()
        self.client.login(username='org@example.com', password=PASSWORD)
        response = self.client.post(url, dict(self.form, location='Mombasa', slots=9))
        self.assertRedirects(response, reverse('org_dashboard'))
        opp.refresh_from_db()
        self.assertEqual((opp.location, opp.slots), ('Mombasa', 9))

    def test_editing_an_old_deadline_unchanged_is_allowed(self):
        org = make_org()
        past = timezone.localdate() - timedelta(days=5)
        opp = make_opportunity(org, deadline=past)
        self.client.login(username='org@example.com', password=PASSWORD)
        response = self.client.post(reverse('opportunity_edit', args=[opp.pk]),
                                    dict(self.form, deadline=past.isoformat(), slots=7))
        self.assertRedirects(response, reverse('org_dashboard'))

    def test_students_cannot_open_organisation_pages(self):
        make_student()
        self.client.login(username='stu@example.com', password=PASSWORD)
        for name in ['org_dashboard', 'opportunity_create']:
            self.assertRedirects(self.client.get(reverse(name)), reverse('home'))


class ApplyTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.opp = make_opportunity(self.org, slots=2)
        self.student = make_student()
        self.client.login(username='stu@example.com', password=PASSWORD)
        self.url = reverse('apply', args=[self.opp.pk])

    def test_apply_page_loads(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_apply_saves_details_takes_a_slot_and_sends_both_emails(self):
        response = self.client.post(self.url, APPLY_DATA)
        self.assertRedirects(response, reverse('my_applications'))
        application = Application.objects.get()
        self.assertEqual((application.full_name, application.institution),
                         ('Jane Student', 'University of Nairobi'))
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.slots, 1)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), ['org@example.com', 'stu@example.com'])
        org_mail = next(m for m in mail.outbox if m.to == ['org@example.com'])
        self.assertIn('Jane Student', org_mail.body)

    def test_details_are_remembered_and_prefilled_next_time(self):
        self.client.post(self.url, APPLY_DATA)
        profile = StudentProfile.objects.get(user=self.student)
        self.assertEqual(profile.institution, 'University of Nairobi')
        other = make_opportunity(self.org, job_type='Second job')
        response = self.client.get(reverse('apply', args=[other.pk]))
        self.assertEqual(response.context['form'].initial['full_name'], 'Jane Student')

    def test_cannot_apply_twice(self):
        self.client.post(self.url, APPLY_DATA)
        response = self.client.post(self.url, APPLY_DATA)
        self.assertRedirects(response, reverse('my_applications'))
        self.assertEqual(Application.objects.count(), 1)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.slots, 1)

    def test_missing_details_are_rejected(self):
        response = self.client.post(self.url, {'full_name': '', 'phone': '', 'institution': ''})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Application.objects.count(), 0)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.slots, 2)

    def test_last_slot_closes_the_listing(self):
        self.opp.slots = 1
        self.opp.save()
        self.client.post(self.url, APPLY_DATA)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.slots, 0)
        self.assertNotContains(self.client.get(reverse('opportunity_list')), 'Acme Ltd')
        make_student('second@example.com')
        self.client.logout()
        self.client.login(username='second@example.com', password=PASSWORD)
        response = self.client.post(self.url, APPLY_DATA)
        self.assertRedirects(response, reverse('opportunity_list'))
        self.assertEqual(Application.objects.count(), 1)

    def test_cannot_apply_to_closed_or_expired_listings(self):
        self.opp.status = Opportunity.Status.CLOSED
        self.opp.save()
        self.client.post(self.url, APPLY_DATA)
        self.opp.status = Opportunity.Status.LIVE
        self.opp.deadline = timezone.localdate() - timedelta(days=1)
        self.opp.save()
        self.client.post(self.url, APPLY_DATA)
        self.assertEqual(Application.objects.count(), 0)

    def test_a_student_can_apply_with_no_payment_and_no_limit(self):
        make_student('fresh@example.com')
        self.client.logout()
        self.client.login(username='fresh@example.com', password=PASSWORD)
        for i in range(6):
            opp = make_opportunity(self.org, job_type=f'Extra {i}')
            response = self.client.post(reverse('apply', args=[opp.pk]), APPLY_DATA)
            self.assertRedirects(response, reverse('my_applications'))
        self.assertEqual(Application.objects.filter(user__username='fresh@example.com').count(), 6)

    def test_organisations_cannot_apply(self):
        self.client.logout()
        self.client.login(username='org@example.com', password=PASSWORD)
        self.assertRedirects(self.client.post(self.url, APPLY_DATA), reverse('org_dashboard'))
        self.assertEqual(Application.objects.count(), 0)

    def test_apply_requires_login(self):
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response['Location'])


class WithdrawTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.opp = make_opportunity(self.org, slots=2)
        self.student = make_student()
        self.client.login(username='stu@example.com', password=PASSWORD)
        self.client.post(reverse('apply', args=[self.opp.pk]), APPLY_DATA)
        self.application = Application.objects.get()
        mail.outbox.clear()

    def test_withdraw_returns_the_slot_and_tells_the_organisation(self):
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.slots, 1)
        response = self.client.post(reverse('withdraw_application', args=[self.application.pk]))
        self.assertRedirects(response, reverse('my_applications'))
        self.application.refresh_from_db()
        self.opp.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.WITHDRAWN)
        self.assertEqual(self.opp.slots, 2)
        self.assertEqual([m.to for m in mail.outbox], [['org@example.com']])

    def test_cannot_withdraw_twice(self):
        url = reverse('withdraw_application', args=[self.application.pk])
        self.client.post(url)
        self.client.post(url)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.slots, 2)

    def test_cannot_withdraw_an_accepted_application(self):
        self.application.status = Application.Status.ACCEPTED
        self.application.save()
        self.client.post(reverse('withdraw_application', args=[self.application.pk]))
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.ACCEPTED)

    def test_cannot_withdraw_someone_elses_application(self):
        make_student('other@example.com')
        self.client.logout()
        self.client.login(username='other@example.com', password=PASSWORD)
        response = self.client.post(reverse('withdraw_application', args=[self.application.pk]))
        self.assertEqual(response.status_code, 404)


class DashboardTests(TestCase):
    def setUp(self):
        self.org = make_org()
        self.opp = make_opportunity(self.org)
        self.student = make_student()
        self.application = Application.objects.create(
            user=self.student, opportunity=self.opp, **APPLY_DATA)
        self.client.login(username='org@example.com', password=PASSWORD)

    def test_dashboard_counts_applicants_but_not_withdrawn_ones(self):
        withdrawn_student = make_student('w@example.com')
        Application.objects.create(user=withdrawn_student, opportunity=self.opp,
                                   status=Application.Status.WITHDRAWN, **APPLY_DATA)
        response = self.client.get(reverse('org_dashboard'))
        self.assertEqual(response.context['total_applicants'], 1)
        self.assertEqual(response.context['live_count'], 1)
        self.assertContains(response, 'Applicants')

    def test_applicants_page_shows_who_applied(self):
        response = self.client.get(reverse('opportunity_applicants', args=[self.opp.pk]))
        for text in ('Jane Student', 'stu@example.com', 'University of Nairobi'):
            self.assertContains(response, text)

    def test_other_organisation_cannot_see_applicants(self):
        make_org('other@example.com', 'Other Ltd')
        self.client.logout()
        self.client.login(username='other@example.com', password=PASSWORD)
        self.assertEqual(
            self.client.get(reverse('opportunity_applicants', args=[self.opp.pk])).status_code, 404)
        self.assertEqual(
            self.client.get(reverse('applicants_export', args=[self.opp.pk])).status_code, 404)

    def test_csv_export(self):
        self.application.full_name = '=SUM(1+1)'
        self.application.save()
        response = self.client.get(reverse('applicants_export', args=[self.opp.pk]))
        self.assertTrue(response['Content-Type'].startswith('text/csv'))
        content = response.content.decode()
        self.assertIn('Name,Email,Phone', content)
        self.assertIn('stu@example.com', content)
        self.assertIn("'=SUM(1+1)", content)

    def test_status_change_updates_and_emails_student(self):
        url = reverse('update_application_status', args=[self.application.pk])
        response = self.client.post(url, {'status': 'accepted'})
        self.assertRedirects(response, reverse('opportunity_applicants', args=[self.opp.pk]))
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.ACCEPTED)
        self.assertEqual([m.to for m in mail.outbox], [['stu@example.com']])
        self.assertIn('Accepted', mail.outbox[0].body)

    def test_invalid_or_withdrawn_status_is_ignored(self):
        url = reverse('update_application_status', args=[self.application.pk])
        self.client.post(url, {'status': 'hacked'})
        self.client.post(url, {'status': 'withdrawn'})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)
        self.assertEqual(len(mail.outbox), 0)

    def test_withdrawn_application_cannot_be_changed_by_organisation(self):
        self.application.status = Application.Status.WITHDRAWN
        self.application.save()
        self.client.post(reverse('update_application_status', args=[self.application.pk]),
                         {'status': 'accepted'})
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.WITHDRAWN)

    def test_other_organisation_cannot_change_status(self):
        make_org('other@example.com', 'Other Ltd')
        self.client.logout()
        self.client.login(username='other@example.com', password=PASSWORD)
        response = self.client.post(reverse('update_application_status', args=[self.application.pk]),
                                    {'status': 'accepted'})
        self.assertEqual(response.status_code, 404)
        self.application.refresh_from_db()
        self.assertEqual(self.application.status, Application.Status.SUBMITTED)


class MyApplicationsTests(TestCase):
    def test_student_sees_own_applications_only(self):
        org = make_org()
        opp = make_opportunity(org, job_type='VisibleJob')
        mine = make_student('mine@example.com')
        theirs = make_student('theirs@example.com')
        Application.objects.create(user=mine, opportunity=opp, **APPLY_DATA)
        hidden_opp = make_opportunity(org, job_type='NotMineJob')
        Application.objects.create(user=theirs, opportunity=hidden_opp, **APPLY_DATA)
        self.client.login(username='mine@example.com', password=PASSWORD)
        response = self.client.get(reverse('my_applications'))
        self.assertContains(response, 'VisibleJob')
        self.assertNotContains(response, 'NotMineJob')
