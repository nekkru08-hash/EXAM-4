from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, EmailCode


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'position', 'is_active']
    fieldsets = UserAdmin.fieldsets + (('Профиль', {'fields': ('phone', 'avatar', 'position')}),)


@admin.register(EmailCode)
class EmailCodeAdmin(admin.ModelAdmin):
    list_display = ['user', 'code', 'created_at']
    readonly_fields = ['created_at']
