"""Custom user model with email-based authentication."""

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from apps.users.managers import CustomUserManager


class CustomUser(AbstractBaseUser, PermissionsMixin):
    """Custom user model using email as the primary identifier.

    Uses AbstractBaseUser for core authentication functionality and
    PermissionsMixin for Django's permission system integration.

    Attributes:
        email: Primary login identifier (unique, case-insensitive).
        username: Account username (required, never an email address).
        username_changed_at: Timestamp of the most recent successful username change.
        is_active: Whether the user account is enabled.
        is_staff: Whether the user can access Django admin.
        date_joined: Timestamp when the account was created.
    """

    # Username metadata for shared validation logic.
    USERNAME_STORAGE_MAX_LENGTH = 255
    USERNAME_INPUT_MIN_LENGTH = 3
    USERNAME_INPUT_MAX_LENGTH = 30
    USERNAME_INPUT_PATTERN = r"^(?=.{3,30}$)(?!\.)(?=.*[A-Za-z])[A-Za-z0-9_.]+$"

    email = models.EmailField(
        "email address",
        max_length=255,
        unique=True,
        db_index=True,
    )
    username = models.CharField(
        "username",
        max_length=USERNAME_STORAGE_MAX_LENGTH,
        db_index=True,
        help_text=(
            "3-30 characters: letters, numbers, '_' or '.', with at least one "
            "letter and not starting with '.'."
        ),
    )
    username_changed_at = models.DateTimeField(
        "username changed at",
        blank=True,
        null=True,
        help_text="Timestamp when the username was last changed by the user.",
    )
    is_active = models.BooleanField(
        "active",
        default=True,
        help_text=(
            "Designates whether this user should be treated as active. "
            "Unselect this instead of deleting accounts."
        ),
    )
    is_staff = models.BooleanField(
        "staff status",
        default=False,
        help_text="Designates whether the user can log into this admin site.",
    )
    is_email_verified = models.BooleanField(
        "email verified",
        default=False,
        help_text="Designates whether the user has verified their email address.",
    )
    date_joined = models.DateTimeField("date joined", default=timezone.now)

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["username_changed_at"]),
            models.Index(fields=["is_active", "is_staff"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(username=""),
                name="users_custom_username_non_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(username__contains="@"),
                name="users_custom_username_no_at_sign",
                violation_error_message="A username cannot contain '@'.",
            ),
            models.UniqueConstraint(
                Lower("username"),
                name="users_custom_username_ci_uniq",
            ),
        ]

    def __str__(self) -> str:
        """Return the email as the string representation."""
        return self.email

    def clean(self) -> None:
        """Normalize the email address."""
        super().clean()
        self.email = self.__class__.objects.normalize_email(self.email)


class EmailVerificationToken(models.Model):
    """One-time token for verifying a user's email address.

    Each user has at most one active token at a time (enforced by OneToOneField).
    Tokens are deleted upon successful verification or expiry rejection.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_verification_token",
    )
    token = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        verbose_name = "email verification token"
        verbose_name_plural = "email verification tokens"

    def __str__(self) -> str:
        return f"EmailVerificationToken(user={self.user_id})"


class WebAuthnCredential(models.Model):
    """A WebAuthn passkey credential registered by a user.

    Stores the public key material and metadata needed to verify
    authentication assertions. Each user may have up to 5 credentials
    (enforced at the service layer).
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="webauthn_credentials",
    )
    credential_id = models.BinaryField(
        max_length=1024,
        unique=True,
        help_text="WebAuthn credential identifier (opaque bytes from authenticator).",
    )
    public_key = models.BinaryField(
        max_length=1024,
        help_text="COSE-encoded public key for signature verification.",
    )
    sign_count = models.PositiveIntegerField(
        default=0,
        help_text="Signature counter for cloning detection.",
    )
    webauthn_user_id = models.BinaryField(
        max_length=64,
        help_text="Random user handle used during registration (NOT the DB PK).",
    )
    device_label = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="User-provided or auto-generated device label.",
    )
    is_enabled = models.BooleanField(
        default=True,
        help_text="False when disabled (e.g., cloning detected).",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "WebAuthn credential"
        verbose_name_plural = "WebAuthn credentials"
        indexes = [
            models.Index(fields=["user", "is_enabled"]),
        ]

    def __str__(self) -> str:
        label = self.device_label or "unnamed"
        return f"WebAuthnCredential({label}, user={self.user_id})"


class AccountDeletionInitiator(models.TextChoices):
    """Who started an account deletion request."""

    SELF = "self", "Self-service"
    ADMIN = "admin", "Administrator"


class AccountDeletionStatus(models.TextChoices):
    """Lifecycle states of an account deletion request."""

    PENDING = "pending", "Pending"
    CANCELLED = "cancelled", "Cancelled"
    PURGED = "purged", "Purged"
    FAILED = "failed", "Failed"


class AccountDeletionRequest(models.Model):
    """A scheduled deletion of one user account.

    The account is deactivated when the request is made and permanently
    purged once ``scheduled_purge_at`` has passed, unless the request is
    cancelled first. Each user has at most one request row; a new request
    after a cancellation or failure reuses and resets that row. After the
    purge ``user`` is null and ``user_id_snapshot`` keeps the old id for audit.
    """

    CANCEL_TOKEN_MAX_LENGTH = 64

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deletion_request",
        help_text="Account scheduled for deletion; null once purged.",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="User who made the request (the account holder or a superuser).",
    )
    initiator = models.CharField(
        max_length=16,
        choices=AccountDeletionInitiator.choices,
        help_text="Whether the request was self-service or made by an administrator.",
    )
    status = models.CharField(
        max_length=16,
        choices=AccountDeletionStatus.choices,
        default=AccountDeletionStatus.PENDING,
        help_text="Current lifecycle state of the request.",
    )
    requested_at = models.DateTimeField(default=timezone.now)
    scheduled_purge_at = models.DateTimeField(
        help_text="When the account becomes eligible for permanent deletion.",
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    purged_at = models.DateTimeField(null=True, blank=True)
    cancel_token = models.CharField(
        max_length=CANCEL_TOKEN_MAX_LENGTH,
        unique=True,
        null=True,
        blank=True,
        help_text="One-time token for the emailed cancel link; null once used.",
    )
    failure_reason = models.TextField(
        blank=True,
        default="",
        help_text="Why the most recent purge attempt did not delete the account.",
    )
    user_id_snapshot = models.PositiveBigIntegerField(
        help_text="Id of the account, kept after the purge for audit.",
    )

    class Meta:
        verbose_name = "account deletion request"
        verbose_name_plural = "account deletion requests"
        ordering = ["-requested_at", "-id"]
        indexes = [
            models.Index(fields=["status", "scheduled_purge_at"]),
        ]

    def __str__(self) -> str:
        return (
            f"AccountDeletionRequest(user={self.user_id_snapshot}, "
            f"status={self.status})"
        )
