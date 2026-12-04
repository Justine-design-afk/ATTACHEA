def user_role(request):
    """Adds 'my_org' to every template: the logged-in user's Organisation, or None for students."""
    org = None
    user = getattr(request, 'user', None)
    if user is not None and user.is_authenticated:
        from .models import Organisation
        org = Organisation.objects.filter(user=user).first()
    return {'my_org': org}
