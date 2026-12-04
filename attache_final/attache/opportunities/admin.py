from django.contrib import admin

from core import notifications
from .models import Application, Opportunity


@admin.register(Opportunity)
class OpportunityAdmin(admin.ModelAdmin):
    list_display = ('job_type', 'organisation', 'location', 'slots', 'deadline', 'status', 'created_at')
    list_filter = ('status', 'location')
    search_fields = ('job_type', 'location', 'organisation__name')
    actions = ['remove', 'restore']

    @admin.action(description='Remove selected listings (hide them; the organisation cannot re-open them)')
    def remove(self, request, queryset):
        count = queryset.update(status=Opportunity.Status.REMOVED)
        self.message_user(request, f'{count} listing(s) removed.')

    @admin.action(description='Restore selected listings (make them live)')
    def restore(self, request, queryset):
        count = queryset.update(status=Opportunity.Status.LIVE)
        self.message_user(request, f'{count} listing(s) restored.')


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'user', 'opportunity', 'status', 'applied_at')
    list_filter = ('status',)
    search_fields = ('full_name', 'user__username', 'opportunity__organisation__name')

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and 'status' in form.changed_data:
            notifications.application_status_changed(obj)
