"""
Hotel Agent - MCP Server
=========================
Exposes two tools over the Model Context Protocol (MCP):
  - search_hotels : find hotels in a city
  - book_hotel     : book a specific hotel and return a confirmation

Run standalone (stdio transport) with:
    python servers/hotel_agent.py

Normally launched as a subprocess by the orchestrator
(orchestrator/coordinator.py).
"""

import json
import random
import string
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DATA_FILE = Path(__file__).resolve().parent.parent / "mock_data" / "hotels.json"

mcp = FastMCP("hotel-agent")


def _load_hotels():
    with open(DATA_FILE, "r") as f:
        return json.load(f)


def _gen_confirmation_code() -> str:
    return "HT-" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


@mcp.tool()
def search_hotels(city: str, checkin: str, checkout: str) -> str:
    """
    Search available hotels in a city.

    Args:
        city: 3-letter city/airport code, e.g. "BOM"
        checkin: check-in date, YYYY-MM-DD
        checkout: check-out date, YYYY-MM-DD

    Returns:
        JSON string with a list of matching hotels (hotel_id, name, rating,
        price_per_night_usd, rooms_available, amenities).
    """
    hotels = _load_hotels()
    matches = [h for h in hotels if h["city"].upper() == city.upper()]
    if not matches:
        return json.dumps({"status": "no_results", "hotels": []})
    return json.dumps({
        "status": "ok",
        "checkin": checkin,
        "checkout": checkout,
        "hotels": matches,
    })


@mcp.tool()
def book_hotel(hotel_id: str, guest_name: str, checkin: str, checkout: str) -> str:
    """
    Book a hotel by hotel_id for the given guest and date range.

    Args:
        hotel_id: the hotel identifier returned by search_hotels (e.g. "H101")
        guest_name: full name of the guest
        checkin: check-in date, YYYY-MM-DD
        checkout: check-out date, YYYY-MM-DD

    Returns:
        JSON string with booking confirmation details (confirmation_code,
        hotel details, guest_name, nights, total_price_usd, status).
    """
    hotels = _load_hotels()
    hotel = next((h for h in hotels if h["hotel_id"] == hotel_id), None)
    if not hotel:
        return json.dumps({"status": "error", "message": f"Hotel {hotel_id} not found"})
    if hotel["rooms_available"] <= 0:
        return json.dumps({"status": "error", "message": f"Hotel {hotel_id} has no rooms available"})

    from datetime import date
    y1, m1, d1 = map(int, checkin.split("-"))
    y2, m2, d2 = map(int, checkout.split("-"))
    nights = max((date(y2, m2, d2) - date(y1, m1, d1)).days, 1)

    confirmation = {
        "status": "confirmed",
        "confirmation_code": _gen_confirmation_code(),
        "guest_name": guest_name,
        "hotel_id": hotel["hotel_id"],
        "hotel_name": hotel["name"],
        "city": hotel["city"],
        "checkin": checkin,
        "checkout": checkout,
        "nights": nights,
        "price_per_night_usd": hotel["price_per_night_usd"],
        "total_price_usd": nights * hotel["price_per_night_usd"],
    }
    return json.dumps(confirmation)


if __name__ == "__main__":
    mcp.run(transport="stdio")
