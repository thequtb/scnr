"""Telegram bot for Scenery delivery assistant using aiogram."""

import asyncio
import atexit
import io
import logging
import sys
from typing import NoReturn

import openai
from aiogram import Bot, Dispatcher, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from scenery.agent.graph import create_agent, run_conversation
from scenery.agent.state import AgentState
from scenery.config import get_settings
from scenery.mcp.client import get_mcp_client, shutdown_mcp_client

logger = logging.getLogger(__name__)

# Router for handling messages
router = Router()

# Per-user conversation state (keyed by chat_id)
user_states: dict[int, AgentState] = {}

# Global agent instance (created once at startup)
agent = None


def get_or_create_state(chat_id: int) -> AgentState:
    """Get or create conversation state for a user."""
    if chat_id not in user_states:
        user_states[chat_id] = AgentState()
    return user_states[chat_id]


async def transcribe_voice(bot: Bot, file_id: str) -> str:
    """Transcribe voice message using OpenAI Whisper.

    Args:
        bot: Telegram bot instance
        file_id: Telegram file ID of the voice message

    Returns:
        Transcribed text
    """
    settings = get_settings()

    # Download the voice file
    file = await bot.get_file(file_id)
    file_bytes = await bot.download_file(file.file_path)

    # Create a file-like object for the API
    audio_file = io.BytesIO(file_bytes.read())
    audio_file.name = "voice.ogg"

    # Transcribe using OpenAI Whisper
    client = openai.OpenAI(api_key=settings.openai_api_key)
    transcription = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_file,
    )

    return transcription.text


async def process_message(message: Message, text: str) -> None:
    """Process a text message through the agent.

    Args:
        message: Telegram message object
        text: Text to process (either direct or transcribed)
    """
    chat_id = message.chat.id

    # Send typing indicator
    await message.bot.send_chat_action(chat_id, "typing")

    # Get or create state for this user
    state = get_or_create_state(chat_id)

    try:
        # Run conversation through the agent
        response, new_state = run_conversation(agent, text, state)

        # Update user state
        user_states[chat_id] = new_state

        # Send response (split if too long for Telegram)
        await send_long_message(message, response)

    except Exception as e:
        logger.error(f"Error processing message for chat {chat_id}: {e}", exc_info=True)
        await message.answer(
            "Sorry, I encountered an error processing your message. Please try again."
        )


async def send_long_message(message: Message, text: str, max_length: int = 4096) -> None:
    """Send a message, splitting if necessary for Telegram's limit.

    Args:
        message: Original message to reply to
        text: Text to send
        max_length: Maximum message length (Telegram limit is 4096)
    """
    if len(text) <= max_length:
        await message.answer(text)
        return

    # Split into chunks at newlines when possible
    chunks = []
    current_chunk = ""

    for line in text.split("\n"):
        if len(current_chunk) + len(line) + 1 <= max_length:
            current_chunk += line + "\n"
        else:
            if current_chunk:
                chunks.append(current_chunk.rstrip())
            current_chunk = line + "\n"

    if current_chunk:
        chunks.append(current_chunk.rstrip())

    # Send each chunk
    for chunk in chunks:
        await message.answer(chunk)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """Handle /start command."""
    chat_id = message.chat.id

    # Reset state for this user
    user_states[chat_id] = AgentState()

    welcome_text = """Welcome to Scenery Delivery Assistant!

I can help you find products and place delivery orders.

**Commands:**
• Send me a text message to chat
• Send a voice message and I'll transcribe it
• /clear - Start a new conversation
• /cart - View your current selections
• /help - Show this message

What are you looking for today?"""

    await message.answer(welcome_text, parse_mode=ParseMode.MARKDOWN)

    # Send initial greeting through agent
    try:
        greeting = "Hello! I'd like to browse and possibly order some products."
        state = get_or_create_state(chat_id)
        response, new_state = run_conversation(agent, greeting, state)
        user_states[chat_id] = new_state
        await send_long_message(message, response)
    except Exception as e:
        logger.error(f"Error sending initial greeting: {e}", exc_info=True)


@router.message(Command("clear"))
async def cmd_clear(message: Message) -> None:
    """Handle /clear command - reset conversation."""
    chat_id = message.chat.id
    user_states[chat_id] = AgentState()
    await message.answer("Conversation cleared! Starting fresh. What would you like to find?")


@router.message(Command("cart"))
async def cmd_cart(message: Message) -> None:
    """Handle /cart command - show current selections."""
    chat_id = message.chat.id
    state = get_or_create_state(chat_id)
    cart_summary = state.get_cart_summary()
    await message.answer(cart_summary)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """Handle /help command."""
    from scenery.config import get_settings

    delivery_tip = (
        "\n• Confirm delivery address before ordering"
        if get_settings().delivery_available
        else ""
    )
    help_text = f"""**Scenery Delivery Assistant**

**How to use:**
• Send text messages to describe what you're looking for
• Send voice messages - I'll transcribe and respond
• Provide your details when ordering

**Commands:**
• /start - Start fresh
• /clear - Clear conversation history
• /cart - View your cart
• /help - Show this help

**Tips:**
• Describe products naturally ("I need fresh vegetables")
• Provide your phone number when asked{delivery_tip}"""

    await message.answer(help_text, parse_mode=ParseMode.MARKDOWN)


@router.message(lambda m: m.voice is not None)
async def handle_voice(message: Message) -> None:
    """Handle voice messages - transcribe and process."""
    chat_id = message.chat.id
    logger.info(f"Received voice message from chat {chat_id}")

    # Send typing indicator while transcribing
    await message.bot.send_chat_action(chat_id, "typing")

    try:
        # Transcribe voice to text
        text = await transcribe_voice(message.bot, message.voice.file_id)
        logger.info(f"Transcribed voice message: {text[:100]}...")

        # Echo transcription to user
        await message.answer(f"🎤 I heard: _{text}_", parse_mode=ParseMode.MARKDOWN)

        # Process the transcribed text
        await process_message(message, text)

    except Exception as e:
        logger.error(f"Error handling voice message: {e}", exc_info=True)
        await message.answer(
            "Sorry, I couldn't process your voice message. Please try again or send a text message."
        )


@router.message(lambda m: m.text is not None)
async def handle_text(message: Message) -> None:
    """Handle text messages."""
    chat_id = message.chat.id
    text = message.text.strip()

    if not text:
        return

    logger.info(f"Received text message from chat {chat_id}: {text[:100]}...")
    await process_message(message, text)


def cleanup_mcp() -> None:
    """Cleanup MCP client on exit."""
    try:
        shutdown_mcp_client()
    except Exception:
        pass


async def run_bot() -> NoReturn:
    """Run the Telegram bot."""
    global agent

    settings = get_settings()

    if not settings.telegram_bot_token:
        logger.error("TELEGRAM_BOT_TOKEN not set in environment")
        print("Error: TELEGRAM_BOT_TOKEN not set. Add it to your .env file.")
        sys.exit(1)

    # Register cleanup handler
    atexit.register(cleanup_mcp)

    # Initialize MCP client
    logger.info("Connecting to MCP server...")
    try:
        mcp_client = get_mcp_client()
        mcp_client.connect()
        logger.info("MCP server connected!")
    except Exception as e:
        logger.error(f"Failed to connect to MCP server: {e}")
        print(f"Error: Failed to connect to MCP server: {e}")
        sys.exit(1)

    # Initialize agent
    logger.info("Initializing agent...")
    try:
        agent = create_agent()
        logger.info("Agent ready!")
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        print(f"Error: Failed to initialize agent: {e}")
        sys.exit(1)

    # Create bot and dispatcher
    bot = Bot(token=settings.telegram_bot_token)
    dp = Dispatcher()
    dp.include_router(router)

    # Start polling
    logger.info("Starting Telegram bot...")
    print("Scenery Telegram bot is running! Press Ctrl+C to stop.")

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


def main() -> None:
    """Entry point for the Telegram bot."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        print("\nBot stopped.")
        sys.exit(0)


if __name__ == "__main__":
    main()
