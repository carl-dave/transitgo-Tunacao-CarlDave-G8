from django.db import models
from django.contrib.auth.models import User


class BusRoute(models.Model):
    """Represents a bus route managed by a TransitGo operator."""

    route_code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=120)
    origin = models.CharField(max_length=120)
    destination = models.CharField(max_length=120)
    weekly_price = models.DecimalField(max_digits=8, decimal_places=2)
    monthly_price = models.DecimalField(max_digits=8, decimal_places=2)
    yearly_price = models.DecimalField(max_digits=8, decimal_places=2)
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
