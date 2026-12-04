from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


class OpportunityQuerySet(models.QuerySet):
    def open(self):
        """Opportunities students can see and apply for right now."""
        today = timezone.localdate()
        return (self.filter(status=Opportunity.Status.LIVE, slots__gt=0)
                .filter(Q(deadline__isnull=True) | Q(deadline__gte=today)))


class Opportunity(models.Model):
    class Status(models.TextChoices):
        LIVE = 'live', 'Live'
        CLOSED = 'closed', 'Closed by organisation'
        REMOVED = 'removed', 'Removed by admin'

    organisation = models.ForeignKey('accounts.Organisation', on_delete=models.CASCADE,
                                     related_name='opportunities')
    job_type = models.CharField(max_length=150)
    location = models.CharField(max_length=150)
    duration = models.CharField(max_length=100, blank=True, help_text='e.g. 3 months')
    deadline = models.DateField(null=True, blank=True, help_text='Last day to apply')
    slots = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    description = models.TextField()
    requirements = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.LIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = OpportunityQuerySet.as_manager()

    class Meta:
        ordering = ['-created_at']
        verbose_name_plural = 'opportunities'

    def __str__(self):
        return f'{self.organisation.name} - {self.job_type}'

    @property
    def state(self):
        """A human word for where this listing stands."""
        if self.status == self.Status.REMOVED:
            return 'Removed'
        if self.status == self.Status.CLOSED:
            return 'Closed'
        if self.deadline and self.deadline < timezone.localdate():
            return 'Expired'
        if self.slots <= 0:
            return 'Full'
        return 'Live'

    @property
    def is_open(self):
        return self.state == 'Live'


class Application(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'submitted', 'Submitted'
        SHORTLISTED = 'shortlisted', 'Shortlisted'
        ACCEPTED = 'accepted', 'Accepted'
        REJECTED = 'rejected', 'Not successful'
        WITHDRAWN = 'withdrawn', 'Withdrawn'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name='applications')
    opportunity = models.ForeignKey(Opportunity, on_delete=models.CASCADE,
                                    related_name='applications')
    full_name = models.CharField(max_length=150, blank=True, default='')
    phone = models.CharField(max_length=20, blank=True, default='')
    institution = models.CharField(max_length=150, blank=True, default='')
    course = models.CharField(max_length=150, blank=True, default='')
    message = models.TextField(blank=True, default='')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SUBMITTED)
    applied_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-applied_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'opportunity'],
                                    name='one_application_per_opportunity'),
        ]

    def __str__(self):
        return f'{self.user} -> {self.opportunity}'
