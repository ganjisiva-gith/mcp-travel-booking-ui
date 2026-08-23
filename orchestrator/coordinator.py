"""
Trip Coordinator (Orchestrator)
================================
This is the "brain" that ties the three MCP agents together:

    Flight Agent (servers/flight_agent.py)
    Hotel  Agent (servers/hotel_agent.py)
    Email  Agent (servers/email_agent.py)

It launches all three as MCP servers (stdio transport, one subprocess
each), collects their tool definitions, and hands them to Claude
(via the Anthropic API) inside an agentic tool-use loop.

Claude decides, step by step:
  1. Call the Flight Agent to search + book a flight
  2. Use the flight's arrival info to call the Hotel Agent
     (search + book a hotel for the matching dates/city)
  3. Summarize both bookings and call the Email Agent to send
     a confirmation email to the user

This is "agent-to-agent" communication in the sense that the output
of one agent (e.g. the booked flight's arrival date/city) becomes the
input to the next agent's tool call -- all mediated by the orchestrator
and decided by the LLM, not hardcoded glue code.

Usage:
    python orchestrator/coordinator.py
"""

import asyncio
import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
SERVERS = {
    "flight": ROOT / "servers" / "flight_agent.py",
    "hotel": ROOT / "servers" / "hotel_agent.py",
    "email": ROOT / "servers" / "email_agent.py",
}

MODEL = "claude-sonnet-4-6"


class MCPAgentHub:
    """Connects to multiple MCP servers and exposes a unified tool interface."""

    def __init__(self):
        self.sessions: dict[str, ClientSession] = {}
        self.exit_stack = AsyncExitStack()
        self.tool_to_server: dict[str, str] = {}  # prefixed_tool_name -> server key

    async def connect_all(self):
        for key, script_path in SERVERS.items():
            params = StdioServerParameters(
                command=sys.executable,
                args=[str(script_path)],
                env=os.environ.copy(),
            )
            stdio_transport = await self.exit_stack.enter_async_context(stdio_client(params))
            read, write = stdio_transport
            session = await self.exit_stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            self.sessions[key] = session
            print(f"[orchestrator] Connected to '{key}' agent ({script_path.name})")

    async def list_claude_tools(self):
        """Return tool schemas formatted for the Anthropic Messages API,
        with tool names prefixed by server key to avoid collisions."""
        claude_tools = []
        for key, session in self.sessions.items():
            resp = await session.list_tools()
            for tool in resp.tools:
                prefixed_name = f"{key}__{tool.name}"
                self.tool_to_server[prefixed_name] = key
                claude_tools.append({
                    "name": prefixed_name,
                    "description": f"[{key} agent] {tool.description}",
                    "input_schema": tool.inputSchema,
                })
        return claude_tools

    async def call_tool(self, prefixed_name: str, arguments: dict):
        server_key = self.tool_to_server[prefixed_name]
        real_tool_name = prefixed_name.split("__", 1)[1]
        session = self.sessions[server_key]
        result = await session.call_tool(real_tool_name, arguments)
        # MCP tool results are a list of content blocks; extract text
        text_parts = [c.text for c in result.content if hasattr(c, "text")]
        return "\n".join(text_parts)

    async def close(self):
        await self.exit_stack.aclose()


async def run_trip_booking(trip_request: str):
    hub = MCPAgentHub()
    await hub.connect_all()

    try:
        claude_tools = await hub.list_claude_tools()
        print(f"[orchestrator] {len(claude_tools)} tools available across all agents\n")

        anthropic = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

        system_prompt = (
            "You are a travel-booking orchestrator coordinating three specialist agents "
            "via tools: a Flight Agent (flight__*), a Hotel Agent (hotel__*), and an "
            "Email Agent (email__*).\n\n"
            "Workflow:\n"
            "1. Use flight__search_flights to find flight options for the trip, then use "
            "flight__book_flight to book the best option (cheapest, unless told otherwise).\n"
            "2. Using the destination city and the flight's arrival date as the hotel "
            "check-in date, use hotel__search_hotels to find hotel options in that city, "
            "then use hotel__book_hotel to book the best option for the requested number "
            "of nights.\n"
            "3. Once both bookings are confirmed, compose a clear HTML email summarizing "
            "the flight confirmation and hotel confirmation (include confirmation codes, "
            "dates, prices, and a total cost), and send it with email__send_email to the "
            "recipient address given in the request.\n"
            "4. Finally, reply to the user in plain text summarizing what was booked.\n\n"
            "Always pass concrete values to tools (no placeholders). Airport/city codes "
            "must be 3-letter codes. Dates must be YYYY-MM-DD."
        )

        messages = [{"role": "user", "content": trip_request}]

        while True:
            response = anthropic.messages.create(
                model=MODEL,
                max_tokens=2000,
                system=system_prompt,
                tools=claude_tools,
                messages=messages,
            )

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason != "tool_use":
                final_text = "".join(
                    block.text for block in response.content if block.type == "text"
                )
                print("\n=== Final summary from orchestrator ===\n")
                print(final_text)
                return final_text

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"[orchestrator] Calling {block.name} with {block.input}")
                    result_text = await hub.call_tool(block.name, block.input)
                    print(f"[orchestrator] Result: {result_text[:300]}\n")
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_text,
                    })

            messages.append({"role": "user", "content": tool_results})

    finally:
        await hub.close()


def build_default_request() -> str:
    """Build a sample trip request from environment variables / defaults."""
    return (
        f"Book a trip for {os.getenv('TRAVELER_NAME', 'John Doe')}.\n"
        f"Flight: from {os.getenv('ORIGIN', 'DEL')} to {os.getenv('DESTINATION', 'BOM')} "
        f"on {os.getenv('TRAVEL_DATE', '2026-09-10')}.\n"
        f"Hotel: stay {os.getenv('NIGHTS', '3')} nights in {os.getenv('DESTINATION', 'BOM')} "
        f"starting the day the flight lands.\n"
        f"Send the full booking confirmation (flight + hotel + total cost) to "
        f"{os.getenv('RECIPIENT_EMAIL', 'you@example.com')}."
    )


if __name__ == "__main__":
    request = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else build_default_request()
    print(f"[orchestrator] Trip request:\n{request}\n")
    asyncio.run(run_trip_booking(request))
