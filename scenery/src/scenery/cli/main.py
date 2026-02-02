"""CLI utility for testing the Scenery delivery assistant."""

import atexit
import logging
import sys
from typing import NoReturn

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.theme import Theme

from scenery.agent.graph import create_agent, run_conversation
from scenery.agent.state import AgentState
from scenery.mcp.client import get_mcp_client, shutdown_mcp_client

# Custom theme for the CLI
custom_theme = Theme({
    "user": "bold cyan",
    "assistant": "bold green",
    "system": "dim",
    "error": "bold red",
})

console = Console(theme=custom_theme)


def print_welcome() -> None:
    """Print welcome message."""
    welcome_text = """
# Scenery Delivery Assistant

Welcome! I'm here to help you find products and place delivery orders.

**Commands:**
- Type your message and press Enter to chat
- Type `quit` or `exit` to leave
- Type `clear` to start a new conversation
- Type `cart` to see your current selections
- Type `help` to see this message again
"""
    console.print(Panel(Markdown(welcome_text), title="Welcome", border_style="blue"))


def print_help() -> None:
    """Print help message."""
    from scenery.config import get_settings

    delivery_tip = (
        "\n- Confirm your delivery address before ordering"
        if get_settings().delivery_available
        else ""
    )
    help_text = f"""
**Available Commands:**

| Command | Description |
|---------|-------------|
| `quit`, `exit` | Exit the assistant |
| `clear` | Start a new conversation |
| `cart` | Show current cart/selections |
| `help` | Show this help message |

**Tips:**
- Describe what you're looking for naturally
- Provide your phone number when asked{delivery_tip}
"""
    console.print(Markdown(help_text))


def cleanup_mcp() -> None:
    """Cleanup MCP client on exit."""
    try:
        shutdown_mcp_client()
    except Exception:
        pass  # Ignore errors during cleanup


def run_cli() -> NoReturn:
    """Run the CLI REPL."""
    print_welcome()

    # Register cleanup handler
    atexit.register(cleanup_mcp)

    # Initialize MCP client connection
    console.print("[system]Connecting to MCP server...[/system]")
    try:
        mcp_client = get_mcp_client()
        mcp_client.connect()
        console.print("[system]MCP server connected![/system]")
    except Exception as e:
        console.print(f"[error]Failed to connect to MCP server: {e}[/error]")
        sys.exit(1)

    # Initialize agent and state
    console.print("[system]Initializing agent...[/system]")
    try:
        agent = create_agent()
        state = AgentState()
        console.print("[system]Agent ready![/system]\n")
    except Exception as e:
        console.print(f"[error]Failed to initialize agent: {e}[/error]")
        sys.exit(1)

    # Start with a greeting
    try:
        greeting = "Hello! I'd like to browse and possibly order some products."
        console.print(f"[system]Starting conversation...[/system]")
        response, state = run_conversation(agent, greeting, state)
        console.print(Panel(response, title="Assistant", border_style="green"))
    except Exception as e:
        console.print(f"[error]Error getting initial greeting: {e}[/error]")
        console.print("[system]You can start chatting anyway.[/system]")

    # Main conversation loop
    while True:
        try:
            # Get user input
            user_input = Prompt.ask("\n[user]You[/user]")

            # Handle special commands
            if user_input.lower() in ("quit", "exit"):
                console.print("[system]Goodbye! Thank you for using Scenery.[/system]")
                sys.exit(0)

            if user_input.lower() == "clear":
                state = AgentState()
                console.print("[system]Conversation cleared. Starting fresh![/system]")
                continue

            if user_input.lower() == "cart":
                console.print(Panel(state.get_cart_summary(), title="Your Cart"))
                continue

            if user_input.lower() == "help":
                print_help()
                continue

            if not user_input.strip():
                continue

            # Process message through agent
            with console.status("[system]Thinking...[/system]", spinner="dots"):
                response, state = run_conversation(agent, user_input, state)

            # Display response
            console.print(Panel(response, title="Assistant", border_style="green"))

        except KeyboardInterrupt:
            console.print("\n[system]Interrupted. Type 'quit' to exit.[/system]")
        except Exception as e:
            console.print(f"[error]Error: {e}[/error]")
            console.print("[system]Please try again.[/system]")


def main() -> None:
    """CLI entry point."""
    # Configure logging for the CLI
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    
    try:
        run_cli()
    except KeyboardInterrupt:
        console.print("\n[system]Goodbye![/system]")
        sys.exit(0)


if __name__ == "__main__":
    main()
