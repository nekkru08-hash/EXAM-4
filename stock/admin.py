from django.contrib import admin

from .models import Category, Supplier, Product, StockMovement, PurchaseOrder


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'is_deleted']
    list_filter = ['is_deleted']
    search_fields = ['name']
    readonly_fields = ['slug']

    def get_queryset(self, request):
        return Category.all_objects.all()


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'slug', 'is_deleted']
    list_filter = ['is_deleted']
    search_fields = ['name', 'phone']
    readonly_fields = ['slug']

    def get_queryset(self, request):
        return Supplier.all_objects.all()


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'sku', 'category', 'supplier', 'quantity', 'margin', 'is_deleted']
    list_filter = ['category', 'supplier', 'is_deleted']
    search_fields = ['name', 'sku']
    readonly_fields = ['sku', 'slug', 'margin', 'quantity']

    def get_queryset(self, request):
        return Product.all_objects.all()


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ['product', 'kind', 'quantity', 'price', 'total', 'created_by', 'created_at']
    list_filter = ['kind']
    search_fields = ['product__name', 'product__sku']
    readonly_fields = ['price', 'total']

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = ['number', 'supplier', 'product', 'quantity', 'total', 'status', 'expected_date']
    list_filter = ['status', 'supplier']
    search_fields = ['number']
    readonly_fields = ['number', 'price', 'total', 'received_at']
