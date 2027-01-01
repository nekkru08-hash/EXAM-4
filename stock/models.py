import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class ActiveManager(models.Manager):

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save()

    def restore(self):
        self.is_deleted = False
        self.deleted_at = None
        self.save()

    def hard_delete(self):
        super().delete()


class Category(SoftDeleteModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True, editable=False)

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if self.pk is None:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Supplier(SoftDeleteModel):
    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True, editable=False)
    phone = models.CharField(max_length=13)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if self.pk is None:
            code = secrets.token_hex(3)
            self.slug = slugify(self.name) + '-' + code
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(SoftDeleteModel):
    UNIT_CHOICES = [
        ('pcs', 'штук'),
        ('kg', 'кг'),
        ('l', 'литров'),
        ('box', 'коробок'),
    ]

    name = models.CharField(max_length=200)
    sku = models.CharField(max_length=12, unique=True, editable=False)
    slug = models.SlugField(unique=True, editable=False)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='products')
    unit = models.CharField(max_length=3, choices=UNIT_CHOICES, default='pcs')
    buy_price = models.PositiveIntegerField()
    sell_price = models.PositiveIntegerField()
    margin = models.PositiveSmallIntegerField(editable=False, default=0)
    quantity = models.PositiveIntegerField(default=0, editable=False)
    min_quantity = models.PositiveIntegerField(default=5)
    photo = models.ImageField(upload_to='products/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if self.pk is None:
            prefix = self.category.slug[:3].upper()
            code = secrets.token_hex(2).upper()
            self.sku = prefix + '-' + code
            self.slug = slugify(self.name) + '-' + self.sku.lower()
        profit = self.sell_price - self.buy_price
        self.margin = profit * 100 // self.buy_price
        super().save(*args, **kwargs)

    def is_low(self):
        return self.quantity <= self.min_quantity

    def stock_value(self):
        return self.quantity * self.buy_price

    def __str__(self):
        return f'{self.name} ({self.sku})'


class StockMovement(models.Model):
    KIND_CHOICES = [
        ('in', 'Приход'),
        ('out', 'Расход'),
        ('writeoff', 'Списание'),
    ]

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='movements')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    quantity = models.PositiveIntegerField()
    price = models.PositiveIntegerField(editable=False)
    total = models.PositiveIntegerField(editable=False)
    note = models.CharField(max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='movements')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [
            ('make_writeoff', 'Может списывать товар'),
            ('view_reports', 'Может смотреть отчёты'),
            ('manage_team', 'Может давать роли'),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ValueError('Движение нельзя изменить')
        product = self.product
        if self.kind == 'in':
            self.price = product.buy_price
            product.quantity = product.quantity + self.quantity
        if self.kind == 'out':
            self.price = product.sell_price
            product.quantity = product.quantity - self.quantity
        if self.kind == 'writeoff':
            self.price = product.buy_price
            product.quantity = product.quantity - self.quantity
        self.total = self.price * self.quantity
        super().save(*args, **kwargs)
        product.save()

    def delete(self, *args, **kwargs):
        raise ValueError('Движение нельзя удалить')

    def __str__(self):
        return f'{self.get_kind_display()} {self.quantity} — {self.product.name}'


class PurchaseOrder(models.Model):
    STATUS_CHOICES = [
        ('ordered', 'Заказан'),
        ('received', 'Получен'),
        ('cancelled', 'Отменён'),
    ]

    number = models.CharField(max_length=12, unique=True, editable=False)
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='orders')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='orders')
    quantity = models.PositiveIntegerField()
    price = models.PositiveIntegerField(editable=False)
    total = models.PositiveIntegerField(editable=False)
    expected_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='ordered')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='purchase_orders')
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='received_orders')
    received_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [('receive_order', 'Может принимать заказы')]

    def save(self, *args, **kwargs):
        if self.pk is None:
            self.number = 'PO-' + secrets.token_hex(3).upper()
            self.price = self.product.buy_price
        self.total = self.price * self.quantity
        if self.status == 'received' and self.received_at is None:
            self.received_at = timezone.now()
        super().save(*args, **kwargs)

    def is_late(self):
        if self.status != 'ordered':
            return False
        return self.expected_date < timezone.now().date()

    def __str__(self):
        return self.number
