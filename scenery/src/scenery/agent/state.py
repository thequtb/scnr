"""Agent state definition for order flow tracking."""

from typing import Annotated, Any, Literal

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from langchain_core.messages import BaseMessage


class CustomerInfo(BaseModel):
    """Customer information collected during conversation."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None


class SelectedProduct(BaseModel):
    """A product selected for the order."""

    product_id: int
    name: str
    price: float | None = None
    quantity: int = 1


class AgentState(BaseModel):
    """State tracked throughout the conversation.

    Tracks messages, selected products, customer info, and order status.
    """

    # Conversation messages (with reducer for appending)
    messages: Annotated[list[BaseMessage], add_messages] = Field(default_factory=list)

    # Products selected for order
    selected_products: list[SelectedProduct] = Field(default_factory=list)

    # Customer information
    customer: CustomerInfo = Field(default_factory=CustomerInfo)

    # Delivery address
    delivery_address: str | None = None

    # Order flow status
    order_status: Literal["browsing", "collecting_info", "confirming", "placed"] = (
        "browsing"
    )

    # Last placed order info
    order_result: dict[str, Any] | None = None

    class Config:
        arbitrary_types_allowed = True

    def get_cart_summary(self) -> str:
        """Get summary of selected products."""
        if not self.selected_products:
            return "Cart is empty"

        lines = ["Current cart:"]
        total = 0.0
        for p in self.selected_products:
            price_str = f"₸{p.price:.2f}" if p.price else "N/A"
            lines.append(f"  - {p.name} x{p.quantity} @ {price_str}")
            if p.price:
                total += p.price * p.quantity

        lines.append(f"  Total: ₸{total:.2f}")
        return "\n".join(lines)

    def get_missing_info(self) -> list[str]:
        """Get list of missing required information for order."""
        from scenery.config import get_settings

        missing = []
        if not self.selected_products:
            missing.append("products (search and select products)")
        if not self.customer.name:
            missing.append("customer name")
        if not self.customer.email:
            missing.append("email address")
        if get_settings().delivery_available and not self.delivery_address:
            missing.append("delivery address")
        return missing
