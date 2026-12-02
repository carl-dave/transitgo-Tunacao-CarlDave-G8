from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    BusRouteForm,
    NFCValidationForm,
    RouteScheduleForm,
    TransitPassPurchaseForm,
    TransitPassRenewForm,
    TransitPassUpdateForm,
)
from .models import BoardingLog, BusRoute, RouteSchedule, TransitPass


def get_user_role(user):
    """Safely return the user's role ('commuter' or 'operator')."""
    if hasattr(user, 'profile'):
        return user.profile.role
    return 'commuter'


def _require_operator(request):
    """Return None if operator, otherwise a redirect response with an error message."""
    if get_user_role(request.user) != 'operator':
        messages.error(request, 'Only TransitGo operators can access this section.')
        return redirect('dashboard_redirect')
    return None


def _require_commuter(request):
    """Return None if commuter, otherwise a redirect response with an error message."""
    if get_user_role(request.user) != 'commuter':
        messages.error(request, 'Only commuters can purchase and manage personal transit passes.')
        return redirect('dashboard_redirect')
    return None


def _get_owned_pass_or_redirect(request, pk):
    """Fetch a TransitPass and verify the logged-in commuter owns it."""
    transit_pass = get_object_or_404(
        TransitPass.objects.select_related('route', 'commuter'),
        pk=pk,
    )
    if transit_pass.commuter != request.user:
        messages.error(request, 'Access denied. You can only view or modify your own transit passes.')
        return None, redirect('pass_list')
    transit_pass.sync_expiry_status()
    return transit_pass, None


@login_required
def route_list_view(request):
    role = get_user_role(request.user)
    query = request.GET.get('q', '').strip()

    search_filter = Q()
    if query:
        search_filter = (
            Q(route_code__icontains=query)
            | Q(name__icontains=query)
            | Q(origin__icontains=query)
            | Q(destination__icontains=query)
        )

    if role == 'operator':
        routes = BusRoute.objects.filter(operator=request.user).filter(search_filter).prefetch_related('schedules')
        network_routes = (
            BusRoute.objects.filter(is_active=True)
            .exclude(operator=request.user)
            .filter(search_filter)
            .prefetch_related('schedules')
        )
    else:
        routes = BusRoute.objects.filter(is_active=True).filter(search_filter).prefetch_related('schedules')
        network_routes = BusRoute.objects.none()

    return render(
        request,
        'passes/route_list.html',
        {
            'routes': routes,
            'network_routes': network_routes,
            'query': query,
            'role': role,
        },
    )


@login_required
def route_detail_view(request, pk):
    role = get_user_role(request.user)
    route = get_object_or_404(BusRoute.objects.prefetch_related('schedules'), pk=pk)

    if not route.is_active and route.operator != request.user:
        messages.error(request, 'This route is currently inactive or unavailable.')
        return redirect('route_list')

    is_owner = role == 'operator' and route.operator == request.user
    return render(
        request,
        'passes/route_detail.html',
        {
            'route': route,
            'schedules': route.schedules.all(),
            'is_owner': is_owner,
            'role': role,
        },
    )


@login_required
def route_create_view(request):
    denied = _require_operator(request)
    if denied:
        return denied

    if request.method == 'POST':
        form = BusRouteForm(request.POST)
        if form.is_valid():
            route = form.save(commit=False)
            route.operator = request.user
            route.save()
            messages.success(request, f'Bus route "{route.route_code}" created successfully!')
            return redirect('route_detail', pk=route.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BusRouteForm()

    return render(request, 'passes/route_form.html', {'form': form, 'is_edit': False})


@login_required
def route_update_view(request, pk):
    denied = _require_operator(request)
    if denied:
        return denied

    route = get_object_or_404(BusRoute, pk=pk)
    if route.operator != request.user:
        messages.error(request, 'You can only edit bus routes that you created.')
        return redirect('route_list')

    if request.method == 'POST':
        form = BusRouteForm(request.POST, instance=route)
        if form.is_valid():
            form.save()
            messages.success(request, f'Bus route "{route.route_code}" updated successfully!')
            return redirect('route_detail', pk=route.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = BusRouteForm(instance=route)

    return render(
        request,
        'passes/route_form.html',
        {'form': form, 'route': route, 'is_edit': True},
    )


@login_required
def route_delete_view(request, pk):
    denied = _require_operator(request)
    if denied:
        return denied

    route = get_object_or_404(BusRoute, pk=pk)
    if route.operator != request.user:
        messages.error(request, 'You can only delete bus routes that you created.')
        return redirect('route_list')

    if request.method == 'POST':
        code = route.route_code
        try:
            route.delete()
            messages.success(request, f'Bus route "{code}" was deleted.')
            return redirect('route_list')
        except ProtectedError:
            messages.error(
                request,
                f'Cannot delete route "{code}" because commuters have passes linked to it. Mark it inactive instead.',
            )
            return redirect('route_detail', pk=route.pk)

    return render(request, 'passes/route_confirm_delete.html', {'route': route})


@login_required
def schedule_create_view(request, route_pk):
    denied = _require_operator(request)
    if denied:
        return denied

    route = get_object_or_404(BusRoute, pk=route_pk)
    if route.operator != request.user:
        messages.error(request, 'You can only add schedules to routes that you manage.')
        return redirect('route_list')

    if request.method == 'POST':
        form = RouteScheduleForm(request.POST, route=route)
        if form.is_valid():
            schedule = form.save(commit=False)
            schedule.route = route
            schedule.save()
            messages.success(request, 'Departure schedule added successfully!')
            return redirect('route_detail', pk=route.pk)
        messages.error(request, 'Please correct the schedule errors below.')
    else:
        form = RouteScheduleForm(route=route)

    return render(
        request,
        'passes/schedule_form.html',
        {'form': form, 'route': route, 'is_edit': False},
    )


@login_required
def schedule_update_view(request, pk):
    denied = _require_operator(request)
    if denied:
        return denied

    schedule = get_object_or_404(RouteSchedule.objects.select_related('route'), pk=pk)
    if schedule.route.operator != request.user:
        messages.error(request, 'You can only edit schedules for routes that you manage.')
        return redirect('route_list')

    if request.method == 'POST':
        form = RouteScheduleForm(request.POST, instance=schedule, route=schedule.route)
        if form.is_valid():
            form.save()
            messages.success(request, 'Departure schedule updated successfully!')
            return redirect('route_detail', pk=schedule.route.pk)
        messages.error(request, 'Please correct the schedule errors below.')
    else:
        form = RouteScheduleForm(instance=schedule, route=schedule.route)

    return render(
        request,
        'passes/schedule_form.html',
        {'form': form, 'route': schedule.route, 'schedule': schedule, 'is_edit': True},
    )


@login_required
def schedule_delete_view(request, pk):
    denied = _require_operator(request)
    if denied:
        return denied

    schedule = get_object_or_404(RouteSchedule.objects.select_related('route'), pk=pk)
    if schedule.route.operator != request.user:
        messages.error(request, 'You can only delete schedules for routes that you manage.')
        return redirect('route_list')

    if request.method == 'POST':
        route_pk = schedule.route.pk
        schedule.delete()
        messages.success(request, 'Departure schedule deleted.')
        return redirect('route_detail', pk=route_pk)

    return render(
        request,
        'passes/schedule_confirm_delete.html',
        {'schedule': schedule, 'route': schedule.route},
    )


@login_required
def pass_list_view(request):
    denied = _require_commuter(request)
    if denied:
        return denied

    all_passes = TransitPass.objects.filter(commuter=request.user).select_related('route')
    for transit_pass in all_passes:
        transit_pass.sync_expiry_status()

    status_filter = request.GET.get('status', 'all')
    if status_filter in ('active', 'expired', 'cancelled'):
        passes = all_passes.filter(status=status_filter)
    else:
        status_filter = 'all'
        passes = all_passes

    expiring_soon = [p for p in all_passes if p.is_expiring_soon]
    expired_passes = [p for p in all_passes if p.status == 'expired']

    return render(
        request,
        'passes/pass_list.html',
        {
            'passes': passes,
            'status_filter': status_filter,
            'expiring_soon': expiring_soon,
            'expired_passes': expired_passes,
        },
    )


@login_required
def pass_purchase_view(request):
    denied = _require_commuter(request)
    if denied:
        return denied

    active_routes = BusRoute.objects.filter(is_active=True)
    if not active_routes.exists():
        messages.warning(request, 'No active bus routes are available for pass purchase yet.')
        return redirect('route_list')

    initial = {}
    preselected_route_id = request.GET.get('route')
    if preselected_route_id and active_routes.filter(pk=preselected_route_id).exists():
        initial['route'] = preselected_route_id

    if request.method == 'POST':
        form = TransitPassPurchaseForm(request.POST, commuter=request.user)
        if form.is_valid():
            with transaction.atomic():
                transit_pass = form.save(commit=False)
                transit_pass.commuter = request.user
                transit_pass.amount_paid = transit_pass.route.get_price_for_type(transit_pass.pass_type)
                transit_pass.expiry_date = TransitPass.compute_expiry_date(
                    transit_pass.start_date,
                    transit_pass.pass_type,
                )
                transit_pass.status = 'active'
                transit_pass.save()
            messages.success(
                request,
                f'Pass {transit_pass.pass_id} purchased and linked to NFC card {transit_pass.nfc_card_uid}!',
            )
            return redirect('pass_detail', pk=transit_pass.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = TransitPassPurchaseForm(commuter=request.user, initial=initial)

    return render(
        request,
        'passes/pass_form.html',
        {
            'form': form,
            'active_routes': active_routes,
            'is_edit': False,
        },
    )


@login_required
def pass_detail_view(request, pk):
    denied = _require_commuter(request)
    if denied:
        return denied

    transit_pass, error_redirect = _get_owned_pass_or_redirect(request, pk)
    if error_redirect:
        return error_redirect

    schedules = transit_pass.route.schedules.all()
    boarding_logs = transit_pass.boarding_logs.select_related('route')[:10]

    return render(
        request,
        'passes/pass_detail.html',
        {
            'transit_pass': transit_pass,
            'schedules': schedules,
            'boarding_logs': boarding_logs,
        },
    )


@login_required
def pass_update_view(request, pk):
    denied = _require_commuter(request)
    if denied:
        return denied

    transit_pass, error_redirect = _get_owned_pass_or_redirect(request, pk)
    if error_redirect:
        return error_redirect

    if transit_pass.status != 'active':
        messages.error(request, 'Only active passes can update their NFC card or auto-renew settings.')
        return redirect('pass_detail', pk=transit_pass.pk)

    if request.method == 'POST':
        form = TransitPassUpdateForm(request.POST, instance=transit_pass, commuter=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, f'Pass {transit_pass.pass_id} updated successfully!')
            return redirect('pass_detail', pk=transit_pass.pk)
        messages.error(request, 'Please correct the errors below.')
    else:
        form = TransitPassUpdateForm(instance=transit_pass, commuter=request.user)

    return render(
        request,
        'passes/pass_form.html',
        {
            'form': form,
            'transit_pass': transit_pass,
            'is_edit': True,
        },
    )


@login_required
def pass_renew_view(request, pk):
    denied = _require_commuter(request)
    if denied:
        return denied

    transit_pass, error_redirect = _get_owned_pass_or_redirect(request, pk)
    if error_redirect:
        return error_redirect

    if transit_pass.status == 'cancelled':
        messages.error(request, 'Cancelled passes cannot be renewed. Please purchase a new pass.')
        return redirect('pass_detail', pk=transit_pass.pk)

    if not transit_pass.route.is_active:
        messages.error(request, 'This route is currently inactive and cannot be renewed.')
        return redirect('pass_detail', pk=transit_pass.pk)

    if request.method == 'POST':
        form = TransitPassRenewForm(request.POST, transit_pass=transit_pass)
        if form.is_valid():
            pass_type = form.cleaned_data['pass_type']
            nfc_uid = form.cleaned_data['nfc_card_uid']
            today = timezone.localdate()
            extension_base = transit_pass.expiry_date if transit_pass.expiry_date >= today else today
            renewal_price = transit_pass.route.get_price_for_type(pass_type)

            with transaction.atomic():
                transit_pass.pass_type = pass_type
                transit_pass.nfc_card_uid = nfc_uid
                transit_pass.expiry_date = TransitPass.compute_expiry_date(extension_base, pass_type)
                transit_pass.amount_paid = transit_pass.amount_paid + renewal_price
                transit_pass.status = 'active'
                transit_pass.save()

            messages.success(
                request,
                f'Pass {transit_pass.pass_id} renewed! Valid until {transit_pass.expiry_date.strftime("%b %d, %Y")}.',
            )
            return redirect('pass_detail', pk=transit_pass.pk)
        messages.error(request, 'Please correct the renewal details below.')
    else:
        form = TransitPassRenewForm(transit_pass=transit_pass)

    return render(
        request,
        'passes/pass_renew.html',
        {
            'form': form,
            'transit_pass': transit_pass,
        },
    )


@login_required
def pass_cancel_view(request, pk):
    denied = _require_commuter(request)
    if denied:
        return denied

    transit_pass, error_redirect = _get_owned_pass_or_redirect(request, pk)
    if error_redirect:
        return error_redirect

    if request.method == 'POST':
        if transit_pass.status == 'active':
            with transaction.atomic():
                transit_pass.status = 'cancelled'
                transit_pass.auto_renew = False
                transit_pass.save(update_fields=['status', 'auto_renew', 'updated_at'])
            messages.success(request, f'Pass {transit_pass.pass_id} has been cancelled.')
        else:
            messages.info(request, f'Pass {transit_pass.pass_id} is already {transit_pass.get_status_display().lower()}.')
    return redirect('pass_detail', pk=transit_pass.pk)


@login_required
def pass_delete_view(request, pk):
    denied = _require_commuter(request)
    if denied:
        return denied

    transit_pass, error_redirect = _get_owned_pass_or_redirect(request, pk)
    if error_redirect:
        return error_redirect

    if request.method == 'POST':
        pass_code = transit_pass.pass_id
        transit_pass.delete()
        messages.success(request, f'Pass {pass_code} was deleted from your records.')
        return redirect('pass_list')

    return render(
        request,
        'passes/pass_confirm_delete.html',
        {'transit_pass': transit_pass},
    )


def _evaluate_nfc_boarding(selected_route, nfc_uid):
    """Evaluate whether an NFC Card UID holds a valid pass for the selected route."""
    today = timezone.localdate()
    matching_passes = list(
        TransitPass.objects.filter(nfc_card_uid__iexact=nfc_uid)
        .select_related('route', 'commuter')
        .order_by('-created_at')
    )
    for item in matching_passes:
        item.sync_expiry_status()

    if not matching_passes:
        return None, False, 'Unregistered NFC card — no TransitGo pass found for this card.'

    route_passes = [p for p in matching_passes if p.route_id == selected_route.id]
    if not route_passes:
        active_other = next((p for p in matching_passes if p.is_currently_valid), matching_passes[0])
        return (
            active_other,
            False,
            f'Invalid route — this card is assigned to {active_other.route.route_code}, not {selected_route.route_code}.',
        )

    active_match = next((p for p in route_passes if p.status == 'active'), route_passes[0])
    if active_match.status == 'cancelled':
        return active_match, False, f'Pass {active_match.pass_id} has been cancelled.'
    if active_match.status == 'expired' or active_match.expiry_date < today:
        return (
            active_match,
            False,
            f'Pass {active_match.pass_id} expired on {active_match.expiry_date.strftime("%b %d, %Y")}.',
        )
    if active_match.start_date > today:
        return (
            active_match,
            False,
            f'Pass {active_match.pass_id} is not valid until {active_match.start_date.strftime("%b %d, %Y")}.',
        )

    return (
        active_match,
        True,
        f'Boarding approved for {active_match.commuter.get_full_name() or active_match.commuter.username} ({active_match.pass_id}).',
    )


@login_required
def nfc_validate_view(request):
    denied = _require_operator(request)
    if denied:
        return denied

    validation_result = None
    if request.method == 'POST':
        form = NFCValidationForm(request.POST)
        if form.is_valid():
            selected_route = form.cleaned_data['route']
            nfc_uid = form.cleaned_data['nfc_card_uid']
            with transaction.atomic():
                matched_pass, is_valid, remarks = _evaluate_nfc_boarding(selected_route, nfc_uid)
                validation_result = BoardingLog.objects.create(
                    transit_pass=matched_pass,
                    route=selected_route,
                    operator=request.user,
                    nfc_card_uid=nfc_uid,
                    is_valid=is_valid,
                    remarks=remarks,
                )
            if is_valid:
                messages.success(request, remarks)
            else:
                messages.error(request, remarks)
            return redirect(f"{request.path}?log={validation_result.pk}")
        messages.error(request, 'Please select a route and enter a valid NFC Card UID.')
    else:
        form = NFCValidationForm()
        log_id = request.GET.get('log')
        if log_id and log_id.isdigit():
            validation_result = BoardingLog.objects.select_related(
                'route', 'transit_pass', 'transit_pass__commuter', 'operator'
            ).filter(pk=int(log_id)).first()

    recent_logs = BoardingLog.objects.select_related(
        'route', 'transit_pass', 'transit_pass__commuter', 'operator'
    )[:15]

    return render(
        request,
        'passes/nfc_validate.html',
        {
            'form': form,
            'validation_result': validation_result,
            'recent_logs': recent_logs,
        },
    )