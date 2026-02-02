from django.contrib import admin

admin.site.site_header = "scnr Admin"
admin.site.site_title = "scnr"
from .models import Category, Order, OrderItem, Product, ShiftReport


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    autocomplete_fields = ["product"]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "path", "parent"]
    list_filter = ["parent"]
    search_fields = ["name", "slug", "path"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "sku", "price", "stock_quantity", "active", "category"]
    list_filter = ["active", "category"]
    search_fields = ["name", "sku", "description"]
    autocomplete_fields = ["category", "parent_product"]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "customer_name", "customer_email", "status", "total", "inserted_at"]
    list_filter = ["status"]
    search_fields = ["customer_name", "customer_email"]
    inlines = [OrderItemInline]
    readonly_fields = ["inserted_at", "updated_at"]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ["id", "order", "product", "quantity", "unit_price"]
    list_filter = ["order"]
    search_fields = ["order__customer_name", "product__name"]
    autocomplete_fields = ["order", "product"]


@admin.register(ShiftReport)
class ShiftReportAdmin(admin.ModelAdmin):
    list_display = ["id", "date", "shift_type", "revenue", "orders_count", "created_at"]
    list_filter = ["shift_type", "date"]
    search_fields = ["notes"]
    readonly_fields = ["created_at", "updated_at"]
