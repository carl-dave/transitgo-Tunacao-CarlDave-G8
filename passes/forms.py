import re
from django import forms
from .models import BusRoute, RouteSchedule


INPUT_CLASS = (
    'w-full px-4 py-3 bg-white border border-slate-200 rounded-2xl text-sm '
    'text-slate-900 focus:outline-none focus:border-[#102a43] shadow-sm'
)


class BusRouteForm(forms.ModelForm):
    """Validates route metadata and tiered pass pricing."""

    class Meta:
        model = BusRoute
        fields = [
            'route_code',
            'name',
            'origin',
            'destination',
            'weekly_price',
            'monthly_price',
            'yearly_price',
            'is_active',
        ]
        widgets = {
            'route_code': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'RT-101'}),
            'name': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Downtown Campus Express'}),
            'origin': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Central Terminal'}),
            'destination': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'University Gate'}),
            'weekly_price': forms.NumberInput(attrs={'class': INPUT_CLASS, 'step': '0.01', 'min': '1'}),
            'monthly_price': forms.NumberInput(attrs={'class': INPUT_CLASS, 'step': '0.01', 'min': '1'}),
            'yearly_price': forms.NumberInput(attrs={'class': INPUT_CLASS, 'step': '0.01', 'min': '1'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'w-4 h-4 text-[#102a43] rounded border-slate-300'}),
        }

    def clean_route_code(self):
        code = self.cleaned_data['route_code'].strip().upper()
        if not re.match(r'^[A-Z0-9-]{2,20}$', code):
            raise forms.ValidationError(
                'Route code must be 2–20 characters using only letters, numbers, and hyphens (e.g., RT-101).'
            )
        qs = BusRoute.objects.filter(route_code__iexact=code)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('A route with this route code already exists.')
        return code

    def clean(self):
        cleaned = super().clean()
        origin = (cleaned.get('origin') or '').strip()
        destination = (cleaned.get('destination') or '').strip()
        if origin and destination and origin.lower() == destination.lower():
            self.add_error('destination', 'Destination must be different from origin.')

        weekly = cleaned.get('weekly_price')
        monthly = cleaned.get('monthly_price')
        yearly = cleaned.get('yearly_price')

        for field_name, value in (
            ('weekly_price', weekly),
            ('monthly_price', monthly),
            ('yearly_price', yearly),
        ):
            if value is not None and value <= 0:
                self.add_error(field_name, 'Price must be greater than zero.')

        if weekly and monthly and monthly < weekly:
            self.add_error('monthly_price', 'Monthly price should be at least equal to weekly price.')
        if monthly and yearly and yearly < monthly:
            self.add_error('yearly_price', 'Yearly price should be at least equal to monthly price.')

        return cleaned


class RouteScheduleForm(forms.ModelForm):
    """Validates departure schedules belonging to a bus route."""

    class Meta:
        model = RouteSchedule
        fields = ['departure_time', 'days_of_week', 'bus_label']
        widgets = {
            'departure_time': forms.TimeInput(attrs={'class': INPUT_CLASS, 'type': 'time'}),
            'days_of_week': forms.Select(attrs={'class': INPUT_CLASS}),
            'bus_label': forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': 'Bus 101 - Aircon'}),
        }

    def __init__(self, *args, route=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.route = route

    def clean_bus_label(self):
        label = self.cleaned_data['bus_label'].strip()
        if len(label) < 2:
            raise forms.ValidationError('Please enter a descriptive bus label.')
        return label

    def clean(self):
        cleaned = super().clean()
        departure_time = cleaned.get('departure_time')
        days_of_week = cleaned.get('days_of_week')
        if self.route and departure_time and days_of_week:
            qs = RouteSchedule.objects.filter(
                route=self.route,
                departure_time=departure_time,
                days_of_week=days_of_week,
            )
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    'This route already has a departure schedule for the selected time and days.'
                )
        return cleaned
