"""MCP client for connecting to the Scenery MCP server."""

import asyncio
import logging
import os
import sys
import threading
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from scenery.config import get_settings

logger = logging.getLogger(__name__)


class MCPClient:
    """Client for communicating with the Scenery MCP server.
    
    Uses a dedicated event loop running in a background thread to manage
    the async MCP connection lifecycle properly.
    """

    def __init__(self, server_command: str = "scenery-mcp"):
        """Initialize the MCP client.

        Args:
            server_command: Command to start the MCP server
        """
        self.server_command = server_command
        self._session: ClientSession | None = None
        self._connected = False
        self._lock = threading.Lock()
        
        # Dedicated event loop for MCP operations
        self._loop: asyncio.AbstractEventLoop | None = None
        self._loop_thread: threading.Thread | None = None

    def _start_event_loop(self) -> None:
        """Start the dedicated event loop in a background thread."""
        if self._loop is not None:
            return
            
        self._loop = asyncio.new_event_loop()
        
        def run_loop():
            asyncio.set_event_loop(self._loop)
            self._loop.run_forever()
        
        self._loop_thread = threading.Thread(target=run_loop, daemon=True)
        self._loop_thread.start()

    def _run_async(self, coro):
        """Run an async coroutine on the dedicated event loop."""
        if self._loop is None:
            self._start_event_loop()
        
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result()

    async def _connect_async(self) -> None:
        """Internal async connect implementation."""
        logger.info(f"Connecting to MCP server: {self.server_command}")

        # Define server parameters (pass env so subprocess has OPENAI_API_KEY, DB_URL, etc.)
        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "scenery.mcp.server"],
            env=os.environ.copy(),
        )

        # Use the context managers properly within the same async context
        self._client_cm = stdio_client(server_params)
        read_stream, write_stream = await self._client_cm.__aenter__()

        self._session_cm = ClientSession(read_stream, write_stream)
        self._session = await self._session_cm.__aenter__()
        await self._session.initialize()

        self._connected = True
        logger.info("Connected to MCP server successfully")

        # Log available tools
        tools_response = await self._session.list_tools()
        tool_names = [tool.name for tool in tools_response.tools]
        logger.info(f"Available MCP tools: {tool_names}")

    def connect(self) -> None:
        """Connect to the MCP server."""
        with self._lock:
            if self._connected:
                logger.debug("Already connected to MCP server")
                return
            
            self._run_async(self._connect_async())

    async def _disconnect_async(self) -> None:
        """Internal async disconnect implementation."""
        logger.info("Disconnecting from MCP server...")

        try:
            if hasattr(self, '_session_cm') and self._session_cm:
                await self._session_cm.__aexit__(None, None, None)
            if hasattr(self, '_client_cm') and self._client_cm:
                await self._client_cm.__aexit__(None, None, None)
        except Exception as e:
            logger.debug(f"Error during disconnect (expected on shutdown): {e}")

        self._session = None
        self._connected = False
        logger.info("Disconnected from MCP server")

    def disconnect(self) -> None:
        """Disconnect from the MCP server."""
        with self._lock:
            if not self._connected:
                return
            
            try:
                self._run_async(self._disconnect_async())
            except Exception as e:
                logger.debug(f"Error during disconnect: {e}")
            finally:
                self._connected = False
                
                # Stop the event loop
                if self._loop is not None:
                    self._loop.call_soon_threadsafe(self._loop.stop)
                    self._loop = None

    async def _call_tool_async(self, name: str, arguments: dict[str, Any]) -> str:
        """Internal async call_tool implementation."""
        logger.info(f"Calling MCP tool: {name} with arguments: {arguments}")

        try:
            result = await self._session.call_tool(name, arguments=arguments)

            if result.isError:
                error_text = str(result.content)
                logger.error(f"MCP tool {name} returned error: {error_text}")
                return f"Error: {error_text}"

            # Extract text content from result
            if result.content:
                text_parts = []
                for content_block in result.content:
                    if hasattr(content_block, "text"):
                        text_parts.append(content_block.text)
                    else:
                        text_parts.append(str(content_block))
                response = "\n".join(text_parts)
            else:
                response = ""

            logger.debug(f"MCP tool {name} completed successfully")
            return response

        except Exception as e:
            logger.error(f"Error calling MCP tool {name}: {e}", exc_info=True)
            return f"Error calling tool {name}: {e}"

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        """Call a tool on the MCP server (synchronous).

        Args:
            name: Tool name
            arguments: Tool arguments

        Returns:
            Tool result as string
        """
        with self._lock:
            if not self._connected or not self._session:
                self._run_async(self._connect_async())
                self._connected = True

        return self._run_async(self._call_tool_async(name, arguments))

    @property
    def is_connected(self) -> bool:
        """Check if client is connected."""
        return self._connected


# Global client instance (initialized lazily)
_client: MCPClient | None = None
_client_lock = threading.Lock()


def get_mcp_client() -> MCPClient:
    """Get the global MCP client instance."""
    global _client
    with _client_lock:
        if _client is None:
            settings = get_settings()
            _client = MCPClient(server_command=settings.mcp_server_command)
        return _client


def call_mcp_tool_sync(name: str, arguments: dict[str, Any]) -> str:
    """Call an MCP tool synchronously.

    Used by LangChain tools which are synchronous.

    Args:
        name: Tool name
        arguments: Tool arguments

    Returns:
        Tool result as string
    """
    client = get_mcp_client()
    return client.call_tool(name, arguments)


def shutdown_mcp_client() -> None:
    """Shutdown the global MCP client."""
    global _client
    with _client_lock:
        if _client is not None:
            _client.disconnect()
            _client = None
