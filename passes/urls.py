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
]
