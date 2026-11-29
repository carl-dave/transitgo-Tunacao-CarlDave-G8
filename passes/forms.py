import re
from django import forms
from django.utils import timezone
from .models import BusRoute, RouteSchedule, TransitPass


INPUT_CLASS = (
    'w-full px-4 py-3 bg-white border border-slate-200 rounded-2xl text-sm '
    'text-slate-900 focus:outline-none focus:border-[#102a43] shadow-sm'
)


def normalize_and_validate_nfc_uid(raw_uid, commuter=None, exclude_pass_pk=None):
    """Normalize an NFC Card UID and enforce format & cross-user active exclusivity."""
    uid = (raw_uid or '').strip().upper()
    if not re.match(r'^[A-Z0-9:-]{4,32}$', uid):
        raise forms.ValidationError(
            'NFC Card UID must be 4–32 characters using letters, numbers, colons, or hyphens (e.g., 04:A3:9B:12).'
        )

    conflict_qs = TransitPass.objects.filter(nfc_card_uid__iexact=uid, status='active')
    if exclude_pass_pk:
        conflict_qs = conflict_qs.exclude(pk=exclude_pass_pk)
    if commuter is not None:
        conflict_qs = conflict_qs.exclude(commuter=commuter)

    if conflict_qs.exists():
        raise forms.ValidationError(
            'This NFC Card UID is currently linked to another commuter\'s active pass.'
        )
    return uid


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


class TransitPassPurchaseForm(forms.ModelForm):
    """Validates advance transit pass purchase and NFC card binding."""

    class Meta:
        model = TransitPass
        fields = ['route', 'pass_type', 'nfc_card_uid', 'start_date', 'auto_renew']
        widgets = {
            'route': forms.Select(attrs={'class': INPUT_CLASS}),
            'pass_type': forms.Select(attrs={'class': INPUT_CLASS}),
            'nfc_card_uid': forms.TextInput(
                attrs={'class': INPUT_CLASS, 'placeholder': '04:A3:9B:12 or NFC-100234'}
            ),
            'start_date': forms.DateInput(attrs={'class': INPUT_CLASS, 'type': 'date'}),
            'auto_renew': forms.CheckboxInput(
                attrs={'class': 'w-4 h-4 text-[#102a43] rounded border-slate-300'}
            ),
        }

    def __init__(self, *args, commuter=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.commuter = commuter
        self.fields['route'].queryset = BusRoute.objects.filter(is_active=True)
        if not self.initial.get('start_date'):
            self.initial['start_date'] = timezone.localdate()

    def clean_nfc_card_uid(self):
        return normalize_and_validate_nfc_uid(
            self.cleaned_data.get('nfc_card_uid'),
            commuter=self.commuter,
        )

    def clean_start_date(self):
        start_date = self.cleaned_data['start_date']
        if start_date < timezone.localdate():
            raise forms.ValidationError('Start date cannot be in the past.')
        return start_date

    def clean(self):
        cleaned = super().clean()
        route = cleaned.get('route')
        if self.commuter and route:
            today = timezone.localdate()
            existing = TransitPass.objects.filter(
                commuter=self.commuter,
                route=route,
                status='active',
                expiry_date__gte=today,
            )
            if existing.exists():
                raise forms.ValidationError(
                    f'You already have an active pass for {route.route_code}. Use Renew on your existing pass instead.'
                )
        return cleaned


class TransitPassUpdateForm(forms.ModelForm):
    """Allows a commuter to update their linked NFC Card UID and auto-renew setting."""

    class Meta:
        model = TransitPass
        fields = ['nfc_card_uid', 'auto_renew']
        widgets = {
            'nfc_card_uid': forms.TextInput(
                attrs={'class': INPUT_CLASS, 'placeholder': '04:A3:9B:12 or NFC-100234'}
            ),
            'auto_renew': forms.CheckboxInput(
                attrs={'class': 'w-4 h-4 text-[#102a43] rounded border-slate-300'}
            ),
        }

    def __init__(self, *args, commuter=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.commuter = commuter

    def clean_nfc_card_uid(self):
        return normalize_and_validate_nfc_uid(
            self.cleaned_data.get('nfc_card_uid'),
            commuter=self.commuter,
            exclude_pass_pk=self.instance.pk,
        )


class TransitPassRenewForm(forms.Form):
    """Validates pass renewal plan selection and optional NFC UID confirmation."""

    pass_type = forms.ChoiceField(
        choices=TransitPass.PASS_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': INPUT_CLASS}),
    )
    nfc_card_uid = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={'class': INPUT_CLASS, 'placeholder': '04:A3:9B:12'}),
    )

    def __init__(self, *args, transit_pass=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.transit_pass = transit_pass
        if transit_pass and not self.is_bound:
            self.initial['pass_type'] = transit_pass.pass_type
            self.initial['nfc_card_uid'] = transit_pass.nfc_card_uid

    def clean_nfc_card_uid(self):
        commuter = self.transit_pass.commuter if self.transit_pass else None
        exclude_pk = self.transit_pass.pk if self.transit_pass else None
        return normalize_and_validate_nfc_uid(
            self.cleaned_data.get('nfc_card_uid'),
            commuter=commuter,
            exclude_pass_pk=exclude_pk,
        )


class NFCValidationForm(forms.Form):
    """Operator boarding validator form for checking NFC card taps against a route."""

    route = forms.ModelChoiceField(
        queryset=BusRoute.objects.filter(is_active=True),
        widget=forms.Select(attrs={'class': INPUT_CLASS}),
    )
    nfc_card_uid = forms.CharField(
        max_length=50,
        widget=forms.TextInput(
            attrs={'class': INPUT_CLASS, 'placeholder': 'Tap or enter NFC Card UID (e.g., 04:A3:9B:12)'}
        ),
    )

    def clean_nfc_card_uid(self):
        uid = (self.cleaned_data.get('nfc_card_uid') or '').strip().upper()
        if not re.match(r'^[A-Z0-9:-]{4,32}$', uid):
            raise forms.ValidationError(
                'Enter a valid NFC Card UID (4–32 characters: letters, numbers, colons, or hyphens).'
            )
        return uid
