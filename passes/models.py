import secrets
from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class BusRoute(models.Model):
    """Represents a bus route managed by a TransitGo operator."""

    route_code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    origin = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    weekly_price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    monthly_price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    yearly_price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    is_active = models.BooleanField(default=True)
    operator = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='managed_routes',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['route_code']

    def get_price_for_type(self, pass_type):
        price_map = {
            'weekly': self.weekly_price,
            'monthly': self.monthly_price,
            'yearly': self.yearly_price,
        }
        return price_map[pass_type]

    def __str__(self):
        return f"{self.route_code} — {self.origin} to {self.destination}"


class RouteSchedule(models.Model):
    """Scheduled departure time for a bus route."""

    DAYS_CHOICES = (
        ('Daily', 'Daily'),
        ('Mon - Fri', 'Mon - Fri (Weekdays)'),
        ('Mon - Sat', 'Mon - Sat'),
        ('Sat - Sun', 'Sat - Sun (Weekends)'),
    )

    route = models.ForeignKey(
        BusRoute,
        on_delete=models.CASCADE,
        related_name='schedules',
    )
    departure_time = models.TimeField()
    days_of_week = models.CharField(
        max_length=30,
        choices=DAYS_CHOICES,
        default='Mon - Fri',
    )
    bus_label = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['departure_time']
        unique_together = ('route', 'departure_time', 'days_of_week')

    def __str__(self):
        return f"{self.route.route_code} @ {self.departure_time.strftime('%I:%M %p')} ({self.days_of_week})"


def generate_unique_pass_id():
    """Generate a collision-free TransitGo Pass ID such as TG-2026-A8F3C1."""
    year = timezone.localdate().year
    while True:
        code = f"TG-{year}-{secrets.token_hex(3).upper()}"
        if not TransitPass.objects.filter(pass_id=code).exists():
            return code


class TransitPass(models.Model):
    """Digital bus pass bound to a commuter, route, and physical NFC card UID."""

    PASS_TYPE_CHOICES = (
        ('weekly', 'Weekly (7 Days)'),
        ('monthly', 'Monthly (30 Days)'),
        ('yearly', 'Yearly (365 Days)'),
    )
    PASS_DURATION_DAYS = {
        'weekly': 7,
        'monthly': 30,
        'yearly': 365,
    }
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('expired', 'Expired'),
        ('cancelled', 'Cancelled'),
    )

    pass_id = models.CharField(max_length=24, unique=True, editable=False)
    commuter = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='transit_passes',
    )
    route = models.ForeignKey(
        BusRoute,
        on_delete=models.PROTECT,
        related_name='transit_passes',
    )
    pass_type = models.CharField(max_length=15, choices=PASS_TYPE_CHOICES)
    nfc_card_uid = models.CharField(max_length=50)
    amount_paid = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    start_date = models.DateField()
    expiry_date = models.DateField()
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='active')
    auto_renew = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.pass_id:
            self.pass_id = generate_unique_pass_id()
        super().save(*args, **kwargs)

    @classmethod
    def compute_expiry_date(cls, start_date, pass_type):
        days = cls.PASS_DURATION_DAYS[pass_type]
        return start_date + timedelta(days=days)

    def sync_expiry_status(self):
        today = timezone.localdate()
        if self.status == 'active' and self.expiry_date < today:
            self.status = 'expired'
            self.save(update_fields=['status', 'updated_at'])

    @property
    def days_remaining(self):
        return (self.expiry_date - timezone.localdate()).days

    @property
    def is_currently_valid(self):
        today = timezone.localdate()
        return self.status == 'active' and self.start_date <= today <= self.expiry_date

    @property
    def is_expiring_soon(self):
        return self.status == 'active' and 0 <= self.days_remaining <= 3

    def __str__(self):
        return f"{self.pass_id} ({self.commuter.username} - {self.route.route_code})"


class BoardingLog(models.Model):
    """Audit log of every NFC card tap verification performed by an operator."""

    transit_pass = models.ForeignKey(
        TransitPass,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='boarding_logs',
    )
    route = models.ForeignKey(
        BusRoute,
        on_delete=models.CASCADE,
        related_name='boarding_logs',
    )
    operator = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='verified_boardings',
    )
    nfc_card_uid = models.CharField(max_length=50)
    is_valid = models.BooleanField(default=False)
    remarks = models.CharField(max_length=255)
    tapped_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-tapped_at']

    def __str__(self):
        state = 'VALID' if self.is_valid else 'DENIED'
        return f"[{state}] {self.nfc_card_uid} on {self.route.route_code}"