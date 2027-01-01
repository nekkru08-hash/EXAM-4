from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand


STOREKEEPER = [
    'view_product', 'view_supplier', 'view_stockmovement', 'add_stockmovement',
    'view_purchaseorder', 'receive_order',
]

MANAGER = STOREKEEPER + [
    'add_product', 'change_product', 'delete_product',
    'add_supplier', 'change_supplier', 'delete_supplier',
    'add_category', 'change_category', 'delete_category',
    'add_purchaseorder', 'change_purchaseorder',
    'make_writeoff', 'view_reports', 'manage_team',
]

AUDITOR = [
    'view_product', 'view_supplier', 'view_stockmovement', 'view_purchaseorder', 'view_reports',
]

ROLES = {'Storekeepers': STOREKEEPER, 'Managers': MANAGER, 'Auditors': AUDITOR}


class Command(BaseCommand):
    help = 'Создать группы Storekeepers, Managers, Auditors с правами'

    def handle(self, *args, **options):
        for name, codenames in ROLES.items():
            group, created = Group.objects.get_or_create(name=name)
            perms = Permission.objects.filter(content_type__app_label='stock', codename__in=codenames)
            group.permissions.set(perms)
            self.stdout.write(f'{name}: {perms.count()} прав')
