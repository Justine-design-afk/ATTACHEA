import re

from django import forms


class BootstrapMixin:
    """Gives every field the Bootstrap 'form-control' look."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


def clean_phone_number(value):
    """Accepts 0712 345 678, +254712345678, (020) 123-4567 ... Returns it without spaces or dashes."""
    value = (value or '').strip()
    digits = re.sub(r'\D', '', value)
    if not re.fullmatch(r'\+?[\d\s\-()]+', value) or not 9 <= len(digits) <= 15:
        raise forms.ValidationError('Enter a valid phone number, e.g. 0712345678.')
    return re.sub(r'[\s\-]', '', value)
