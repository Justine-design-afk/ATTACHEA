from django.contrib import admin

from core import notifications
from opportunities.models import Opportunity
from .models import Organisation, StudentProfile


@admin.register(Organisation)
class OrganisationAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'phone', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('name', 'user__email', 'phone')
    actions = ['approve', 'reject']

    @admin.action(description='Approve selected organisations (their listings go live immediately)')
    def approve(self, request, queryset):
        count = 0
        for organisation in queryset.exclude(status=Organisation.Status.APPROVED):
            organisation.status = Organisation.Status.APPROVED
            organisation.save(update_fields=['status'])
            notifications.organisation_approved(organisation)
            count += 1
        self.message_user(request, f'{count} organisation(s) approved and emailed.')

    @admin.action(description='Reject selected organisations (removes their listings)')
    def reject(self, request, queryset):
        count = 0
        for organisation in queryset.exclude(status=Organisation.Status.REJECTED):
            organisation.status = Organisation.Status.REJECTED
            organisation.save(update_fields=['status'])
            organisation.opportunities.update(status=Opportunity.Status.REMOVED)
            notifications.organisation_rejected(organisation)
            count += 1
        self.message_user(request, f'{count} organisation(s) rejected and emailed.')


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'user', 'phone', 'institution', 'course')
    search_fields = ('full_name', 'user__email', 'institution')
