from django.urls import path

from . import views

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),

    path('products/', views.ProductListView.as_view(), name='product-list'),
    path('products/add/', views.ProductCreateView.as_view(), name='product-add'),
    path('products/<slug:slug>/', views.ProductDetailView.as_view(), name='product-detail'),
    path('products/<slug:slug>/edit/', views.ProductUpdateView.as_view(), name='product-edit'),
    path('products/<slug:slug>/delete/', views.ProductDeleteView.as_view(), name='product-delete'),

    path('suppliers/', views.SupplierListView.as_view(), name='supplier-list'),
    path('suppliers/add/', views.SupplierCreateView.as_view(), name='supplier-add'),
    path('suppliers/<slug:slug>/', views.SupplierDetailView.as_view(), name='supplier-detail'),
    path('suppliers/<slug:slug>/edit/', views.SupplierUpdateView.as_view(), name='supplier-edit'),
    path('suppliers/<slug:slug>/delete/', views.SupplierDeleteView.as_view(), name='supplier-delete'),

    path('categories/', views.CategoryListView.as_view(), name='category-list'),
    path('categories/add/', views.CategoryCreateView.as_view(), name='category-add'),
    path('categories/<slug:slug>/edit/', views.CategoryUpdateView.as_view(), name='category-edit'),
    path('categories/<slug:slug>/delete/', views.CategoryDeleteView.as_view(), name='category-delete'),

    path('movements/', views.MovementListView.as_view(), name='movement-list'),
    path('movements/add/<slug:slug>/', views.MovementCreateView.as_view(), name='movement-add'),

    path('orders/', views.OrderListView.as_view(), name='order-list'),
    path('orders/add/', views.OrderCreateView.as_view(), name='order-add'),
    path('orders/<str:number>/', views.OrderDetailView.as_view(), name='order-detail'),
    path('orders/<str:number>/receive/', views.order_receive, name='order-receive'),
    path('orders/<str:number>/cancel/', views.order_cancel, name='order-cancel'),

    path('trash/', views.TrashView.as_view(), name='trash'),
    path('trash/restore/<str:model_name>/<int:pk>/', views.restore, name='restore'),
    path('trash/delete/<str:model_name>/<int:pk>/', views.delete_forever, name='delete-forever'),

    path('reports/', views.ReportsView.as_view(), name='reports'),
]
