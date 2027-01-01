import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


# pokazyvaet tolko zapisi, kotorye NE v korzine
class ActiveManager(models.Manager):

    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


# obshaya korzina: Category, Supplier i Product berut eto sebe
class SoftDeleteModel(models.Model):
    # True = zapis lezhit v korzine
    is_deleted = models.BooleanField(default=False)
    # kogda polozhili v korzinu
    deleted_at = models.DateTimeField(null=True, blank=True)

    # vidit tolko ne udalennye
    objects = ActiveManager()
    # vidit vse, dazhe udalennye
    all_objects = models.Manager()

    class Meta:
        abstract = True

    # ne stiraet, a kladet v korzinu
    def delete(self, *args, **kwargs):
        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save()

    # dostat iz korziny
    def restore(self):
        self.is_deleted = False
        self.deleted_at = None
        self.save()

    # udalit navsegda
    def hard_delete(self):
        super().delete()


# kategoriya tovara, naprimer Electronics
class Category(SoftDeleteModel):
    name = models.CharField(max_length=100, unique=True)
    # imya dlya adresa stranicy: "electronics", delaet save()
    slug = models.SlugField(unique=True, editable=False)

    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if self.pk is None:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# postavshik: u kogo my pokupaem tovar
class Supplier(SoftDeleteModel):
    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True, editable=False)
    phone = models.CharField(max_length=13)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    # u novogo postavshika delaet slug so sluchaynym hvostom
    def save(self, *args, **kwargs):
        self.name = self.name.strip()
        if self.pk is None:
            code = secrets.token_hex(3)
            self.slug = slugify(self.name) + '-' + code
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# tovar na sklade
class Product(SoftDeleteModel):
    UNIT_CHOICES = [
        ('pcs', 'штук'),
        ('kg', 'кг'),
        ('l', 'литров'),
        ('box', 'коробок'),
    ]

    name = models.CharField(max_length=200)
    # kod tovara, naprimer ELE-7ED0, delaet save()
    sku = models.CharField(max_length=12, unique=True, editable=False)
    slug = models.SlugField(unique=True, editable=False)
    # PROTECT = nelzya steret kategoriyu, poka v ney est tovary
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='products')
    # edinica: shtuki, kg, litry, korobki
    unit = models.CharField(max_length=3, choices=UNIT_CHOICES, default='pcs')
    # za skolko pokupaem
    buy_price = models.PositiveIntegerField()
    # za skolko prodaem
    sell_price = models.PositiveIntegerField()
    # nacenka v procentah, schitaet save()
    margin = models.PositiveSmallIntegerField(editable=False, default=0)
    # skolko seychas na sklade, menyaet tolko StockMovement
    quantity = models.PositiveIntegerField(default=0, editable=False)
    # esli ostalos stolko ili menshe = "malo na sklade"
    min_quantity = models.PositiveIntegerField(default=5)
    photo = models.ImageField(upload_to='products/', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # delaet sku i slug odin raz, nacenku schitaet kazhdyy raz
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

    # True = tovara malo
    def is_low(self):
        return self.quantity <= self.min_quantity

    # skolko deneg lezhit na sklade v etom tovare
    def stock_value(self):
        return self.quantity * self.buy_price

    def __str__(self):
        return f'{self.name} ({self.sku})'


# dvizhenie tovara: prihod, rashod ili spisanie (eto istoriya)
class StockMovement(models.Model):
    KIND_CHOICES = [
        ('in', 'Приход'),
        ('out', 'Расход'),
        ('writeoff', 'Списание'),
    ]

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='movements')
    # vid: in = prihod, out = rashod, writeoff = spisanie
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    quantity = models.PositiveIntegerField()
    # cena za shtuku, kopiruetsya iz tovara
    price = models.PositiveIntegerField(editable=False)
    # summa = price * quantity
    total = models.PositiveIntegerField(editable=False)
    # zametka, naprimer prichina spisaniya
    note = models.CharField(max_length=200, blank=True)
    # kto sdelal dvizhenie
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='movements')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [
            ('make_writeoff', 'Может списывать товар'),
            ('view_reports', 'Может смотреть отчёты'),
            ('manage_team', 'Может давать роли'),
        ]

    # sohranyaet dvizhenie i menyaet kolichestvo tovara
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

    # istoriyu udalyat nelzya
    def delete(self, *args, **kwargs):
        raise ValueError('Движение нельзя удалить')

    def __str__(self):
        return f'{self.get_kind_display()} {self.quantity} — {self.product.name}'


# zakaz postavshiku: my prosim privezti tovar na sklad
class PurchaseOrder(models.Model):
    # ordered = zhdem tovar, received = tovar prishel, cancelled = zakaz otmenen
    STATUS_CHOICES = [
        ('ordered', 'Заказан'),
        ('received', 'Получен'),
        ('cancelled', 'Отменён'),
    ]

    # nomer zakaza, naprimer PO-A1B2C3, delaet save()
    number = models.CharField(max_length=12, unique=True, editable=False)
    # u kogo zakazyvaem
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name='orders')
    # kakoy tovar zakazyvaem
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='orders')
    # skolko zakazyvaem
    quantity = models.PositiveIntegerField()
    # cena pokupki v den zakaza (potom ne menyaetsya)
    price = models.PositiveIntegerField(editable=False)
    # summa zakaza = price * quantity
    total = models.PositiveIntegerField(editable=False)
    # data, kogda my zhdem tovar ot postavshika
    expected_date = models.DateField()
    # chto seychas s zakazom
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='ordered')
    # kto sdelal zakaz
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='purchase_orders')
    # kto prinyal tovar (pusto, poka ne prinyat)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='received_orders')
    # kogda prinyali tovar
    received_at = models.DateTimeField(null=True, blank=True, editable=False)
    # kogda sdelali zakaz
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = [('receive_order', 'Может принимать заказы')]

    # novomu zakazu daet nomer i cenu, schitaet summu
    def save(self, *args, **kwargs):
        if self.pk is None:
            self.number = 'PO-' + secrets.token_hex(3).upper()
            self.price = self.product.buy_price
        self.total = self.price * self.quantity
        if self.status == 'received' and self.received_at is None:
            self.received_at = timezone.now()
        super().save(*args, **kwargs)

    # True = zakaz opazdyvaet: expected_date proshla, a tovara net
    def is_late(self):
        if self.status != 'ordered':
            return False
        return self.expected_date < timezone.now().date()

    def __str__(self):
        return self.number
