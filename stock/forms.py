from django import forms
from django.utils import timezone

from .models import Category, Supplier, Product, StockMovement, PurchaseOrder


class CategoryForm(forms.ModelForm):

    class Meta:
        model = Category
        fields = ['name']
        labels = {'name': 'Название (латиницей)'}


class SupplierForm(forms.ModelForm):

    class Meta:
        model = Supplier
        fields = ['name', 'phone', 'email', 'address']
        labels = {'name': 'Название', 'phone': 'Телефон', 'email': 'Почта', 'address': 'Адрес'}


class ProductForm(forms.ModelForm):

    class Meta:
        model = Product
        fields = ['name', 'category', 'supplier', 'unit', 'buy_price', 'sell_price', 'min_quantity', 'photo']
        labels = {
            'name': 'Название',
            'category': 'Категория',
            'supplier': 'Поставщик',
            'unit': 'Единица',
            'buy_price': 'Цена покупки',
            'sell_price': 'Цена продажи',
            'min_quantity': 'Мало, если осталось не больше',
            'photo': 'Фото',
        }

    def clean_buy_price(self):
        buy_price = self.cleaned_data['buy_price']
        if buy_price == 0:
            raise forms.ValidationError('Цена покупки должна быть больше 0')
        return buy_price

    def clean(self):
        cleaned = super().clean()
        buy_price = cleaned.get('buy_price')
        sell_price = cleaned.get('sell_price')
        if buy_price is None or sell_price is None:
            return cleaned
        if sell_price < buy_price:
            raise forms.ValidationError('Цена продажи не может быть меньше цены покупки')
        return cleaned


class MovementForm(forms.ModelForm):

    class Meta:
        model = StockMovement
        fields = ['quantity', 'note']
        labels = {'quantity': 'Количество', 'note': 'Заметка'}

    def clean_quantity(self):
        quantity = self.cleaned_data['quantity']
        if quantity == 0:
            raise forms.ValidationError('Количество должно быть больше 0')
        return quantity


class PurchaseOrderForm(forms.ModelForm):

    class Meta:
        model = PurchaseOrder
        fields = ['supplier', 'product', 'quantity', 'expected_date']
        labels = {'supplier': 'Поставщик', 'product': 'Товар', 'quantity': 'Количество', 'expected_date': 'Когда ждём'}
        widgets = {'expected_date': forms.DateInput(attrs={'type': 'date'})}

    def clean_expected_date(self):
        expected_date = self.cleaned_data['expected_date']
        if expected_date < timezone.now().date():
            raise forms.ValidationError('Дата не может быть в прошлом')
        return expected_date

    def clean(self):
        cleaned = super().clean()
        supplier = cleaned.get('supplier')
        product = cleaned.get('product')
        if supplier is None or product is None:
            return cleaned
        if product.supplier != supplier:
            raise forms.ValidationError('Этот товар не от этого поставщика')
        return cleaned
