"""SQLAlchemy models mapping to Phoenix's database tables."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class Category(Base):
    """Category model mapping to Phoenix's categories table."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    path: Mapped[str | None] = mapped_column(String(255))
    embedding: Mapped[list[float] | None] = mapped_column(Vector(3072))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    inserted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Relationships
    parent: Mapped["Category | None"] = relationship(
        "Category", remote_side=[id], back_populates="children"
    )
    children: Mapped[list["Category"]] = relationship("Category", back_populates="parent")
    products: Mapped[list["Product"]] = relationship("Product", back_populates="category")

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "path": self.path,
        }


class Product(Base):
    """Product model mapping to Phoenix's products table."""

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    sku: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    stock_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    base_name: Mapped[str | None] = mapped_column(String(255))
    variant_label: Mapped[str | None] = mapped_column(String(255))
    attributes: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    photo_path: Mapped[str | None] = mapped_column(String(255))
    ingredients: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(3072))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("categories.id"))
    parent_product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id"))
    inserted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Relationships
    category: Mapped["Category | None"] = relationship("Category", back_populates="products")
    parent_product: Mapped["Product | None"] = relationship(
        "Product", remote_side=[id], back_populates="variants"
    )
    variants: Mapped[list["Product"]] = relationship("Product", back_populates="parent_product")
    order_items: Mapped[list["OrderItem"]] = relationship("OrderItem", back_populates="product")

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "sku": self.sku,
            "description": self.description,
            "price": float(self.price) if self.price else None,
            "stock_quantity": self.stock_quantity,
            "active": self.active,
            "base_name": self.base_name,
            "variant_label": self.variant_label,
            "attributes": self.attributes,
            "photo_path": self.photo_path,
            "ingredients": self.ingredients,
            "category": self.category.path if self.category else None,
            "category_id": self.category_id,
        }

    def build_embedding_text(self) -> str:
        """Build text representation for embedding generation."""
        parts = [
            self.base_name,
            self.name,
            self.category.path if self.category else None,
            self.description,
            self.ingredients,
            self.variant_label,
            self._format_attributes(),
        ]
        return " | ".join(p for p in parts if p)

    def _format_attributes(self) -> str | None:
        """Format attributes dict as string."""
        if not self.attributes:
            return None
        return ", ".join(f"{k}: {v}" for k, v in self.attributes.items())


class Order(Base):
    """Order model mapping to Phoenix's orders table."""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_phone: Mapped[str | None] = mapped_column(String(255))
    delivery_address: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    total: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    inserted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Relationships
    order_items: Mapped[list["OrderItem"]] = relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "customer_name": self.customer_name,
            "customer_email": self.customer_email,
            "customer_phone": self.customer_phone,
            "delivery_address": self.delivery_address,
            "status": self.status,
            "total": float(self.total) if self.total else None,
            "notes": self.notes,
            "items": [item.to_dict() for item in self.order_items],
        }


class OrderItem(Base):
    """Order item model mapping to Phoenix's order_items table."""

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), nullable=False)
    inserted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Relationships
    order: Mapped["Order"] = relationship("Order", back_populates="order_items")
    product: Mapped["Product"] = relationship("Product", back_populates="order_items")

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "quantity": self.quantity,
            "unit_price": float(self.unit_price) if self.unit_price else None,
            "product_id": self.product_id,
            "product_name": self.product.name if self.product else None,
        }

    def line_total(self) -> Decimal:
        """Calculate line total for this item."""
        return self.unit_price * self.quantity
