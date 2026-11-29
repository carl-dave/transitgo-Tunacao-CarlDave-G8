from django.contrib import admin
from .models import BusRoute, RouteSchedule


class RouteScheduleInline(admin.TabularInline):
    model = RouteSchedule
    extra = 1


@admin.register(BusRoute)
class BusRouteAdmin(admin.ModelAdmin):
    list_display = ('route_code', 'name', 'origin', 'destination', 'weekly_price', 'monthly_price', 'yearly_price', 'is_active', 'operator')
    list_filter = ('is_active', 'operator')
    search_fields = ('route_code', 'name', 'origin', 'destination')
    inlines = [RouteScheduleInline]


@admin.register(RouteSchedule)
class RouteScheduleAdmin(admin.ModelAdmin):
    list_display = ('route', 'departure_time', 'days_of_week', 'bus_label')
    list_filter = ('days_of_week', 'route')
