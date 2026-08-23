# MCP Multi-Agent Travel Booking (Flight + Hotel + Email) — with Angular Frontend

A working example of the **Model Context Protocol (MCP)** used to build three
independent agents that collaborate on a trip-booking task, now with a full
**interactive Angular UI** on top.

| Agent / Layer | File | Exposes |
|---|---|---|
| ✈️ **Flight Agent** | `servers/flight_agent.py` | MCP tools: `search_flights`, `book_flight` |
| 🏨 **Hotel Agent** | `servers/hotel_agent.py` | MCP tools: `search_hotels`, `book_hotel` |
| 📧 **Email Agent** | `servers/email_agent.py` | MCP tool: `send_email` |
| 🧠 **CLI Orchestrator** | `orchestrator/coordinator.py` | connects to all three agents and uses Claude to coordinate a fully automatic booking (no UI) |
| 🌉 **API Bridge** | `api/main.py` | FastAPI REST API that also connects to all three MCP agents, so a browser can drive them |
| 🖥️ **Frontend** | `frontend/` | Angular app — interactive UI to pick a route, see live flight/hotel options with fares, and book step by step |

There are now **two ways to run a booking**:

1. **Interactive (new)** — you open the Angular app in your browser, pick
   origin/destination, see real flight options with fares, book one, then see
   real hotel options with fares, book one, and trigger the confirmation
   email yourself. This is the "let me choose" flow.
2. **Automatic (original)** — `orchestrator/coordinator.py` runs from the
   command line and lets Claude pick and book everything end-to-end, emailing
   you the result. This is the "just book it for me" flow. See section 12.

Both flows talk to the exact same three MCP agent servers underneath —
nothing about the agents changed, only how they're driven.

### Architecture

```
Browser (Angular, http://localhost:4200)
        │  HTTP/JSON  (GET/POST /api/...)
        ▼
┌───────────────────────────┐        ┌──────────────────────────────┐
│  api/main.py               │        │  orchestrator/coordinator.py  │
│  FastAPI "bridge" server    │        │  Claude-driven CLI flow       │
│  (http://localhost:8000)    │        │  (optional, run separately)   │
└──────────────┬─────────────┘        └───────────────┬────────────────┘
               │ stdio (subprocess) — MCP protocol      │ stdio (subprocess) — MCP protocol
       ┌───────┴────────┬─────────────────┐             │  (same servers, same tools)
       ▼                ▼                 ▼             ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│ Flight Agent │ │ Hotel Agent  │ │ Email Agent  │  ← shared by both flows
│ (MCP Server) │ │ (MCP Server) │ │ (MCP Server) │
└──────────────┘ └──────────────┘ └──────────────┘
```

Each agent is a **standalone MCP server** (runs over the `stdio` transport),
unaware of whether it's being driven by the FastAPI bridge or the CLI
orchestrator. The **API Bridge** (`api/main.py`) is what makes the browser
UI possible: browsers can't speak MCP's stdio transport directly, so this
small FastAPI service launches the three agents as MCP clients on startup
(exactly like the coordinator does) and exposes plain REST endpoints that
the Angular app calls with normal `HttpClient` requests.

The **agent-to-agent hand-off** now happens explicitly in the UI flow too:
when you book a flight, the Angular app takes the flight's **destination
city** and **arrival date** straight out of the flight confirmation and uses
them to pre-fill the hotel search — so Agent 1's output becomes Agent 2's
input, same idea as the automatic flow, just visible and editable by you.

> This project uses **mock data** (`mock_data/flights.json`,
> `mock_data/hotels.json`, `mock_data/cities.json`) for flight/hotel
> inventory so you can run it immediately with no external booking API keys.
> Swap in a real flight/hotel API later — the MCP tool interfaces (and the
> REST endpoints built on top of them) stay the same.

---

## 1. Prerequisites

- Python **3.10+**
- **Node.js 18+** and **npm** (for the Angular frontend) — check with `node -v` / `npm -v`
- An **Anthropic API key** — required only if you use the automatic CLI
  orchestrator (section 12); the interactive Angular flow (section 6) does
  **not** need Claude/an API key, it calls the agents directly. Get a key at
  https://console.anthropic.com/settings/keys
- An email account you can send from via SMTP (Gmail, Outlook, etc.)

---

## 2. Download the project

Download/unzip the project folder you were given (`mcp-travel-booking/`), or
if you're setting it up from scratch, recreate this folder structure:

```
mcp-travel-booking/
├── README.md
├── requirements.txt          # Python deps: mcp SDK, anthropic, fastapi, uvicorn, dotenv
├── .env.example
├── .gitignore
├── test_agents.py            # no-API-key smoke test for the 3 MCP agents
├── mock_data/
│   ├── flights.json
│   ├── hotels.json
│   └── cities.json           # display names + routes used by the UI
├── servers/
│   ├── flight_agent.py       # MCP server
│   ├── hotel_agent.py        # MCP server
│   └── email_agent.py        # MCP server
├── orchestrator/
│   └── coordinator.py        # CLI: Claude-driven automatic booking flow
├── api/
│   └── main.py                # FastAPI bridge: REST API over the 3 MCP agents
└── frontend/                  # Angular app (interactive booking UI)
    ├── package.json
    ├── angular.json
    ├── proxy.conf.json
    └── src/
        ├── app/
        │   ├── app.component.ts / .html / .css   # multi-step booking UI
        │   ├── app.config.ts
        │   ├── models/booking.models.ts
        │   └── services/booking.service.ts        # calls the FastAPI bridge
        └── environments/
            ├── environment.ts        # apiUrl -> http://localhost:8000/api
            └── environment.prod.ts
```

---

## 3. Install backend dependencies (Python)

```bash
cd mcp-travel-booking

# (recommended) create a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

This installs:
- `mcp==1.9.4` — the official Python MCP SDK (server + client, `FastMCP` API)
- `anthropic` — the Claude API SDK, used only by the CLI orchestrator (section 12)
- `fastapi` + `uvicorn` — the REST bridge (`api/main.py`) used by the Angular app
- `python-dotenv` — loads your `.env` file

---

## 4. Install frontend dependencies (Angular)

```bash
cd frontend
npm install
```

This pulls in Angular 18 (standalone components), `@angular/forms` for the
booking form, and the Angular CLI dev server. No extra UI library is
required — the interactive cards/steps are hand-styled CSS.

---

## 5. Configure your credentials

Copy the example env file and fill in your real values:

```bash
cp .env.example .env
```

Edit `.env`:

```ini
# Only needed if you run the automatic CLI orchestrator (section 12).
# The interactive Angular app + API bridge do NOT need this.
ANTHROPIC_API_KEY=sk-ant-...your key...

SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASSWORD=your_16_char_app_password

TRAVELER_NAME=John Doe
ORIGIN=DEL
DESTINATION=BOM
TRAVEL_DATE=2026-09-10
NIGHTS=3
RECIPIENT_EMAIL=you@example.com   # used by the CLI orchestrator's default request
```

### Getting a Gmail App Password (most common setup)
Gmail blocks plain-password SMTP logins. You need an **App Password**:
1. Turn on 2-Step Verification on your Google account: https://myaccount.google.com/signinoptions/two-step-verification
2. Go to https://myaccount.google.com/apppasswords
3. Create an app password (choose "Mail" / "Other") and copy the 16-character code
4. Paste it into `SMTP_PASSWORD` in `.env` (not your normal Gmail password)

Using Outlook/Office365 instead? Set `SMTP_HOST=smtp.office365.com`, `SMTP_PORT=587`,
and use your normal account credentials (or an app password if MFA is enabled).

The `api/` and `servers/` folders read `.env` from the project root
automatically (`load_dotenv()`), so keep `.env` at `mcp-travel-booking/.env`,
not inside `frontend/` or `api/`.

---

## 6. Run the interactive app (Angular + API bridge)

This is the main flow you asked for: pick a route, see live flights with
fares, book one, see live hotels with fares, book one, then send yourself
the confirmation email — all from the browser.

You need **two terminals** running at the same time (the API bridge, and
the Angular dev server), from the project root:

**Terminal 1 — start the API bridge** (this also launches the three MCP
agents as subprocesses and keeps them connected):

```bash
source .venv/bin/activate          # if not already active
uvicorn api.main:app --reload --port 8000
#or run below command the above one is giving error
python run.py
```

You should see:
```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```

Verify it's alive: open http://localhost:8000/api/health — you should see
`{"status":"ok","agents_connected":["flight","hotel","email"]}`.

**Terminal 2 — start the Angular app:**

```bash
cd frontend
npm start
```

This runs `ng serve` with a dev proxy (`proxy.conf.json`) that forwards
`/api/*` calls to `http://localhost:8000`, avoiding CORS entirely in dev.
Wait for:
```
Local:   http://localhost:4200/
```

Then open **http://localhost:4200** in your browser.

### Walking through the UI

1. **Search** — pick an origin city, then a destination (only real routes
   from the mock data are offered), a travel date, how many nights you want
   to stay, your name, and your email. Click **Search Flights**.
2. **Flight** — a card appears for each matching flight with the airline,
   flight number, departure/arrival times, seats left, and fare. Click a
   card to select it (it highlights), then **Book this flight**.
3. **Hotel** — once the flight is booked, the app automatically searches
   hotels in the flight's destination city, using the flight's arrival date
   as check-in (this is the agent-to-agent hand-off — see section 9). Each
   hotel card shows name, star rating, amenities, and price per night.
   Adjust check-in/nights and re-search if you like, then pick a hotel and
   **Book this hotel**.
4. **Confirm & Email** — see a summary of both bookings (confirmation
   codes, dates, fares) and the total trip cost. Click **Send Confirmation
   Email** to have the Email Agent send a full HTML confirmation to the
   address you entered in step 1.

Only the exact routes/dates present in `mock_data/flights.json` will return
results (`DEL→BOM` on `2026-09-10`, `JFK→LAX` on `2026-09-15`) — the
dropdowns only ever offer valid combinations, so you can't pick an invalid
one. Add more entries to `mock_data/flights.json` / `hotels.json` to expand
what's bookable (see section 10).

### Building for production

```bash
cd frontend
npm run build
```

Output goes to `frontend/dist/frontend/browser`. Serve those static files
with any web server, and either reverse-proxy `/api` to the FastAPI bridge
or update `src/environments/environment.prod.ts` with the bridge's real URL.

---

## 7. (Optional) Sanity-check the agents directly

Before involving Claude, you can verify the three MCP servers start up and
respond correctly by running the included smoke test:

```bash
python test_agents.py
```

Expected output: it lists each agent's tools, books a sample flight and
hotel using the mock data, and attempts a test email (it will show an SMTP
error until you've configured `.env` correctly — that's expected).

---

## 8. Run the automatic CLI orchestrator (Claude-driven, optional)

If you'd rather have Claude pick and book everything for you with no UI
(the original flow), you can still do that — it uses the exact same three
MCP agents:

```bash
python orchestrator/coordinator.py
```

By default it books a trip using the values from your `.env`
(`ORIGIN` → `DESTINATION` on `TRAVEL_DATE`, staying `NIGHTS` nights, emailing
`RECIPIENT_EMAIL`). You'll see logs like:

```
[orchestrator] Connected to 'flight' agent (flight_agent.py)
[orchestrator] Connected to 'hotel' agent (hotel_agent.py)
[orchestrator] Connected to 'email' agent (email_agent.py)
[orchestrator] 5 tools available across all agents

[orchestrator] Calling flight__search_flights with {'origin': 'DEL', 'destination': 'BOM', 'date': '2026-09-10'}
[orchestrator] Result: {"status": "ok", "flights": [...]}

[orchestrator] Calling flight__book_flight with {'flight_id': '6E345', 'passenger_name': 'John Doe'}
[orchestrator] Result: {"status": "confirmed", "confirmation_code": "FL-XXXXXX", ...}

[orchestrator] Calling hotel__search_hotels with {'city': 'BOM', 'checkin': '2026-09-10', 'checkout': '2026-09-13'}
[orchestrator] Calling hotel__book_hotel with {...}
[orchestrator] Calling email__send_email with {...}

=== Final summary from orchestrator ===
Booked flight 6E345 (IndiGo, DEL → BOM)... Booked The Orchid Hotel for 3 nights...
Confirmation email sent to you@example.com.
```

Check your inbox — you'll receive an HTML email with both confirmation
codes, dates, prices, and the total trip cost.

### Running with a custom request
You can also pass a free-form request as command-line arguments, and Claude
will figure out the right tool calls:

```bash
python orchestrator/coordinator.py "Book a flight from JFK to LAX on 2026-09-15 for Jane Smith, 2 nights at a hotel in LAX, and email the confirmation to jane@example.com"
```

---

## 9. How the "agent-to-agent" communication works

MCP itself defines the **client ↔ server** protocol (tool discovery + tool
calls over JSON-RPC, here via stdio). It does not define agent-to-agent
messaging directly — instead, the standard pattern (used here) is:

- Each specialist (flight, hotel, email) is its own **MCP server**, isolated
  and independently runnable/testable.
- A single **orchestrating client** connects to *all* of them at once and
  merges their tools into one list. There are two such clients in this
  project, both hitting the same agents:
  - `orchestrator/coordinator.py` gives the combined tool list to **Claude**,
    which decides the sequence and what to pass between agents.
  - `api/main.py` gives the combined tool list to the **Angular app** via
    REST endpoints; here *you* decide the sequence by clicking through the
    UI, but the hand-off is the same: `app.component.ts`'s
    `confirmFlightBooking()` takes the destination and arrival date straight
    out of the Flight Agent's confirmation JSON and uses them to call the
    Hotel Agent's `search_hotels`.
- Either way, the output of one agent (flight confirmation) becomes the
  input to the next agent's tool call (hotel search), and both bookings are
  finally handed to the Email Agent as one combined confirmation — that
  hand-off of state between independent agents is the "agent-to-agent"
  collaboration.

You can extend this pattern to more agents (car rental, activities, etc.) by
writing another `FastMCP` server and adding it to the `SERVERS` dict in
both `orchestrator/coordinator.py` and `api/main.py` — plus a corresponding
REST endpoint and UI step if you want it in the Angular app too.

---

## 10. Swapping mock data for real APIs

- `servers/flight_agent.py` and `servers/hotel_agent.py` currently read from
  `mock_data/*.json`. Replace `_load_flights()` / `_load_hotels()` with real
  API calls (e.g. Amadeus, Skyscanner, Booking.com affiliate APIs) — the
  `@mcp.tool()` function signatures and return format can stay the same, so
  neither the orchestrator nor the API bridge nor the Angular app needs any
  changes.
- `mock_data/cities.json` only supplies display names for the UI's dropdowns
  and is derived from whatever routes exist in `flights.json` — add new
  city codes/names there when you add new routes.
- `servers/email_agent.py` uses SMTP directly; swap in SendGrid/SES/Postmark
  if you prefer a transactional email provider.

---

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'mcp.server.fastmcp'` | You have a newer/incompatible `mcp` package installed. Run `pip install "mcp==1.9.4" --force-reinstall` |
| `send_email` / "Failed to send email" in the UI | `.env` isn't set up, or `SMTP_USER`/`SMTP_PASSWORD` are wrong. Make sure `.env` is at the project root (see section 5) |
| Gmail: `535, b'5.7.8 Username and Password not accepted'` | You're using your normal password — generate an **App Password** instead (see step 5) |
| Angular app shows "Could not reach the booking API" | The FastAPI bridge (`uvicorn api.main:app`) isn't running, or isn't on port 8000. Check http://localhost:8000/api/health |
| CORS error in the browser console | Only relevant if you're not using `npm start` (which proxies `/api`). If you serve the Angular build separately, either reverse-proxy `/api` to port 8000, or add your frontend's origin to `allow_origins` in `api/main.py` |
| Dropdowns are empty / "Select origin city" won't populate | `/api/cities` failed — check the FastAPI bridge is running and reachable, and check the browser console for the actual HTTP error |
| `anthropic.AuthenticationError` (CLI orchestrator only) | Check `ANTHROPIC_API_KEY` in `.env` is correct and has no extra spaces |
| No flights/hotels found | The mock data only covers a few fixed routes/dates/cities (`DEL→BOM` on `2026-09-10`, `JFK→LAX` on `2026-09-15`) — the UI's dropdowns already restrict you to valid combinations; add more entries to `mock_data/flights.json`/`hotels.json` to expand this |
| `npm install` or `npm start` fails | Confirm Node 18+ (`node -v`); delete `frontend/node_modules` and `frontend/package-lock.json` and re-run `npm install` |

---

## 12. Project files reference

- **`servers/flight_agent.py`** — FastMCP server; `search_flights(origin, destination, date)`, `book_flight(flight_id, passenger_name)`
- **`servers/hotel_agent.py`** — FastMCP server; `search_hotels(city, checkin, checkout)`, `book_hotel(hotel_id, guest_name, checkin, checkout)`
- **`servers/email_agent.py`** — FastMCP server; `send_email(to_email, subject, body)` via SMTP
- **`orchestrator/coordinator.py`** — CLI: MCP client that spawns all three servers, merges tools, and runs a Claude tool-use loop that performs the agent-to-agent booking flow automatically
- **`api/main.py`** — FastAPI bridge: MCP client that spawns all three servers on startup and exposes REST endpoints (`/api/cities`, `/api/flights`, `/api/flights/book`, `/api/hotels`, `/api/hotels/book`, `/api/email/send-confirmation`) for the Angular app
- **`frontend/src/app/app.component.ts/.html/.css`** — the 4-step interactive booking UI (Search → Flight → Hotel → Confirm & Email)
- **`frontend/src/app/services/booking.service.ts`** — Angular service wrapping all calls to the API bridge
- **`frontend/src/app/models/booking.models.ts`** — TypeScript interfaces matching the API's JSON shapes
- **`test_agents.py`** — direct MCP client test of all three agents' tools (no Claude/API key required)
- **`mock_data/flights.json`, `mock_data/hotels.json`, `mock_data/cities.json`** — sample inventory and display names
- **`.env.example`** — template for your credentials (copy to `.env`)
- **`requirements.txt`** — pinned Python dependencies (backend + API bridge)
- **`frontend/package.json`** — Angular/npm dependencies
