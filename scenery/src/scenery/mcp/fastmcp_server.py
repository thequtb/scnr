"""FastMCP server with streamable-http transport for production deployment."""

import asyncio
import logging
import os

from fastmcp import FastMCP

from scenery.mcp.server import handle_get_product, handle_order_place, handle_product_search

logger = logging.getLogger(__name__)
mcp = FastMCP("scenery")


def _text_from_result(result: list) -> str:
    """Extract text from MCP TextContent result."""
    if result and hasattr(result[0], "text"):
        return result[0].text
    return str(result)


@mcp.tool()
async def product_search(query: str, top_k: int = 5, in_stock_only: bool = False) -> str:
    """Search for products using natural language. Returns products matching the query with semantic similarity."""
    result = await handle_product_search(
        {"query": query, "top_k": top_k, "in_stock_only": in_stock_only}
    )
    return _text_from_result(result)


@mcp.tool()
async def order_place(
    customer_name: str,
    customer_email: str,
    products: list[dict],
    customer_phone: str | None = None,
    delivery_address: str | None = None,
    notes: str | None = None,
) -> str:
    """Place an order for products. Requires customer info and product list. Creates an order in the system."""
    args = {
        "customer_name": customer_name,
        "customer_email": customer_email,
        "products": products,
        "customer_phone": customer_phone,
        "delivery_address": delivery_address or "",
        "notes": notes,
    }
    result = await handle_order_place(args)
    return _text_from_result(result)


@mcp.tool()
async def get_product(product_id: int) -> str:
    """Get details of a specific product by ID."""
    result = await handle_get_product({"product_id": product_id})
    return _text_from_result(result)


def main() -> None:
    """Run MCP server with streamable-http transport."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    host = os.environ.get("MCP_HTTP_HOST", "0.0.0.0")
    port = int(os.environ.get("MCP_HTTP_PORT", "8001"))
    path = os.environ.get("MCP_HTTP_PATH", "/mcp")
    logger.info("Starting MCP server (streamable-http) on %s:%s%s", host, port, path)
    mcp.run(transport="streamable-http", host=host, port=port, path=path)


if __name__ == "__main__":
    main()
