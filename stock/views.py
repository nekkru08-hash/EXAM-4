from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum, F, Q, ProtectedError
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import TemplateView, ListView, DetailView, CreateView, UpdateView, DeleteView

from .forms import CategoryForm, SupplierForm, ProductForm, MovementForm, PurchaseOrderForm
from .models import Category, Supplier, Product, StockMovement, PurchaseOrder


# sohranyaet filtry, kogda perehodim na stranicu 2, 3...
class QueryMixin:

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop('page', None)
        context['query'] = params.urlencode()
        return context


# glavnaya stranica: cifry, zakazy na segodnya, poslednie dvizheniya
class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'stock/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        if not user.groups.exists() and not user.is_superuser:
            context['no_role'] = True
            return context
        today = timezone.now().date()
        products = Product.objects.all()
        context['products_count'] = products.count()
        context['low_count'] = products.filter(quantity__lte=F('min_quantity')).count()
        value = products.aggregate(total=Sum(F('quantity') * F('buy_price')))
        context['stock_value'] = value['total'] or 0
        context['last_movements'] = StockMovement.objects.select_related('product', 'created_by').order_by('-created_at')[:10]
        orders = PurchaseOrder.objects.filter(status='ordered').select_related('supplier', 'product')
        # zakazy, kotorye zhdem segodnya
        context['orders_today'] = orders.filter(expected_date=today)
        # zakazy, kotorye opazdyvayut
        context['orders_late'] = orders.filter(expected_date__lt=today)
        return context


# spisok tovarov: poisk, filtry, sortirovka
class ProductListView(LoginRequiredMixin, PermissionRequiredMixin, QueryMixin, ListView):
    permission_required = 'stock.view_product'
    model = Product
    template_name = 'stock/product_list.html'
    paginate_by = 10

    def get_queryset(self):
        products = Product.objects.select_related('category', 'supplier')
        q = self.request.GET.get('q', '')
        if q:
            products = products.filter(Q(name__icontains=q) | Q(sku__icontains=q))
        category = self.request.GET.get('category', '')
        if category:
            products = products.filter(category__slug=category)
        supplier = self.request.GET.get('supplier', '')
        if supplier:
            products = products.filter(supplier__slug=supplier)
        low = self.request.GET.get('low', '')
        if low:
            products = products.filter(quantity__lte=F('min_quantity'))
        sort = self.request.GET.get('sort', '')
        if sort == 'quantity':
            return products.order_by('quantity')
        if sort == 'margin':
            return products.order_by('-margin')
        return products.order_by('name')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.order_by('name')
        context['suppliers'] = Supplier.objects.order_by('name')
        return context


# stranica odnogo tovara i ego dvizheniya
class ProductDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = 'stock.view_product'
    model = Product
    template_name = 'stock/product_detail.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['movements'] = self.object.movements.select_related('created_by').order_by('-created_at')[:20]
        return context


# dobavit tovar
class ProductCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = 'stock.add_product'
    model = Product
    form_class = ProductForm
    template_name = 'stock/form.html'
    success_url = reverse_lazy('product-list')


# izmenit tovar
class ProductUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = 'stock.change_product'
    model = Product
    form_class = ProductForm
    template_name = 'stock/form.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('product-list')


# polozhit tovar v korzinu (tolko esli kolichestvo 0)
class ProductDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = 'stock.delete_product'
    model = Product
    template_name = 'stock/confirm_delete.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('product-list')

    def form_valid(self, form):
        if self.object.quantity > 0:
            return render(self.request, 'stock/confirm_delete.html', {'object': self.object, 'error': 'Сначала товар должен закончиться (количество 0)'})
        return super().form_valid(form)


# spisok postavshikov i skolko u nih tovarov
class SupplierListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'stock.view_supplier'
    model = Supplier
    template_name = 'stock/supplier_list.html'
    paginate_by = 10

    def get_queryset(self):
        return Supplier.objects.annotate(products_count=Count('products', filter=Q(products__is_deleted=False))).order_by('name')


# stranica postavshika: ego tovary i skolko my zaplatili
class SupplierDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = 'stock.view_supplier'
    model = Supplier
    template_name = 'stock/supplier_detail.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        supplier = self.object
        context['products'] = Product.objects.filter(supplier=supplier)
        paid = supplier.orders.filter(status='received').aggregate(total=Sum('total'))
        context['paid'] = paid['total'] or 0
        return context


# dobavit postavshika
class SupplierCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = 'stock.add_supplier'
    model = Supplier
    form_class = SupplierForm
    template_name = 'stock/form.html'
    success_url = reverse_lazy('supplier-list')


# izmenit postavshika
class SupplierUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = 'stock.change_supplier'
    model = Supplier
    form_class = SupplierForm
    template_name = 'stock/form.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('supplier-list')


# polozhit postavshika v korzinu (tolko esli u nego net tovarov)
class SupplierDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = 'stock.delete_supplier'
    model = Supplier
    template_name = 'stock/confirm_delete.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('supplier-list')

    def form_valid(self, form):
        has_products = Product.objects.filter(supplier=self.object).exists()
        if has_products:
            return render(self.request, 'stock/confirm_delete.html', {'object': self.object, 'error': 'У поставщика есть товары'})
        return super().form_valid(form)


# spisok kategoriy i skolko v nih tovarov
class CategoryListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'stock.view_product'
    model = Category
    template_name = 'stock/category_list.html'

    def get_queryset(self):
        only_active = Q(products__is_deleted=False)
        return Category.objects.annotate(products_count=Count('products', filter=only_active)).order_by('name')


# dobavit kategoriyu
class CategoryCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = 'stock.add_category'
    model = Category
    form_class = CategoryForm
    template_name = 'stock/form.html'
    success_url = reverse_lazy('category-list')


# izmenit kategoriyu
class CategoryUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    permission_required = 'stock.change_category'
    model = Category
    form_class = CategoryForm
    template_name = 'stock/form.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('category-list')


# polozhit kategoriyu v korzinu (tolko esli v ney net tovarov)
class CategoryDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    permission_required = 'stock.delete_category'
    model = Category
    template_name = 'stock/confirm_delete.html'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'
    success_url = reverse_lazy('category-list')

    def form_valid(self, form):
        has_products = Product.objects.filter(category=self.object).exists()
        if has_products:
            return render(self.request, 'stock/confirm_delete.html', {'object': self.object, 'error': 'В категории есть товары'})
        return super().form_valid(form)


# novoe dvizhenie: prihod, rashod ili spisanie (vid beretsya iz ?kind=)
class MovementCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = StockMovement
    form_class = MovementForm
    template_name = 'stock/movement_form.html'

    # kakoy vid dvizheniya v adrese
    def get_kind(self):
        kind = self.request.GET.get('kind', 'in')
        if kind not in ['in', 'out', 'writeoff']:
            return 'in'
        return kind

    # komu mozhno: dlya spisaniya nuzhno osoboe pravo make_writeoff
    def test_func(self):
        user = self.request.user
        if not user.has_perm('stock.add_stockmovement'):
            return False
        if self.get_kind() == 'writeoff':
            return user.has_perm('stock.make_writeoff')
        return True

    def get_product(self):
        return get_object_or_404(Product, slug=self.kwargs['slug'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['product'] = self.get_product()
        context['kind'] = self.get_kind()
        return context

    # proveryaet, hvataet li tovara i est li prichina spisaniya
    def form_valid(self, form):
        product = self.get_product()
        kind = self.get_kind()
        quantity = form.cleaned_data['quantity']
        note = form.cleaned_data['note']
        if kind != 'in' and quantity > product.quantity:
            form.add_error('quantity', f'На складе только {product.quantity}')
            return self.form_invalid(form)
        if kind == 'writeoff' and note == '':
            form.add_error('note', 'Для списания напишите причину')
            return self.form_invalid(form)
        form.instance.product = product
        form.instance.kind = kind
        form.instance.created_by = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy('product-detail', kwargs={'slug': self.kwargs['slug']})


# istoriya vseh dvizheniy i summy
class MovementListView(LoginRequiredMixin, PermissionRequiredMixin, QueryMixin, ListView):
    permission_required = 'stock.view_stockmovement'
    model = StockMovement
    template_name = 'stock/movement_list.html'
    paginate_by = 20

    def get_queryset(self):
        movements = StockMovement.objects.select_related('product', 'created_by')
        kind = self.request.GET.get('kind', '')
        if kind:
            movements = movements.filter(kind=kind)
        date = self.request.GET.get('date', '')
        if date:
            movements = movements.filter(created_at__date=date)
        return movements.order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['totals'] = StockMovement.objects.aggregate(
            total_in=Sum('total', filter=Q(kind='in')),
            total_out=Sum('total', filter=Q(kind='out')),
            total_writeoff=Sum('total', filter=Q(kind='writeoff')),
        )
        return context


# spisok zakazov postavshikam
class OrderListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'stock.view_purchaseorder'
    model = PurchaseOrder
    template_name = 'stock/order_list.html'
    paginate_by = 10

    def get_queryset(self):
        orders = PurchaseOrder.objects.select_related('supplier', 'product')
        status = self.request.GET.get('status', '')
        if status:
            orders = orders.filter(status=status)
        return orders.order_by('-created_at')


# novyy zakaz postavshiku
class OrderCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    permission_required = 'stock.add_purchaseorder'
    model = PurchaseOrder
    form_class = PurchaseOrderForm
    template_name = 'stock/form.html'
    success_url = reverse_lazy('order-list')

    # esli prishli s knopki "Zakazat", tovar i postavshik uzhe vybrany
    def get_initial(self):
        initial = super().get_initial()
        slug = self.request.GET.get('product', '')
        if slug == '':
            return initial
        product = Product.objects.filter(slug=slug).first()
        if product is None:
            return initial
        initial['product'] = product
        initial['supplier'] = product.supplier
        return initial

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


# stranica odnogo zakaza, ishem po nomeru PO-...
class OrderDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = 'stock.view_purchaseorder'
    model = PurchaseOrder
    template_name = 'stock/order_detail.html'
    slug_field = 'number'
    slug_url_kwarg = 'number'


# prinyat zakaz: tovar prishel, sozdaem prihod na sklad
@login_required
@permission_required('stock.receive_order', raise_exception=True)
def order_receive(request, number):
    order = get_object_or_404(PurchaseOrder, number=number)

    if request.method != 'POST':
        return redirect('order-detail', number)

    if order.status != 'ordered':
        return redirect('order-detail', number)

    StockMovement.objects.create(
        product=order.product,
        kind='in',
        quantity=order.quantity,
        note=f'Заказ {order.number}',
        created_by=request.user,
    )
    order.status = 'received'
    order.received_by = request.user
    order.save()
    return redirect('order-detail', number)


# otmenit zakaz (tolko esli ego eshe zhdem)
@login_required
@permission_required('stock.change_purchaseorder', raise_exception=True)
def order_cancel(request, number):
    order = get_object_or_404(PurchaseOrder, number=number)

    if request.method != 'POST':
        return redirect('order-detail', number)

    if order.status != 'ordered':
        return redirect('order-detail', number)

    order.status = 'cancelled'
    order.save()
    return redirect('order-detail', number)


# korzina: vse udalennye tovary, postavshiki i kategorii
class TrashView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = 'stock.delete_product'
    template_name = 'stock/trash.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['products'] = Product.all_objects.filter(is_deleted=True)
        context['suppliers'] = Supplier.all_objects.filter(is_deleted=True)
        context['categories'] = Category.all_objects.filter(is_deleted=True)
        return context


# slovo iz adresa -> model
def get_model(name):
    if name == 'product':
        return Product
    if name == 'supplier':
        return Supplier
    if name == 'category':
        return Category
    return None


# vosstanovit iz korziny
@login_required
@permission_required('stock.delete_product', raise_exception=True)
def restore(request, model_name, pk):
    model = get_model(model_name)
    if model is None:
        raise PermissionDenied

    item = get_object_or_404(model.all_objects, pk=pk, is_deleted=True)
    if request.method == 'POST':
        item.restore()
    return redirect('trash')


# udalit navsegda: tolko superpolzovatel
@login_required
def delete_forever(request, model_name, pk):
    if not request.user.is_superuser:
        raise PermissionDenied

    model = get_model(model_name)
    if model is None:
        raise PermissionDenied

    item = get_object_or_404(model.all_objects, pk=pk, is_deleted=True)
    if request.method != 'POST':
        return redirect('trash')

    # ProtectedError = u zapisi est istoriya, steret nelzya
    try:
        item.hard_delete()
    except ProtectedError:
        return render(request, 'stock/trash_error.html', {'item': item})

    return redirect('trash')


# otchety: dengi po kategoriyam, top-5 prodazh, spisaniya
class ReportsView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = 'stock.view_reports'
    template_name = 'stock/reports.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        only_active = Q(products__is_deleted=False)
        value = Sum(F('products__quantity') * F('products__buy_price'), filter=only_active)
        context['categories'] = Category.objects.annotate(products_count=Count('products', filter=only_active), value=value).order_by('name')
        context['top_sold'] = Product.objects.annotate(sold=Sum('movements__quantity', filter=Q(movements__kind='out'))).filter(sold__gt=0).order_by('-sold')[:5]
        context['writeoffs'] = StockMovement.objects.filter(kind='writeoff').aggregate(total=Sum('total'))['total'] or 0
        return context
