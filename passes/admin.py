from django.contrib import admin
from .models import BoardingLog, BusRoute, RouteSchedule, TransitPass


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


@admin.register(TransitPass)
class TransitPassAdmin(admin.ModelAdmin):
    list_display = ('pass_id', 'commuter', 'route', 'pass_type', 'nfc_card_uid', 'status', 'start_date', 'expiry_date')
    list_filter = ('status', 'pass_type', 'route')
    search_fields = ('pass_id', 'nfc_card_uid', 'commuter__username', 'route__route_code')


@admin.register(BoardingLog)
class BoardingLogAdmin(admin.ModelAdmin):
    list_display = ('tapped_at', 'nfc_card_uid', 'route', 'is_valid', 'remarks', 'operator')
    list_filter = ('is_valid', 'route')
    search_fields = ('nfc_card_uid', 'remarks', 'transit_pass__pass_id')
