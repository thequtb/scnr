"""Domain models matching Phoenix schema for scenery compatibility."""

from decimal import Decimal

from django.db import models
from pgvector.django import VectorField


class Category(models.Model):
    """Category model - table matches Phoenix categories."""

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    description = models.TextField(blank=True, null=True)
    path = models.CharField(max_length=255, blank=True, null=True)
    embedding = VectorField(dimensions=3072, null=True, blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    inserted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    """Product model - table matches Phoenix products."""

    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.IntegerField(default=0)
    active = models.BooleanField(default=True)
    base_name = models.CharField(max_length=255, blank=True, null=True)
    variant_label = models.CharField(max_length=255, blank=True, null=True)
    attributes = models.JSONField(default=dict, blank=True)
    photo_path = models.CharField(max_length=255, blank=True, null=True)
    ingredients = models.TextField(blank=True, null=True)
    embedding = VectorField(dimensions=3072, null=True, blank=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    parent_product = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="variants",
    )
    inserted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "products"
        ordering = ["name"]

    def __str__(self):
        return self.name

    def build_embedding_text(self):
        """Build text representation for embedding generation."""
        parts = [
            self.base_name,
            self.name,
            self.category.path if self.category else None,
            self.description,
            self.ingredients,
            self.variant_label,
        ]
        if self.attributes:
            parts.append(", ".join(f"{k}: {v}" for k, v in self.attributes.items()))
        return " | ".join(str(p) for p in parts if p)


class Order(models.Model):
    """Order model - table matches Phoenix orders."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("processing", "Processing"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    customer_name = models.CharField(max_length=255)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=255, blank=True, null=True)
    delivery_address = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=50, default="pending", choices=STATUS_CHOICES)
    total = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0"), null=True
    )
    notes = models.TextField(blank=True, null=True)
    inserted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "orders"
        ordering = ["-inserted_at"]

    def __str__(self):
        return f"Order #{self.id} - {self.customer_name}"


class OrderItem(models.Model):
    """Order item model - table matches Phoenix order_items."""

    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="order_items"
    )
    product = models.ForeignKey(
        Product, on_delete=models.SET_NULL, null=True, related_name="order_items"
    )
    quantity = models.IntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    inserted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "order_items"

    def __str__(self):
        return f"{self.quantity}x {self.product.name if self.product else '?'}"

    @property
    def line_total(self):
        return self.unit_price * self.quantity
