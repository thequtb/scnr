"""DRF API views."""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from django.utils.decorators import method_decorator
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from app.models import Order, OrderItem, Product
from app.serializers import OrderCreateSerializer, ProductDetailSerializer, ProductListSerializer
from .permissions import InternalApiKeyPermission


def health_view(request):
    """Health check endpoint."""
    return JsonResponse({"status": "ok"})


class ProductListView(ListAPIView):
    """List products."""
    queryset = Product.objects.filter(active=True).select_related("category")
    serializer_class = ProductListSerializer


class ProductDetailView(RetrieveAPIView):
    """Product detail by ID."""
    queryset = Product.objects.all()
    serializer_class = ProductDetailSerializer


class OrderCreateView(APIView):
    """Create order - requires X-API-Key or Authorization: Bearer."""
    permission_classes = [InternalApiKeyPermission]

    def post(self, request):
        data = request.data
        serializer = OrderCreateSerializer(data=data)
        if not serializer.is_valid():
            return Response(
                {"error": "validation_failed", "details": serializer.errors},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        order_data = serializer.validated_data["order"]
        items_data = serializer.validated_data["items"]

        delivery_required = getattr(settings, "DELIVERY_AVAILABLE", True)
        if delivery_required and not (order_data.get("delivery_address") or "").strip():
            return Response(
                {"error": "validation_failed", "details": {"order": ["delivery_address required when delivery is available"]}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        try:
            with transaction.atomic():
                order = Order.objects.create(
                    customer_name=order_data["customer_name"],
                    customer_email=order_data["customer_email"],
                    customer_phone=order_data.get("customer_phone"),
                    delivery_address=order_data.get("delivery_address"),
                    notes=order_data.get("notes"),
                    status="pending",
                    total=Decimal("0"),
                )
                total = Decimal("0")
                for item_data in items_data:
                    product_id = item_data["product_id"]
                    quantity = item_data["quantity"]
                    unit_price = item_data["unit_price"]
                    try:
                        product = Product.objects.select_for_update().get(id=product_id)
                    except Product.DoesNotExist:
                        return Response(
                            {"error": "validation_failed", "details": {"items": [f"Product {product_id} not found"]}},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        )
                    if not product.active:
                        return Response(
                            {"error": "validation_failed", "details": {"items": [f"Product {product.name} is not available"]}},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        )
                    if product.stock_quantity < quantity:
                        return Response(
                            {"error": "insufficient_stock"},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        )
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=quantity,
                        unit_price=unit_price,
                    )
                    product.stock_quantity -= quantity
                    product.save(update_fields=["stock_quantity"])
                    total += unit_price * quantity
                order.total = total
                order.save(update_fields=["total"])

            return Response(
                {
                    "id": order.id,
                    "customer_name": order.customer_name,
                    "customer_email": order.customer_email,
                    "status": order.status,
                    "total": str(order.total),
                    "inserted_at": order.inserted_at.isoformat() if order.inserted_at else None,
                },
                status=status.HTTP_201_CREATED,
            )
        except Exception:
            return Response(
                {"error": "validation_failed", "details": "Internal error"},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
