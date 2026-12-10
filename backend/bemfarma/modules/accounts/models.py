"""Private persistence models of the accounts context.

Tables live in the `accounts` PostgreSQL schema. Other contexts reference users and
addresses only through UUID soft links (ADR 0013).
"""

import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.utils import timezone

from bemfarma.shared.brazil import BrazilianState


def schema_table(table: str) -> str:
    """Return a db_table value that PostgreSQL resolves inside the accounts schema."""
    return f'accounts"."{table}'


class UserManager(BaseUserManager['User']):
    def create_user(self, email: str, password: str | None = None, *, full_name: str = '') -> 'User':
        user = self.model(email=self.normalize_email(email).lower(), full_name=full_name)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, *, full_name: str = '') -> 'User':
        user = self.model(
            email=self.normalize_email(email).lower(),
            full_name=full_name,
            is_staff=True,
            is_superuser=True,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    """Authenticated person: customers and store staff. Login is by email.

    Django's group/permission tables are not linked: they live outside the accounts schema
    (ADR 0013). Until explicit roles exist, only active superusers hold admin permissions.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    cpf = models.CharField(
        max_length=11, blank=True, help_text='Digits only; empty for staff. Sensitive data.'
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = []

    class Meta:
        db_table = schema_table('user')
        constraints = [
            models.UniqueConstraint(fields=['cpf'], condition=~models.Q(cpf=''), name='accounts_user_cpf_uq'),
        ]

    def __str__(self) -> str:
        return str(self.id)

    def has_perm(self, perm: str, obj: object | None = None) -> bool:
        return self.is_active and self.is_superuser

    def has_module_perms(self, app_label: str) -> bool:
        return self.is_active and self.is_superuser


class Address(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='addresses')
    recipient_name = models.CharField(max_length=150)
    postal_code = models.CharField(max_length=8, help_text='CEP, digits only.')
    street = models.CharField(max_length=200)
    number = models.CharField(max_length=20)
    complement = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=2, choices=BrazilianState.choices)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = schema_table('address')
        constraints = [
            models.UniqueConstraint(
                fields=['user'], condition=models.Q(is_default=True), name='accounts_address_one_default_uq'
            ),
        ]

    def __str__(self) -> str:
        return str(self.id)
