from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from .forms import BusRouteForm, RouteScheduleForm
from .models import BusRoute, RouteSchedule


def get_user_role(user):
    """Safely return the user's role ('commuter' or 'operator')."""
    if hasattr(user, 'profile'):
        return user.profile.role
    return 'commuter'


def _require_operator(request):
    """Return None if operator, otherwise a redirect response with an error message."""
    if get_user_role(request.user) != 'operator':
        messages.error(request, 'Only TransitGo operators can manage bus routes and schedules.')
        return redirect('route_list')
    return None


@login_required
def route_list_view(request):
    role = get_user_role(request.user)
    query = request.GET.get('q', '').strip()

    if role == 'operator':
        routes = BusRoute.objects.filter(operator=request.user).prefetch_related('schedules')
    else:
        routes = BusRoute.objects.filter(is_active=True).prefetch_related('schedules')

    if query:
        routes = routes.filter(
            Q(route_code__icontains=query)
            | Q(name__icontains=query)
            | Q(origin__icontains=query)
            | Q(destination__icontains=query)
        )

    return render(
        request,
        'passes/route_list.html',
        {
            'routes': routes,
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
        route.delete()
        messages.success(request, f'Bus route "{code}" was deleted.')
        return redirect('route_list')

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
