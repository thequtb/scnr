# Scenery - Product Delivery Assistant

A conversational AI assistant for product delivery that uses vector embeddings for semantic product search and LangGraph for natural order placement flow. Uses Phoenix's PostgreSQL database directly.

## Features

- **Semantic Product Search**: Find products by describing what you're looking for using OpenAI embeddings
- **Conversational Order Flow**: Natural language order placement with LangGraph
- **Phoenix Integration**: Direct connection to Phoenix's PostgreSQL database
- **MCP Server**: Model Context Protocol tools for AI agent integration
- **API Service**: FastAPI endpoints for embedding generation and chat

## Setup

### 1. Install dependencies

```bash
cd scenery
uv sync
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your credentials:
# - OPENAI_API_KEY: Your OpenAI API key
# - DB_URL: Phoenix's PostgreSQL URL (default configured for dev)
```

### 3. Ensure Phoenix database is set up

The database tables are managed by Phoenix. Make sure you've run:

```bash
# From vphoenix root
mix ecto.create
mix ecto.migrate
mix run priv/repo/seeds.exs
```

## Usage

### API Service (for Phoenix)

```bash
uv run scenery-api
```

Runs at http://localhost:8000. Endpoints:
- `POST /embed` - Generate embeddings for text
- `POST /chat` - Intent detection + LLM conversation
- `POST /embed/product/{id}` - Generate and store embedding for a product
- `GET /health` - Health check

### CLI (for testing)

```bash
uv run scenery-cli
```

Interactive commands:
- Type messages naturally to chat
- `quit` or `exit` - Exit the assistant
- `clear` - Start a new conversation
- `cart` - View current selections
- `help` - Show help

### MCP Server

```bash
uv run scenery-mcp
```

Available tools:
- `product_search` - Semantic product search
- `order_place` - Place delivery orders
- `get_product` - Get product details

## Project Structure

```
scenery/
├── src/scenery/
│   ├── config.py           # Settings via pydantic-settings
│   ├── api/
│   │   └── main.py         # FastAPI app (/embed, /chat)
│   ├── db/
│   │   ├── models.py       # SQLAlchemy models (maps Phoenix tables)
│   │   └── session.py      # Database sessions
│   ├── embedding/
│   │   └── search.py       # Vector similarity search
│   ├── mcp/
│   │   ├── server.py       # MCP server with tools
│   │   └── client.py       # MCP client wrapper
│   ├── agent/
│   │   ├── graph.py        # LangGraph agent
│   │   ├── state.py        # Conversation state
│   │   └── prompts.py      # System prompts
│   └── cli/
│       └── main.py         # CLI REPL
└── tests/
```

## Architecture

```
┌─────────────┐     ┌─────────────────┐     ┌──────────────┐
│   CLI/API   │────▶│  LangGraph Agent │────▶│    Tools     │
└─────────────┘     │   (GPT-4o)      │     └──────┬───────┘
                    └─────────────────┘            │
                                          ┌────────┴────────┐
                                          │                 │
                                    ┌─────▼─────┐    ┌──────▼─────┐
                                    │  Phoenix  │    │   OpenAI   │
                                    │    DB     │    │    API     │
                                    │ (products,│    │ (embeddings│
                                    │  orders)  │    │   + chat)  │
                                    └───────────┘    └────────────┘
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key for embeddings and chat |
| `DB_URL` | PostgreSQL URL for Phoenix's database |

## Integration with Phoenix

Scenery uses Phoenix's database tables directly:
- `products` - Read for search, write embeddings
- `categories` - Read for category path in search results
- `orders` - Insert new orders
- `order_items` - Insert order line items

Phoenix calls Scenery's API for:
- Embedding generation (`POST /embed`)
- Chat/intent detection (`POST /chat`)
- Product embedding updates (`POST /embed/product/{id}`)

## License

MIT
