"""
Scenery API Service for VyzorPhoenix.

Provides:
- POST /embed - Generate embeddings from text
- POST /chat - Intent detection + LLM conversation
- POST /embed/product/{id} - Generate and store embedding for a product
"""

from typing import Optional

import base64
from fastapi import FastAPI, File, HTTPException, UploadFile
from openai import OpenAI
from pydantic import BaseModel

from scenery.config import get_settings
from scenery.embedding import generate_embedding, generate_embeddings, update_product_embedding

app = FastAPI(title="Scenery API Service")

# System prompt for chat
SYSTEM_PROMPT = """You are a friendly marketplace assistant for VyzorPhoenix.
You help users find products and answer questions in a natural, conversational way.

Be warm, helpful, and conversational. Handle general chat (greetings, small talk, 
unrelated questions) with natural replies—do NOT search for those.

When the user shows potential interest in products—e.g. mentions a category 
("wine", "something for dinner"), occasion ("gift for mom"), need ("something to drink"), 
or asks what you have—trigger a product search so you can suggest real options. 
You do not need to wait for an explicit "I want to buy X"; browsing interest and 
vague interest are enough. Use the conversation to refine and recommend once you 
have search results."""


# Request/Response models
class EmbedRequest(BaseModel):
    text: str | list[str]


class EmbedResponse(BaseModel):
    embedding: list[float] | None = None
    embeddings: list[list[float]] | None = None


class Message(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class Product(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    price: float
    category: Optional[str] = None
    attributes: Optional[dict] = None
    photo_path: Optional[str] = None
    ingredients: Optional[str] = None


class ChatRequest(BaseModel):
    message: str
    history: list[Message] = []
    products: list[Product] | None = None


class ChatResponse(BaseModel):
    intent: str  # "product_search" or "conversation"
    response: Optional[str] = None
    search_query: Optional[str] = None


class EmbedProductResponse(BaseModel):
    success: bool
    product_id: int


class ExtractIngredientsResponse(BaseModel):
    ingredients: str


def get_openai_client() -> OpenAI:
    """Get OpenAI client."""
    settings = get_settings()
    return OpenAI(api_key=settings.openai_api_key)


@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/embed", response_model=EmbedResponse)
def embed(request: EmbedRequest):
    """Generate embeddings for text using OpenAI API."""
    try:
        if isinstance(request.text, str):
            embedding = generate_embedding(request.text)
            return EmbedResponse(embedding=embedding)
        else:
            embeddings = generate_embeddings(request.text)
            return EmbedResponse(embeddings=embeddings)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/embed/product/{product_id}", response_model=EmbedProductResponse)
def embed_product(product_id: int):
    """Generate and store embedding for a product."""
    try:
        success = update_product_embedding(product_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"Product {product_id} not found")
        return EmbedProductResponse(success=True, product_id=product_id)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    """
    Process a chat message with natural conversation flow.
    
    Flow:
    1. If products are provided: generate response recommending those products
    2. Otherwise: detect intent—search when user shows potential product interest; reply in conversation for small talk only
    """
    try:
        settings = get_settings()
        client = get_openai_client()

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Add conversation history
        for msg in request.history:
            messages.append({"role": msg.role, "content": msg.content})

        # Phase 2: Products list was provided (even if empty) - this is a response to a search
        if request.products is not None:
            if len(request.products) == 0:
                # Search was done but no products found
                user_content = f"""The user asked: "{request.message}"

I searched but couldn't find any products matching their request. 
Please apologize politely and ask if they'd like to try a different search, be more specific, 
or if you can help them another way. Be helpful and conversational."""
            else:
                # Products found - recommend them
                products_context = _format_products_for_context(request.products)
                user_content = f"""The user said: "{request.message}"

I found these products that might match:
{products_context}

Please recommend the most relevant products naturally. Mention names, prices, and why they might 
like each one. Be conversational and helpful."""

            messages.append({"role": "user", "content": user_content})

            response = client.chat.completions.create(
                model=settings.chat_model,
                messages=messages,
                temperature=0.7,
                max_tokens=500,
            )

            return ChatResponse(
                intent="product_search",
                response=response.choices[0].message.content,
            )

        # Phase 1: Analyze message and respond naturally
        return _detect_intent_with_function(request.message, messages, client, settings)

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _detect_intent_with_function(
    message: str, base_messages: list, client: OpenAI, settings
) -> ChatResponse:
    """Use function calling for reliable intent detection."""
    tools = [
        {
            "type": "function",
            "function": {
                "name": "search_products",
                "description": "Search for products when the user shows potential interest in finding, browsing, or learning about products—e.g. they mention a category, occasion, need, or ask what's available. Use for vague interest too (e.g. 'something to drink', 'gift ideas'); you can recommend and refine after. Do NOT use for pure small talk, greetings only, or unrelated topics.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "search_query": {
                            "type": "string",
                            "description": "Search query from the user's message—can be specific (e.g. 'red wine under $20') or broad when interest is vague (e.g. 'drinks', 'gift ideas', 'dinner')",
                        }
                    },
                    "required": ["search_query"],
                },
            },
        }
    ]

    messages = base_messages + [{"role": "user", "content": message}]

    response = client.chat.completions.create(
        model=settings.chat_model,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        temperature=0.7,
        max_tokens=500,
    )

    assistant_message = response.choices[0].message

    # Check if the model decided to call the search function
    if assistant_message.tool_calls:
        tool_call = assistant_message.tool_calls[0]
        if tool_call.function.name == "search_products":
            import json

            args = json.loads(tool_call.function.arguments)
            return ChatResponse(
                intent="product_search",
                search_query=args.get("search_query"),
                response=None,
            )

    # No function call - this is a conversation response
    return ChatResponse(
        intent="conversation",
        response=assistant_message.content,
        search_query=None,
    )


def _format_products_for_context(products: list[Product]) -> str:
    """Format products into a string for LLM context."""
    lines = []
    for p in products:
        line = f"- {p.name}: ₸{p.price:.2f}"
        if p.description:
            line += f" - {p.description[:100]}"
        if p.category:
            line += f" (Category: {p.category})"
        if p.ingredients:
            line += f" | Ingredients: {p.ingredients[:80]}..."
        if p.attributes:
            attrs_str = ", ".join(f"{k}: {v}" for k, v in p.attributes.items())
            line += f" | {attrs_str}"
        lines.append(line)
    return "\n".join(lines) if lines else "No products found."


@app.post("/extract-ingredients", response_model=ExtractIngredientsResponse)
async def extract_ingredients(file: UploadFile = File(...)):
    """Extract ingredients from a product photo using GPT Vision."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image")
    try:
        contents = await file.read()
        if len(contents) == 0:
            raise HTTPException(status_code=400, detail="Empty file")
        b64 = base64.standard_b64encode(contents).decode("utf-8")
        media_type = file.content_type or "image/jpeg"
        client = get_openai_client()
        settings = get_settings()
        response = client.chat.completions.create(
            model=settings.chat_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Extract and list all ingredients from this product label or packaging. Return only the ingredients text, one per line or comma-separated. Do not add any preamble.",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{media_type};base64,{b64}"},
                        },
                    ],
                }
            ],
            max_tokens=500,
        )
        text = response.choices[0].message.content or ""
        return ExtractIngredientsResponse(ingredients=text.strip())
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def main():
    """Entry point for scenery-api command."""
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
