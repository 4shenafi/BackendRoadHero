"""
Custom User model and profile models for RoadHero.

User roles:
  - DRIVER: End users who request roadside assistance
  - SERVICE_PROVIDER: Businesses providing roadside services (choose categories dynamically)
  - TECHNICIAN: Mechanics / staff working under a service provider
  - ADMIN: System administrators
"""

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.contrib.gis.db import models as gis_models
from django.db import models

from apps.core.models import TimeStampedModel
from apps.users.managers import UserManager


class User(AbstractBaseUser, PermissionsMixin, TimeStampedModel):
    """
    Custom user model using phone number as the primary identifier.
    Standard practice for the Ethiopian market where email usage is low.
    """

    class Role(models.TextChoices):
        DRIVER = "DRIVER", "Driver"
        SERVICE_PROVIDER = "SERVICE_PROVIDER", "Service Provider"
        TECHNICIAN = "TECHNICIAN", "Technician"
        ADMIN = "ADMIN", "Administrator"

    class Language(models.TextChoices):
        EN = "EN", "English"
        AM = "AM", "Amharic"

    phone_number = models.CharField(max_length=15, unique=True, db_index=True)
    full_name = models.CharField(max_length=255)
    email = models.EmailField(blank=True, default="", help_text="Optional email address.")
    profile_picture_url = models.URLField(
        blank=True, default="",
        help_text="URL to profile picture (uploaded via S3 presigned URL).",
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.EN
    )

    # Push notifications
    device_token = models.CharField(
        max_length=255, blank=True, default="",
        help_text="FCM device token for push notifications.",
    )
    push_notifications = models.BooleanField(
        default=True,
        help_text="Whether push notifications are enabled.",
    )

    is_verified = models.BooleanField(
        default=False, help_text="Whether phone number is OTP-verified."
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UserManager()

    USERNAME_FIELD = "phone_number"
    REQUIRED_FIELDS = ["full_name", "role"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        """Auto-populate email for Chapa compliance if missing or invalid."""
        import re
        if not self.email or "@" not in self.email:
            _raw_name = self.full_name.lower().replace(" ", "") if self.full_name else "user"
            _raw_name = re.sub(r'[^a-z0-9]', '', _raw_name)
            if not _raw_name:
                _raw_name = f"user{self.id or 'new'}"
            _phone_suffix = (self.phone_number or "")[-5:].replace("+", "")
            self.email = f"{_raw_name}{_phone_suffix}@gmail.com"
            
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.full_name} ({self.phone_number})"

    @property
    def is_driver(self):
        return self.role == self.Role.DRIVER

    @property
    def is_provider(self):
        return self.role == self.Role.SERVICE_PROVIDER

    @property
    def is_technician(self):
        return self.role == self.Role.TECHNICIAN

    @property
    def is_admin_user(self):
        return self.role == self.Role.ADMIN


class CarMake(models.Model):
    """Lookup table for car manufacturers — used in driver registration dropdown."""

    name = models.CharField(max_length=100, unique=True)
    logo = models.ImageField(upload_to="car_makes/", null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Car Make"
        verbose_name_plural = "Car Makes"

    def __str__(self):
        return self.name


class VehicleModel(models.Model):
    """Lookup table for vehicle models — linked to a CarMake."""

    make = models.ForeignKey(
        CarMake,
        on_delete=models.CASCADE,
        related_name="models",
    )
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ["name"]
        verbose_name = "Vehicle Model"
        verbose_name_plural = "Vehicle Models"
        unique_together = ("make", "name")

    def __str__(self):
        return f"{self.make.name} {self.name}"


class Vehicle(TimeStampedModel):
    """
    A vehicle owned by a driver. Drivers can have multiple vehicles.
    Used for AI diagnostics and service request context.
    """

    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="vehicles",
        limit_choices_to={"role": "DRIVER"},
    )
    make = models.ForeignKey(
        CarMake,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vehicles",
    )
    model = models.ForeignKey(
        VehicleModel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vehicles",
    )
    year = models.PositiveIntegerField(null=True, blank=True)
    plate_number = models.CharField(max_length=20, blank=True, default="")
    last_inspection_date = models.DateField(
        null=True, blank=True,
        help_text="Last vehicle inspection date for reminders.",
    )

    class Meta:
        verbose_name = "Vehicle"
        verbose_name_plural = "Vehicles"
        ordering = ["-created_at"]

    def __str__(self):
        make_name = self.make.name if self.make else "Unknown"
        model_name = self.model.name if self.model else ""
        return f"{make_name} {model_name} ({self.plate_number})"


class DriverProfile(TimeStampedModel):
    """
    Extended profile for Driver users.
    Vehicle details are now stored in the Vehicle model.
    Legacy car_make/car_model/plate_number kept for backward compatibility.
    """

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="driver_profile"
    )
    car_make = models.ForeignKey(
        CarMake,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="drivers",
    )
    car_model = models.CharField(max_length=100, blank=True, default="")
    plate_number = models.CharField(max_length=20, blank=True, default="")
    emergency_contact = models.CharField(max_length=15, blank=True, default="")
    last_inspection_date = models.DateField(
        null=True, blank=True, help_text="Last vehicle inspection date for reminders."
    )
    rating_avg = models.DecimalField(
        max_digits=3, decimal_places=2, default=0.00,
        help_text="Cached average rating."
    )
    rating_count = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Driver Profile"
        verbose_name_plural = "Driver Profiles"

    def __str__(self):
        return f"Driver: {self.user.full_name}"


class ProviderProfile(TimeStampedModel):
    """
    Extended profile for Service Provider users.
    Providers dynamically select one or more service categories they offer.
    Includes PostGIS location, verification status, coverage area, and subscription.
    """

    class VerificationStatus(models.TextChoices):
        PENDING = "PENDING", "Pending Verification"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        SUSPENDED = "SUSPENDED", "Suspended"

    class SubscriptionStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        TRIAL = "TRIAL", "Free Trial"
        PENDING_RENEWAL = "PENDING_RENEWAL", "Pending Renewal Approval"
        EXPIRED = "EXPIRED", "Expired"
        NONE = "NONE", "No Subscription"

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="provider_profile"
    )
    business_name = models.CharField(max_length=255, blank=True, default="")

    # Service categories — providers choose one or more dynamically
    service_categories = models.ManyToManyField(
        "services.ServiceCategory",
        blank=True,
        related_name="providers",
        help_text="Service categories this provider offers.",
    )

    service_specializations = models.JSONField(
        default=list, blank=True,
        help_text='e.g. ["electric_vehicle", "toyota", "hyundai"]',
    )

    # Location (PostGIS)
    location = gis_models.PointField(
        null=True, blank=True, srid=4326,
        help_text="GPS coordinates (SRID 4326 = WGS84).",
    )
    address = models.CharField(max_length=500, blank=True, default="")

    # Verification
    verification_status = models.CharField(
        max_length=20,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING,
    )
    rejection_reason = models.TextField(blank=True, default="")

    # Onboarding state
    onboarding_step = models.PositiveSmallIntegerField(
        default=1,
        help_text="Current onboarding step (1-4). 4 = complete.",
    )

    # Document URLs (uploaded via S3 presigned URL)
    # Using CharField instead of URLField to avoid Django validation on empty/partial values
    tin_number = models.CharField(max_length=50, blank=True, default="")
    business_license_url = models.CharField(
        max_length=500, blank=True, default="",
        help_text="URL to uploaded business license.",
    )
    tin_certificate_url = models.CharField(
        max_length=500, blank=True, default="",
        help_text="URL to uploaded TIN certificate.",
    )
    owner_id_url = models.CharField(
        max_length=500, blank=True, default="",
        help_text="URL to uploaded owner ID front.",
    )

    # Public profile / gallery
    public_phone = models.CharField(max_length=15, blank=True, default="")
    facebook_url = models.URLField(blank=True, default="")
    telegram_channel = models.URLField(blank=True, default="")
    address_instructions = models.TextField(
        blank=True, default="",
        help_text="Specific directions for drivers to find the garage.",
    )
    gallery_urls = models.JSONField(
        default=list, blank=True,
        help_text='List of image URLs showing the garage/shop.',
    )

    # Availability
    is_online = models.BooleanField(
        default=False,
        help_text="Provider is available and appears in search results.",
    )
    coverage_radius_km = models.DecimalField(
        max_digits=5, decimal_places=2, default=10.00,
        help_text="Maximum service distance in km.",
    )
    working_hours = models.JSONField(
        default=dict, blank=True,
        help_text='e.g. {"mon": "08:00-18:00", "tue": "08:00-18:00", ...}',
    )

    # Ratings
    rating_avg = models.DecimalField(
        max_digits=3, decimal_places=2, default=0.00
    )
    rating_count = models.PositiveIntegerField(default=0)

    # Subscription
    subscription_status = models.CharField(
        max_length=20,
        choices=SubscriptionStatus.choices,
        default=SubscriptionStatus.NONE,
    )
    subscription_end_date = models.DateTimeField(null=True, blank=True)
    trial_start_date = models.DateTimeField(
        null=True, blank=True,
        help_text="When the 30-day free trial started.",
    )

    # Notification preferences (in-app is always on)
    email_notifications = models.BooleanField(
        default=True,
        help_text="Receive email summaries and alerts.",
    )

    # Garage-specific: minimum requirements
    service_bay_count = models.PositiveIntegerField(
        default=0, help_text="Number of service bays (if applicable)."
    )
    staff_count = models.PositiveIntegerField(
        default=0, help_text="Number of staff members."
    )

    class Meta:
        verbose_name = "Provider Profile"
        verbose_name_plural = "Provider Profiles"
        indexes = [
            models.Index(fields=["is_online", "verification_status"]),
        ]

    def __str__(self):
        return f"{self.business_name or self.user.full_name} (Service Provider)"

    @property
    def is_verified(self):
        return self.verification_status == self.VerificationStatus.APPROVED

    @property
    def is_subscription_active(self):
        if self.subscription_status != self.SubscriptionStatus.ACTIVE:
            return False
        if self.subscription_end_date:
            from django.utils import timezone
            return self.subscription_end_date > timezone.now()
        return False


class OTPCode(TimeStampedModel):
    """Stores OTP codes for phone verification and password reset."""

    class Purpose(models.TextChoices):
        REGISTRATION = "REGISTRATION", "Registration"
        PASSWORD_RESET = "PASSWORD_RESET", "Password Reset"
        LOGIN = "LOGIN", "Login"

    phone_number = models.CharField(max_length=15, db_index=True)
    code = models.CharField(max_length=6)
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    is_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField()

    # Store pending registration data for 2-step registration flow
    registration_data = models.JSONField(
        null=True, blank=True,
        help_text="Stores pending registration payload until OTP verification.",
    )

    class Meta:
        verbose_name = "OTP Code"
        verbose_name_plural = "OTP Codes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"OTP for {self.phone_number} ({self.purpose})"

    @property
    def is_expired(self):
        from django.utils import timezone
        return timezone.now() > self.expires_at
