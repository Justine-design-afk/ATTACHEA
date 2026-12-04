from django.urls import path

from . import views

urlpatterns = [
    # public and student
    path('', views.opportunity_list, name='opportunity_list'),
    path('<int:pk>/', views.opportunity_detail, name='opportunity_detail'),
    path('<int:pk>/apply/', views.apply, name='apply'),
    path('mine/', views.my_applications, name='my_applications'),
    path('applications/<int:pk>/withdraw/', views.withdraw_application, name='withdraw_application'),

    # organisation dashboard
    path('dashboard/', views.org_dashboard, name='org_dashboard'),
    path('dashboard/new/', views.opportunity_create, name='opportunity_create'),
    path('dashboard/<int:pk>/edit/', views.opportunity_edit, name='opportunity_edit'),
    path('dashboard/<int:pk>/toggle/', views.opportunity_toggle, name='opportunity_toggle'),
    path('dashboard/<int:pk>/applicants/', views.opportunity_applicants, name='opportunity_applicants'),
    path('dashboard/<int:pk>/applicants/export/', views.applicants_export, name='applicants_export'),
    path('applications/<int:pk>/status/', views.update_application_status,
         name='update_application_status'),
]
