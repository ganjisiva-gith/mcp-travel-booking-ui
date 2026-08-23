"""
Flight Agent - MCP Server
==========================
Exposes two tools over the Model Context Protocol (MCP):
  - search_flights : find flights matching origin/destination/date
  - book_flight     : book a specific flight and return a confirmation

Run standalone (stdio transport) with:
    python servers/flight_agent.py

This server is normally launched as a subprocess by the orchestrator
(orchestrator/coordinator.py), which talks to it over stdio using the
MCP client SDK.
"""

import json
import random
import string
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DATA_FILE = Path(__file__).resolve().parent.parent / "mock_data" / "flights.json"

mcp = FastMCP("flight-agent")


def _load_flights():
    with open(DATA_FILE, "r") as f:
        return json.load(f)


def _gen_confirmation_code() -> str:
    return "FL-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


@mcp.tool()
def search_flights(origin: str, destination: str, date: str) -> str:
    """
    Search available flights.

    Args:
        origin: 3-letter origin airport code, e.g. "DEL"
        destination: 3-letter destination airport code, e.g. "BOM"
        date: travel date in YYYY-MM-DD format

    Returns:
        JSON string with a list of matching flights (flight_id, airline,
        times, price, seats_available).
    """
    flights = _load_flights()
    matches = [
        f for f in flights
        if f["origin"].upper() == origin.upper()
        and f["destination"].upper() == destination.upper()
        and f["date"] == date
    ]
    if not matches:
        return json.dumps({"status": "no_results", "flights": []})
    return json.dumps({"status": "ok", "flights": matches})


@mcp.tool()
def book_flight(flight_id: str, passenger_name: str) -> str:
    """
    Book a flight by flight_id for the given passenger.

    Args:
        flight_id: the flight identifier returned by search_flights (e.g. "6E345")
        passenger_name: full name of the passenger

    Returns:
        JSON string with booking confirmation details (confirmation_code,
        flight details, passenger_name, status).
    """
    flights = _load_flights()
    flight = next((f for f in flights if f["flight_id"] == flight_id), None)
    if not flight:
        return json.dumps({"status": "error", "message": f"Flight {flight_id} not found"})
    if flight["seats_available"] <= 0:
        return json.dumps({"status": "error", "message": f"Flight {flight_id} is fully booked"})

    confirmation = {
        "status": "confirmed",
        "confirmation_code": _gen_confirmation_code(),
        "passenger_name": passenger_name,
        "flight_id": flight["flight_id"],
        "airline": flight["airline"],
        "origin": flight["origin"],
        "destination": flight["destination"],
        "date": flight["date"],
        "departure_time": flight["departure_time"],
        "arrival_time": flight["arrival_time"],
        "price_usd": flight["price_usd"],
    }
    return json.dumps(confirmation)


if __name__ == "__main__":
    mcp.run(transport="stdio")
