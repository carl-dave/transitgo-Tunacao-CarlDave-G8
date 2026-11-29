from django.urls import path
from . import views

urlpatterns = [
    path('routes/', views.route_list_view, name='route_list'),
    path('routes/new/', views.route_create_view, name='route_create'),
    path('routes/<int:pk>/', views.route_detail_view, name='route_detail'),
    path('routes/<int:pk>/edit/', views.route_update_view, name='route_update'),
    path('routes/<int:pk>/delete/', views.route_delete_view, name='route_delete'),
    path('routes/<int:route_pk>/schedules/new/', views.schedule_create_view, name='schedule_create'),
    path('schedules/<int:pk>/edit/', views.schedule_update_view, name='schedule_update'),
    path('schedules/<int:pk>/delete/', views.schedule_delete_view, name='schedule_delete'),
    path('my-passes/', views.pass_list_view, name='pass_list'),
    path('my-passes/buy/', views.pass_purchase_view, name='pass_purchase'),
    path('my-passes/<int:pk>/', views.pass_detail_view, name='pass_detail'),
    path('my-passes/<int:pk>/edit/', views.pass_update_view, name='pass_update'),
    path('my-passes/<int:pk>/renew/', views.pass_renew_view, name='pass_renew'),
    path('my-passes/<int:pk>/cancel/', views.pass_cancel_view, name='pass_cancel'),
    path('my-passes/<int:pk>/delete/', views.pass_delete_view, name='pass_delete'),
    path('nfc-validate/', views.nfc_validate_view, name='nfc_validate'),
]
