"""Small helpers that build sample data for the test files."""
from django.contrib.auth.models import User

from accounts.models import Organisation
from opportunities.models import Opportunity

PASSWORD = 'StrongPass!234'

APPLY_DATA = {
    'full_name': 'Jane Student', 'phone': '0712345678', 'institution': 'University of Nairobi',
    'course': 'Computer Science', 'message': 'I would love to learn.',
}


def make_org(email='org@example.com', name='Acme Ltd', status=Organisation.Status.APPROVED):
    user = User.objects.create_user(email, email, PASSWORD)
    return Organisation.objects.create(user=user, name=name, phone='0712345678', status=status)


def make_opportunity(org, **extra):
    data = dict(job_type='IT', location='Nairobi', slots=2,
                description='Build things.', requirements='Python')
    data.update(extra)
    return Opportunity.objects.create(organisation=org, **data)


def make_student(email='stu@example.com'):
    return User.objects.create_user(email, email, PASSWORD)
