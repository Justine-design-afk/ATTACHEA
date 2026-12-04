from django import forms
from django.utils import timezone

from core.forms import BootstrapMixin, clean_phone_number
from .models import Application, Opportunity


class OpportunityForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Opportunity
        fields = ['job_type', 'location', 'slots', 'duration', 'deadline', 'description', 'requirements']
        labels = {
            'job_type': 'Job type / department',
            'location': 'Location',
            'slots': 'Slots available',
            'duration': 'Duration (optional)',
            'deadline': 'Application deadline (optional)',
            'description': 'About the attachment',
            'requirements': 'Requirements (optional)',
        }
        widgets = {
            'job_type': forms.TextInput(attrs={'placeholder': 'e.g. Software development'}),
            'location': forms.TextInput(attrs={'placeholder': 'e.g. Nairobi, Thika'}),
            'slots': forms.NumberInput(attrs={'min': 1, 'placeholder': 'How many students can you take?'}),
            'duration': forms.TextInput(attrs={'placeholder': 'e.g. 3 months'}),
            'deadline': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'description': forms.Textarea(attrs={'rows': 5, 'placeholder': 'What will the student do and learn?'}),
            'requirements': forms.Textarea(attrs={'rows': 3, 'placeholder': 'e.g. 3rd year IT student, basic Python'}),
        }

    def clean_deadline(self):
        deadline = self.cleaned_data.get('deadline')
        unchanged = bool(self.instance.pk) and deadline == self.instance.deadline
        if deadline and deadline < timezone.localdate() and not unchanged:
            raise forms.ValidationError('The deadline cannot be in the past.')
        return deadline


class ApplicationForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Application
        fields = ['full_name', 'phone', 'institution', 'course', 'message']
        labels = {
            'full_name': 'Full name',
            'phone': 'Phone number',
            'institution': 'University / college',
            'course': 'Course (optional)',
            'message': 'Short message to the organisation (optional)',
        }
        widgets = {
            'phone': forms.TextInput(attrs={'placeholder': 'e.g. 0712345678'}),
            'message': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('full_name', 'phone', 'institution'):
            self.fields[name].required = True

    def clean_phone(self):
        return clean_phone_number(self.cleaned_data['phone'])
