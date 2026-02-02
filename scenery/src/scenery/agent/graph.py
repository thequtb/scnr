"""LangGraph agent for conversational product delivery."""

import logging
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from scenery.agent.prompts import get_system_prompt
from scenery.agent.state import AgentState
from scenery.config import get_settings
from scenery.mcp.client import call_mcp_tool_sync

logger = logging.getLogger(__name__)


# Define tools as LangChain tools
@tool
def product_search(
    query: str,
    top_k: int = 5,
    in_stock_only: bool = False,
) -> str:
    """Search for products using natural language.

    Args:
        query: Natural language description of what the customer is looking for
        top_k: Number of results to return
        in_stock_only: Only return products that are in stock

    Returns:
        Formatted list of matching products
    """
    logger.info(f"product_search called: query='{query}', top_k={top_k}, in_stock_only={in_stock_only}")
    return call_mcp_tool_sync("product_search", {
        "query": query,
        "top_k": top_k,
        "in_stock_only": in_stock_only,
    })


@tool
def get_product(product_id: int) -> str:
    """Get details of a specific product by its ID.

    Args:
        product_id: The product ID from search results

    Returns:
        Product details including name, price, description, and stock
    """
    logger.info(f"get_product called: product_id={product_id}")
    return call_mcp_tool_sync("get_product", {
        "product_id": product_id,
    })


@tool
def order_place(
    customer_name: str,
    customer_email: str,
    products: list[dict[str, Any]],
    delivery_address: str | None = None,
    customer_phone: str | None = None,
    notes: str | None = None,
) -> str:
    """Place a delivery order.

    Args:
        customer_name: Customer's full name
        customer_email: Customer's email address
        products: List of products with product_id and quantity
        delivery_address: Full delivery address (required when delivery is available)
        customer_phone: Customer's phone number (optional)
        notes: Delivery notes or special instructions (optional)

    Returns:
        Order confirmation with order number and total
    """
    logger.info(f"order_place called: customer={customer_name}, products={len(products)}")
    args = {
        "customer_name": customer_name,
        "customer_email": customer_email,
        "delivery_address": delivery_address or "",
        "products": products,
    }
    if customer_phone:
        args["customer_phone"] = customer_phone
    if notes:
        args["notes"] = notes
    return call_mcp_tool_sync("order_place", args)


# All tools available to the agent
TOOLS = [product_search, get_product, order_place]


def create_agent(model_name: str = "gpt-4o") -> StateGraph:
    """Create the LangGraph agent for delivery assistant.

    Args:
        model_name: OpenAI model to use

    Returns:
        Compiled LangGraph workflow
    """
    settings = get_settings()

    # Create the LLM with tools
    llm = ChatOpenAI(
        model=model_name,
        api_key=settings.openai_api_key,
        temperature=0.7,
    ).bind_tools(TOOLS)

    # Define the agent node
    def agent_node(state: AgentState) -> dict[str, Any]:
        """Process messages and decide next action."""
        logger.debug(f"Agent node processing: {len(state.messages)} messages in state")
        
        # Add system message if not present
        messages = list(state.messages)
        if not messages or not isinstance(messages[0], SystemMessage):
            prompt = get_system_prompt(get_settings().delivery_available)
            messages = [SystemMessage(content=prompt)] + messages

        # Get LLM response
        try:
            logger.debug("Invoking LLM...")
            response = llm.invoke(messages)
            
            # Log tool calls if present
            if hasattr(response, "tool_calls") and response.tool_calls:
                logger.info(f"LLM requested {len(response.tool_calls)} tool calls: {[tc['name'] for tc in response.tool_calls]}")
            
            return {"messages": [response]}
        except Exception as e:
            logger.error(f"Error in agent_node LLM invocation: {e}", exc_info=True)
            raise

    # Define routing logic
    def should_continue(state: AgentState) -> str:
        """Decide whether to continue with tools or end."""
        last_message = state.messages[-1]

        # If the last message has tool calls, route to tools
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            logger.debug(f"Routing to tools: {len(last_message.tool_calls)} tool calls")
            return "tools"

        # Otherwise, we're done (waiting for user input)
        logger.debug("Routing to END - no tool calls")
        return END

    # Build the graph
    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", ToolNode(TOOLS))

    # Set entry point
    workflow.set_entry_point("agent")

    # Add edges
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            END: END,
        },
    )
    workflow.add_edge("tools", "agent")

    # Compile
    return workflow.compile()


def run_conversation(
    agent: StateGraph,
    user_message: str,
    state: AgentState | None = None,
) -> tuple[str, AgentState]:
    """Run a single turn of conversation.

    Args:
        agent: Compiled agent graph
        user_message: User's message
        state: Current conversation state (or None for new conversation)

    Returns:
        Tuple of (assistant response, updated state)
    """
    logger.info(f"run_conversation called: message='{user_message[:100]}...'")
    
    if state is None:
        state = AgentState()
        logger.debug("Created new conversation state")

    # Add user message
    state.messages.append(HumanMessage(content=user_message))

    # Run agent
    try:
        logger.debug("Invoking agent graph...")
        result = agent.invoke(state)
        logger.debug("Agent graph completed successfully")
    except Exception as e:
        logger.error(f"Error invoking agent graph: {e}", exc_info=True)
        raise

    # Extract response
    new_state = AgentState(**result)
    last_message = new_state.messages[-1]

    # Get the text content from the last message
    if hasattr(last_message, "content"):
        response = last_message.content
    else:
        response = str(last_message)

    logger.debug(f"Conversation turn complete: response_length={len(response)}")
    return response, new_state
