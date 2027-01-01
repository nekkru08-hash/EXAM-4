from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.register, name='register'),
    path('verify-code/<int:pk>/', views.verify_code, name='verify-code'),
    path('resend-code/<int:pk>/', views.resend_code, name='resend-code'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('forgot-password/', views.forgot_password, name='forgot-password'),
    path('reset-password/<int:pk>/', views.reset_password, name='reset-password'),
    path('profile/', views.ProfileView.as_view(), name='profile'),
    path('profile-edit/', views.ProfileEditView.as_view(), name='profile-edit'),
    path('my-permissions/', views.MyPermissionsView.as_view(), name='my-permissions'),
    path('team/', views.TeamView.as_view(), name='team'),
    path('team-role/<int:pk>/', views.team_role, name='team-role'),
]
