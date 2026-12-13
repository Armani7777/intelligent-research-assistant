from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from .models import User, Workspace


@transaction.atomic
def register_user(*, email: str, password: str, display_name: str = "") -> User:
    """Create a user and their workspace atomically. Password validators run before anything is written."""
    candidate = User(email=email.lower(), display_name=display_name)
    validate_password(password, user=candidate)
    user = User.objects.create_user(email=email, password=password, display_name=display_name)
    Workspace.objects.create(owner=user)
    return user
