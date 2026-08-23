"""
API Bridge (FastAPI)
=====================
A browser can't speak MCP's stdio transport directly, so this small FastAPI
service sits between the Angular frontend and the three MCP agents. It is
itself an MCP **client**: on startup it launches the Flight, Hotel and Email
agents exactly like `orchestrator/coordinator.py` does, keeps those
connections open for the lifetime of the app, and exposes plain REST/JSON
endpoints that call the agents' MCP tools under the hood.

This preserves the existing architecture (three independent MCP agent
servers) while giving the Angular UI something it can call with a normal
HTTP request.

Run with:
    uvicorn api.main:app --reload --port 8000
(from the project root, with the virtualenv from requirements.txt active)

Endpoints:
    GET  /api/health
    GET  /api/cities
    GET  /api/flights?origin=DEL&destination=BOM&date=2026-09-10
    POST /api/flights/book                 {flight_id, passenger_name}
    GET  /api/hotels?city=BOM&checkin=2026-09-10&checkout=2026-09-13
    POST /api/hotels/book                  {hotel_id, guest_name, checkin, checkout}
    POST /api/email/send-confirmation      {to_email, flight, hotel}
"""

import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
SERVERS = {
    "flight": ROOT / "servers" / "flight_agent.py",
    "hotel": ROOT / "servers" / "hotel_agent.py",
    "email": ROOT / "servers" / "email_agent.py",
}
CITIES_FILE = ROOT / "mock_data" / "cities.json"
FLIGHTS_FILE = ROOT / "mock_data" / "flights.json"


class AgentHub:
    """Holds live MCP client sessions to all three agents for the app's lifetime."""

    def __init__(self):
        self.sessions: dict[str, ClientSession] = {}
        self.exit_stack = AsyncExitStack()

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

    async def call(self, agent: str, tool: str, arguments: dict) -> dict:
        session = self.sessions[agent]
        result = await session.call_tool(tool, arguments)
        text_parts = [c.text for c in result.content if hasattr(c, "text")]
        raw = "\n".join(text_parts)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"status": "error", "message": raw}

    async def close(self):
        await self.exit_stack.aclose()


hub = AgentHub()
app = FastAPI(title="MCP Travel Booking API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:4200"],  # Angular dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await hub.connect_all()


@app.on_event("shutdown")
async def shutdown():
    await hub.close()


# --------------------------------------------------------------------------
# Reference data
# --------------------------------------------------------------------------

@app.get("/api/health")
async def health():
    return {"status": "ok", "agents_connected": list(hub.sessions.keys())}


@app.get("/api/cities")
async def get_cities():
    """Returns available cities and the origin->destination routes that
    exist in the mock flight data, so the UI can populate dropdowns with
    only valid combinations."""
    with open(CITIES_FILE) as f:
        names = json.load(f)
    with open(FLIGHTS_FILE) as f:
        flights = json.load(f)

    routes: dict[str, set] = {}
    dates: dict[str, set] = {}
    for f_ in flights:
        routes.setdefault(f_["origin"], set()).add(f_["destination"])
        dates.setdefault(f"{f_['origin']}-{f_['destination']}", set()).add(f_["date"])

    return {
        "cities": [{"code": code, "name": name} for code, name in names.items()],
        "routes": {origin: sorted(list(dests)) for origin, dests in routes.items()},
        "available_dates": {route: sorted(list(ds)) for route, ds in dates.items()},
    }


# --------------------------------------------------------------------------
# Flight endpoints
# --------------------------------------------------------------------------

@app.get("/api/flights")
async def search_flights(origin: str, destination: str, date: str):
    result = await hub.call("flight", "search_flights", {
        "origin": origin, "destination": destination, "date": date,
    })
    return result


class BookFlightRequest(BaseModel):
    flight_id: str
    passenger_name: str


@app.post("/api/flights/book")
async def book_flight(req: BookFlightRequest):
    result = await hub.call("flight", "book_flight", req.model_dump())
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Booking failed"))
    return result


# --------------------------------------------------------------------------
# Hotel endpoints
# --------------------------------------------------------------------------

@app.get("/api/hotels")
async def search_hotels(city: str, checkin: str, checkout: str):
    result = await hub.call("hotel", "search_hotels", {
        "city": city, "checkin": checkin, "checkout": checkout,
    })
    return result


class BookHotelRequest(BaseModel):
    hotel_id: str
    guest_name: str
    checkin: str
    checkout: str


@app.post("/api/hotels/book")
async def book_hotel(req: BookHotelRequest):
    result = await hub.call("hotel", "book_hotel", req.model_dump())
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Booking failed"))
    return result


# --------------------------------------------------------------------------
# Email endpoint - agent-to-agent hand-off: flight + hotel confirmations
# collected by the frontend are combined here into one confirmation email
# --------------------------------------------------------------------------

class SendConfirmationRequest(BaseModel):
    to_email: str
    flight: dict[str, Any]
    hotel: dict[str, Any]
    traveler_name: Optional[str] = None


def _build_confirmation_html(flight: dict, hotel: dict, traveler_name: str) -> str:
    total = flight.get("price_usd", 0) + hotel.get("total_price_usd", 0)
    return f"""
    <html><body style="font-family: Arial, sans-serif; color:#222;">
      <h2 style="color:#2b5fa4;">Trip Confirmation for {traveler_name}</h2>

      <h3>✈️ Flight</h3>
      <table cellpadding="6" style="border-collapse:collapse;">
        <tr><td><b>Confirmation Code</b></td><td>{flight.get('confirmation_code')}</td></tr>
        <tr><td><b>Airline</b></td><td>{flight.get('airline')}</td></tr>
        <tr><td><b>Route</b></td><td>{flight.get('origin')} &rarr; {flight.get('destination')}</td></tr>
        <tr><td><b>Date</b></td><td>{flight.get('date')}</td></tr>
        <tr><td><b>Departure</b></td><td>{flight.get('departure_time')}</td></tr>
        <tr><td><b>Arrival</b></td><td>{flight.get('arrival_time')}</td></tr>
        <tr><td><b>Fare</b></td><td>${flight.get('price_usd')}</td></tr>
      </table>

      <h3>🏨 Hotel</h3>
      <table cellpadding="6" style="border-collapse:collapse;">
        <tr><td><b>Confirmation Code</b></td><td>{hotel.get('confirmation_code')}</td></tr>
        <tr><td><b>Hotel</b></td><td>{hotel.get('hotel_name')}</td></tr>
        <tr><td><b>City</b></td><td>{hotel.get('city')}</td></tr>
        <tr><td><b>Check-in</b></td><td>{hotel.get('checkin')}</td></tr>
        <tr><td><b>Check-out</b></td><td>{hotel.get('checkout')}</td></tr>
        <tr><td><b>Nights</b></td><td>{hotel.get('nights')}</td></tr>
        <tr><td><b>Rate / night</b></td><td>${hotel.get('price_per_night_usd')}</td></tr>
        <tr><td><b>Hotel Total</b></td><td>${hotel.get('total_price_usd')}</td></tr>
      </table>

      <h3>Total Trip Cost: ${total}</h3>
      <p style="color:#666;">Booked via the MCP Travel Booking demo app.</p>
    </body></html>
    """


@app.post("/api/email/send-confirmation")
async def send_confirmation(req: SendConfirmationRequest):
    traveler_name = req.traveler_name or req.flight.get("passenger_name") or "Traveler"
    html = _build_confirmation_html(req.flight, req.hotel, traveler_name)
    result = await hub.call("email", "send_email", {
        "to_email": req.to_email,
        "subject": f"Your Trip Confirmation - {req.flight.get('origin')} to {req.flight.get('destination')}",
        "body": html,
    })
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Email failed"))
    return result
