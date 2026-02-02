"""MCP server for Scenery product delivery assistant (uses Phoenix's database)."""

import json
import logging
from datetime import datetime
from decimal import Decimal
from typing import Any

import httpx
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool
from sqlalchemy import select

from scenery.config import get_settings
from scenery.db import Order, OrderItem, Product, get_session
from scenery.embedding.search import get_product_by_id, search_products

# Configure logger
logger = logging.getLogger(__name__)

# Create MCP server
server = Server("scenery")


def _order_place_required() -> list[str]:
    settings = get_settings()
    if settings.delivery_available:
        return ["customer_name", "customer_email", "delivery_address", "products"]
    return ["customer_name", "customer_email", "products"]


@server.list_tools()
async def list_tools() -> list[Tool]:
    """List available tools."""
    logger.debug("Listing available tools")
    settings = get_settings()
    order_desc = (
        "Place a delivery order for products. "
        "Requires customer info, delivery address, and product list. "
        "Creates an order in the system."
        if settings.delivery_available
        else "Place an order for products. "
        "Requires customer info and product list. "
        "Creates an order in the system."
    )
    return [
        Tool(
            name="product_search",
            description=(
                "Search for products using natural language. "
                "Returns products matching the query with semantic similarity. "
                "Use this to help customers find products by describing what they want."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": (
                            "Natural language description of what the customer is "
                            "looking for (e.g., 'something sweet', 'red wine', "
                            "'vegetarian options')"
                        ),
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Number of results to return (default 5)",
                        "default": 5,
                    },
                    "in_stock_only": {
                        "type": "boolean",
                        "description": "Only return products that are in stock",
                        "default": False,
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="order_place",
            description=order_desc,
            inputSchema={
                "type": "object",
                "properties": {
                    "customer_name": {
                        "type": "string",
                        "description": "Customer's full name",
                    },
                    "customer_email": {
                        "type": "string",
                        "description": "Customer's email address",
                    },
                    "customer_phone": {
                        "type": "string",
                        "description": "Customer's phone number (optional)",
                    },
                    "delivery_address": {
                        "type": "string",
                        "description": "Full delivery address (required when delivery is available)",
                    },
                    "products": {
                        "type": "array",
                        "description": "List of products to order",
                        "items": {
                            "type": "object",
                            "properties": {
                                "product_id": {
                                    "type": "integer",
                                    "description": "Product ID from search results",
                                },
                                "quantity": {
                                    "type": "integer",
                                    "description": "Quantity to order",
                                    "default": 1,
                                },
                            },
                            "required": ["product_id"],
                        },
                    },
                    "notes": {
                        "type": "string",
                        "description": "Delivery notes or special instructions",
                    },
                },
                "required": _order_place_required(),
            },
        ),
        Tool(
            name="get_product",
            description="Get details of a specific product by ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "product_id": {
                        "type": "integer",
                        "description": "Product ID",
                    },
                },
                "required": ["product_id"],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """Handle tool calls."""
    logger.info(f"Tool call: {name} with arguments: {arguments}")
    try:
        if name == "product_search":
            result = await handle_product_search(arguments)
            logger.debug("product_search completed successfully")
            return result
        elif name == "order_place":
            result = await handle_order_place(arguments)
            logger.debug("order_place completed successfully")
            return result
        elif name == "get_product":
            result = await handle_get_product(arguments)
            logger.debug("get_product completed successfully")
            return result
        else:
            logger.warning(f"Unknown tool requested: {name}")
            return [TextContent(type="text", text=f"Unknown tool: {name}")]
    except Exception as e:
        logger.error(f"Error in tool call {name}: {e}", exc_info=True)
        return [TextContent(type="text", text=f"Error: {str(e)}")]


async def handle_product_search(args: dict[str, Any]) -> list[TextContent]:
    """Handle product search tool."""
    query = args["query"]
    top_k = args.get("top_k", 5)
    in_stock_only = args.get("in_stock_only", False)

    logger.info(
        f"Searching products: query='{query}', top_k={top_k}, in_stock_only={in_stock_only}"
    )

    products = search_products(query, top_k=top_k, in_stock_only=in_stock_only)

    if not products:
        logger.info(f"No products found for query: '{query}'")
        return [
            TextContent(
                type="text",
                text="No products found matching your search.",
            )
        ]

    logger.info(f"Found {len(products)} products for query: '{query}'")

    # Format results
    result_lines = [f"Found {len(products)} products:\n"]
    for i, p in enumerate(products, 1):
        stock_status = (
            f"({p['stock_quantity']} in stock)"
            if p.get("stock_quantity", 0) > 0
            else "(out of stock)"
        )
        price = f"₸{p['price']:.2f}" if p.get("price") else "Price N/A"
        result_lines.append(
            f"{i}. {p['name']} - {price} {stock_status}\n"
            f"   ID: {p['id']}, Similarity: {p['similarity']:.2%}"
        )
        if p.get("description"):
            desc = (
                p["description"][:100] + "..."
                if len(p["description"]) > 100
                else p["description"]
            )
            result_lines.append(f"   {desc}")

    return [TextContent(type="text", text="\n".join(result_lines))]


def _order_payload(customer_name, customer_email, customer_phone, delivery_address, notes, order_items_data):
    return {
        "order": {
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "delivery_address": delivery_address,
            "notes": notes,
        },
        "items": [
            {"product_id": item["product"].id, "quantity": item["quantity"], "unit_price": str(item["unit_price"])}
            for item in order_items_data
        ],
    }


async def _place_order_via_api(base_url: str, api_key: str, path: str, payload: dict, items_text: str, total: Decimal, customer_name: str, customer_email: str) -> list[TextContent] | None:
    """Place order via REST API. Returns result or None on failure."""
    url = f"{base_url.rstrip('/')}{path}"
    headers = {"Content-Type": "application/json", "X-API-Key": api_key}
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
    except httpx.RequestError as e:
        logger.exception("API request failed: %s", e)
        return [TextContent(type="text", text=f"Order could not be placed: failed to reach API ({e!s}).")]
    if resp.status_code in (200, 201):
        data = resp.json()
        order_id = data.get("id", "?")
        return [
            TextContent(
                type="text",
                text=(
                    f"Order placed successfully!\n"
                    f"  Order ID: {order_id}\n"
                    f"  Customer: {customer_name} ({customer_email})\n"
                    f"  Items:\n{items_text}\n"
                    f"  Total: ₸{total:.2f}\n"
                    f"  Status: pending"
                ),
            )
        ]
    if resp.status_code == 422:
        err = resp.json()
        if err.get("error") == "insufficient_stock":
            return [TextContent(type="text", text="Order could not be placed: insufficient stock for one or more items.")]
        return [TextContent(type="text", text=f"Order could not be placed: validation failed ({err.get('details', err)}).")]
    if resp.status_code == 401:
        return [TextContent(type="text", text="Order could not be placed: internal API unauthorized.")]
    logger.warning("API unexpected status %s: %s", resp.status_code, resp.text)
    return [TextContent(type="text", text=f"Order could not be placed: server returned {resp.status_code}.")]


async def handle_order_place(args: dict[str, Any]) -> list[TextContent]:
    """Handle order placement. Prefers Django API, then Phoenix API, then DB fallback."""
    customer_name = args["customer_name"]
    customer_email = args["customer_email"]
    customer_phone = args.get("customer_phone")
    delivery_address = args.get("delivery_address") or ""
    products_list = args["products"]
    notes = args.get("notes")

    addr_preview = (delivery_address[:50] + "...") if delivery_address else "(none)"
    logger.info(
        f"Placing order: customer={customer_name}, address={addr_preview}, products={len(products_list)}"
    )

    settings = get_settings()

    # Validate products and build items (needed for both Phoenix API and fallback DB write)
    with get_session() as session:
        order_items_data = []
        total = Decimal("0")

        for item in products_list:
            product_id = item["product_id"]
            quantity = item.get("quantity", 1)

            logger.debug(f"Validating product: product_id={product_id}, quantity={quantity}")

            result = session.execute(select(Product).where(Product.id == product_id))
            product = result.scalar_one_or_none()

            if not product:
                logger.warning(f"Product ID {product_id} not found during order validation")
                return [
                    TextContent(type="text", text=f"Product ID {product_id} not found.")
                ]

            if not product.active:
                return [
                    TextContent(
                        type="text",
                        text=f"Product '{product.name}' is not available.",
                    )
                ]

            if product.stock_quantity < quantity:
                return [
                    TextContent(
                        type="text",
                        text=f"Not enough stock for '{product.name}'. "
                        f"Requested: {quantity}, Available: {product.stock_quantity}",
                    )
                ]

            line_total = product.price * quantity
            total += line_total
            order_items_data.append(
                {
                    "product": product,
                    "quantity": quantity,
                    "unit_price": product.price,
                }
            )

    items_text = "\n".join(
        f"  - {item['product'].name} x{item['quantity']} @ ${item['unit_price']:.2f}"
        for item in order_items_data
    )
    payload = _order_payload(customer_name, customer_email, customer_phone, delivery_address, notes, order_items_data)

    # Prefer Django API (scnr), then Phoenix API
    django_url = (settings.django_api_url or "").strip()
    django_key = (settings.django_internal_api_key or "").strip()
    if django_url and django_key:
        result = await _place_order_via_api(django_url, django_key, "/api/orders/", payload, items_text, total, customer_name, customer_email)
        if result and "could not be placed" not in result[0].text:
            return result
        # On hard failure, fall through to try Phoenix or DB
        if result and "could not be placed" in result[0].text and "failed to reach" not in result[0].text:
            return result  # validation/unauthorized - don't fallback
        logger.info("Django API unavailable, trying Phoenix or DB fallback")

    phoenix_url = (settings.phoenix_api_url or "").rstrip("/")
    phoenix_key = settings.phoenix_internal_api_key
    if phoenix_url and phoenix_key:
        result = await _place_order_via_api(phoenix_url, phoenix_key, "/api/orders", payload, items_text, total, customer_name, customer_email)
        if result and "could not be placed" not in result[0].text:
            return result
        if result and "could not be placed" in result[0].text and "failed to reach" not in result[0].text:
            return result

    # Fallback: write to DB directly (no real-time admin update)
    with get_session() as session:
        now = datetime.utcnow()
        order = Order(
            customer_name=customer_name,
            customer_email=customer_email,
            customer_phone=customer_phone,
            delivery_address=delivery_address,
            status="pending",
            total=total,
            notes=notes,
            inserted_at=now,
            updated_at=now,
        )
        session.add(order)
        session.flush()

        for item_data in order_items_data:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data["product"].id,
                quantity=item_data["quantity"],
                unit_price=item_data["unit_price"],
                inserted_at=now,
                updated_at=now,
            )
            session.add(order_item)
            # Decrement stock in this session
            prod = session.get(Product, item_data["product"].id)
            if prod is not None:
                prod.stock_quantity -= item_data["quantity"]

        session.commit()

    logger.info(
        f"Order placed successfully (DB): order_id={order.id}, total=₸{total:.2f}, customer={customer_name}"
    )

    return [
        TextContent(
            type="text",
            text=(
                f"Order placed successfully!\n"
                f"  Order ID: {order.id}\n"
                f"  Customer: {customer_name} ({customer_email})\n"
                f"  Items:\n{items_text}\n"
                f"  Total: ₸{total:.2f}\n"
                f"  Status: pending"
            ),
        )
    ]


async def handle_get_product(args: dict[str, Any]) -> list[TextContent]:
    """Handle get product tool."""
    product_id = args["product_id"]

    logger.info(f"Getting product: product_id={product_id}")

    product = get_product_by_id(product_id)

    if not product:
        logger.warning(f"Product {product_id} not found")
        return [TextContent(type="text", text=f"Product {product_id} not found.")]

    logger.debug(f"Product retrieved successfully: product_id={product_id}, name={product.get('name')}")
    return [
        TextContent(
            type="text",
            text=json.dumps(product, indent=2, default=str),
        )
    ]


async def run_server() -> None:
    """Run the MCP server."""
    logger.info("Starting MCP server...")
    async with stdio_server() as (read_stream, write_stream):
        logger.info("MCP server initialized, waiting for requests...")
        await server.run(read_stream, write_stream, server.create_initialization_options())
    logger.info("MCP server shutting down")


def main() -> None:
    """CLI entry point for MCP server."""
    import asyncio

    # Configure logging for MCP server
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    logger.info("MCP server starting...")
    asyncio.run(run_server())


if __name__ == "__main__":
    main()
