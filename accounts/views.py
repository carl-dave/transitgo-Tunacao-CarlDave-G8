from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from .forms import RegistrationForm
from .models import UserProfile
from passes.models import BoardingLog, BusRoute, RouteSchedule, TransitPass


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Account created successfully! You can now log in.")
            return redirect('login')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = RegistrationForm()

    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')

    if request.method == 'POST':
        identifier = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        matched_user = User.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier)
        ).first()
        auth_username = matched_user.username if matched_user else identifier
        user = authenticate(request, username=auth_username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            return redirect('dashboard_redirect')
        messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()

    return render(request, 'accounts/login.html', {'form': AuthenticationForm()})


def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect('login')


@login_required
def dashboard_redirect(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role == 'operator':
        return redirect('operator_dashboard')
    return redirect('commuter_dashboard')


@login_required
def commuter_dashboard(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role != 'commuter':
        messages.error(request, "Access denied. You cannot view another role's dashboard.")
        return redirect('dashboard_redirect')

    my_passes = list(
        TransitPass.objects.filter(commuter=request.user).select_related('route')
    )
    for transit_pass in my_passes:
        transit_pass.sync_expiry_status()

    active_passes = [p for p in my_passes if p.status == 'active']
    expiring_soon = [p for p in active_passes if p.is_expiring_soon]
    expired_passes = [p for p in my_passes if p.status == 'expired']

    active_routes = BusRoute.objects.filter(is_active=True).prefetch_related('schedules')[:4]
    active_routes_count = BusRoute.objects.filter(is_active=True).count()
    return render(
        request,
        'accounts/commuter_dashboard.html',
        {
            'active_passes': active_passes,
            'total_passes_count': len(my_passes),
            'expiring_soon': expiring_soon,
            'expired_passes': expired_passes,
            'active_routes': active_routes,
            'active_routes_count': active_routes_count,
        },
    )


@login_required
def operator_dashboard(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if profile.role != 'operator':
        messages.error(request, "Access denied. You cannot view another role's dashboard.")
        return redirect('dashboard_redirect')

    today = timezone.localdate()
    active_routes_count = BusRoute.objects.filter(operator=request.user, is_active=True).count()
    schedules_count = RouteSchedule.objects.filter(route__operator=request.user).count()
    active_passes_count = TransitPass.objects.filter(
        route__operator=request.user,
        status='active',
        expiry_date__gte=today,
    ).count()
    recent_boardings = BoardingLog.objects.filter(operator=request.user).select_related(
        'route', 'transit_pass'
    )[:5]

    return render(
        request,
        'accounts/operator_dashboard.html',
        {
            'active_routes_count': active_routes_count,
            'schedules_count': schedules_count,
            'active_passes_count': active_passes_count,
            'recent_boardings': recent_boardings,
        },
    )


@login_required
def profile_view(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        contact_number = request.POST.get('contact_number', '').strip()

        if not first_name or not last_name or not email:
            messages.error(request, "First name, last name, and email address are required.")
            return render(request, 'accounts/profile.html', {'profile': profile})

        if User.objects.filter(email__iexact=email).exclude(pk=request.user.pk).exists():
            messages.error(request, "That email address is already registered to another account.")
            return render(request, 'accounts/profile.html', {'profile': profile})

        with transaction.atomic():
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = email
            request.user.save()

            profile.contact_number = contact_number
            if 'profile_photo' in request.FILES:
                profile.profile_photo = request.FILES['profile_photo']
            profile.save()

        messages.success(request, "Profile updated successfully!")
        return redirect('profile')

    return render(request, 'accounts/profile.html', {'profile': profile})