"""Vector search and embedding generation for products."""

from typing import Any

from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.sql import functions as sa_func

from scenery.config import get_settings
from scenery.db.models import Category, Product
from scenery.db.session import get_session


def get_openai_client() -> OpenAI:
    """Get OpenAI client."""
    settings = get_settings()
    return OpenAI(api_key=settings.openai_api_key)


def generate_embedding(text: str) -> list[float]:
    """Generate embedding for text."""
    settings = get_settings()
    client = get_openai_client()

    response = client.embeddings.create(
        model=settings.embedding_model,
        input=text,
        dimensions=settings.embedding_dimensions,
    )

    return response.data[0].embedding


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for multiple texts."""
    settings = get_settings()
    client = get_openai_client()

    response = client.embeddings.create(
        model=settings.embedding_model,
        input=texts,
        dimensions=settings.embedding_dimensions,
    )

    return [d.embedding for d in response.data]


def search_products(
    query: str,
    top_k: int | None = None,
    in_stock_only: bool = False,
    active_only: bool = True,
) -> list[dict[str, Any]]:
    """Search products by semantic similarity.

    Args:
        query: Natural language search query
        top_k: Number of results to return (default from settings)
        in_stock_only: Only return products with stock > 0
        active_only: Only return active products (default True)

    Returns:
        List of product dicts with similarity scores
    """
    settings = get_settings()
    if top_k is None:
        top_k = settings.search_top_k

    # Generate query embedding
    query_embedding = generate_embedding(query)

    with get_session() as session:
        # Build search query using pgvector cosine distance
        distance_expr = Product.embedding.cosine_distance(query_embedding).label("distance")
        similarity_expr = (1.0 - distance_expr).label("similarity")

        stmt = (
            select(Product, similarity_expr)
            .options(joinedload(Product.category))
            .where(Product.embedding.is_not(None))
        )

        if active_only:
            stmt = stmt.where(Product.active == True)  # noqa: E712

        if in_stock_only:
            stmt = stmt.where(Product.stock_quantity > 0)

        stmt = stmt.order_by(distance_expr).limit(top_k)

        result = session.execute(stmt)

        products = []
        for row in result:
            product = row[0]
            similarity = row[1]
            product_dict = product.to_dict()
            product_dict["similarity"] = float(similarity)
            product_dict["stock_available"] = product.stock_quantity  # Alias for compatibility
            products.append(product_dict)

        return products


def get_product_by_id(product_id: int) -> dict[str, Any] | None:
    """Get a product by its database ID."""
    with get_session() as session:
        result = session.execute(
            select(Product)
            .options(joinedload(Product.category))
            .where(Product.id == product_id)
        )
        product = result.unique().scalar_one_or_none()

        if product:
            return product.to_dict()
        return None


def update_product_embedding(product_id: int) -> bool:
    """Generate and update embedding for a product.

    Args:
        product_id: The product's database ID

    Returns:
        True if successful, False if product not found
    """
    with get_session() as session:
        result = session.execute(
            select(Product)
            .options(joinedload(Product.category))
            .where(Product.id == product_id)
        )
        product = result.unique().scalar_one_or_none()

        if not product:
            return False

        # Build embedding text
        embedding_text = product.build_embedding_text()
        
        # Generate embedding
        embedding = generate_embedding(embedding_text)
        
        # Update product
        product.embedding = embedding
        session.commit()
        
        return True


def backfill_embeddings(batch_size: int = 50) -> int:
    """Generate embeddings for all products that don't have one.

    Args:
        batch_size: Number of products to process at once

    Returns:
        Number of products updated
    """
    updated = 0

    with get_session() as session:
        # Get products without embeddings
        result = session.execute(
            select(Product)
            .options(joinedload(Product.category))
            .where(Product.embedding.is_(None))
            .where(Product.active == True)  # noqa: E712
        )
        products = list(result.unique().scalars())

        # Process in batches
        for i in range(0, len(products), batch_size):
            batch = products[i : i + batch_size]
            texts = [p.build_embedding_text() for p in batch]
            embeddings = generate_embeddings(texts)

            for product, embedding in zip(batch, embeddings):
                product.embedding = embedding
                updated += 1

            session.commit()

    return updated
