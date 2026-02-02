"""API URL configuration."""

from django.urls import path
from . import views

urlpatterns = [
    path("orders/", views.OrderCreateView.as_view()),
    path("products/", views.ProductListView.as_view()),
    path("products/<int:pk>/", views.ProductDetailView.as_view()),
]
