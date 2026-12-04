from django.conf import settings
from django.db import models


class Organisation(models.Model):
    """A company that posts attachment opportunities. One login account = one organisation."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Awaiting approval'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='organisation')
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class StudentProfile(models.Model):
    """Details a student typed once, so the application form can be pre-filled next time."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name='student_profile')
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20)
    institution = models.CharField(max_length=150)
    course = models.CharField(max_length=150, blank=True)

    def __str__(self):
        return f'{self.full_name} ({self.user.email})'
