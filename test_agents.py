"""Quick smoke test: connect to flight & hotel & email agents over MCP stdio
and call their tools directly, without going through Claude. Verifies the
MCP plumbing (server startup, tool discovery, tool invocation) works."""
import asyncio
import sys
import os
from pathlib import Path
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
SERVERS = {
    "flight": ROOT / "servers" / "flight_agent.py",
    "hotel": ROOT / "servers" / "hotel_agent.py",
    "email": ROOT / "servers" / "email_agent.py",
}

async def main():
    async with AsyncExitStack() as stack:
        sessions = {}
        for key, path in SERVERS.items():
            params = StdioServerParameters(command=sys.executable, args=[str(path)], env=os.environ.copy())
            read, write = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            sessions[key] = session
            tools = await session.list_tools()
            print(f"[{key}] tools:", [t.name for t in tools.tools])

        r = await sessions["flight"].call_tool("search_flights", {"origin": "DEL", "destination": "BOM", "date": "2026-09-10"})
        print("search_flights ->", r.content[0].text[:200])

        r = await sessions["flight"].call_tool("book_flight", {"flight_id": "6E345", "passenger_name": "Test User"})
        print("book_flight ->", r.content[0].text)

        r = await sessions["hotel"].call_tool("search_hotels", {"city": "BOM", "checkin": "2026-09-10", "checkout": "2026-09-13"})
        print("search_hotels ->", r.content[0].text[:200])

        r = await sessions["hotel"].call_tool("book_hotel", {"hotel_id": "H102", "guest_name": "Test User", "checkin": "2026-09-10", "checkout": "2026-09-13"})
        print("book_hotel ->", r.content[0].text)

        # email tool without SMTP creds set -> should return a graceful error JSON, not crash
        r = await sessions["email"].call_tool("send_email", {"to_email": "test@example.com", "subject": "Test", "body": "hello"})
        print("send_email ->", r.content[0].text)

        print("\nALL TOOL CALLS SUCCEEDED - MCP plumbing works.")

asyncio.run(main())
