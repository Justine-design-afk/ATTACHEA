from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('organisations/', views.organisations, name='organisations'),
    path('staff/overview/', views.staff_overview, name='staff_overview'),
]
