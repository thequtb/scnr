"""DRF serializers."""

from decimal import Decimal

from rest_framework import serializers

from .models import Order, OrderItem, Product


class ProductListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "name", "sku", "price", "stock_quantity", "active"]


class ProductDetailSerializer(serializers.ModelSerializer):
    category_path = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "name", "sku", "description", "price", "stock_quantity",
            "active", "base_name", "variant_label", "attributes", "photo_path",
            "ingredients", "category_id", "category_path",
        ]

    def get_category_path(self, obj):
        return obj.category.path if obj.category else None


class OrderItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(default=1, min_value=1)
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2)


class OrderCreateSerializer(serializers.Serializer):
    order = serializers.DictField()
    items = OrderItemCreateSerializer(many=True)

    def validate_order(self, value):
        required = ["customer_name", "customer_email"]
        for k in required:
            if not value.get(k):
                raise serializers.ValidationError(f"{k} is required")
        return value

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("At least one item required")
        return value
