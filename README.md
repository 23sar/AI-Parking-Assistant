# AI-Powered Smart Parking Assistant with Dynamic Pricing

A capstone project implementing dynamic pricing for 14 urban parking lots,
extended into a full-stack AI assistant with real-time streaming.

---

## Architecture

```
dataset.csv
    |
Pathway replay_csv (background thread)
    |
StateManager  <-- thread-safe, in-memory
    |
    +---> REST API  (FastAPI)
    |         |
    +---> WebSocket (real push on each Pathway emit, no fake heartbeat)
    |
    +---> MySQL  (parking_lots, parking_states, pricing_history, rerouting_events)

FastAPI
    |
    +---> /api/parking/*         Lot status
    +---> /api/pricing/*         All 3 model prices + explain breakdown
    +---> /api/recommendation    Scoring-based ranked lot list
    +---> /api/assistant         LLM chat with tool calling

LLM Layer (provider-agnostic)
    |
    LLMAdapter interface
    |
    +---> Gemini        (LLM_PROVIDER=gemini)
    +---> Groq          (LLM_PROVIDER=groq)
    +---> OpenRouter    (LLM_PROVIDER=openrouter)

React Frontend
    |
    +---> Left sidebar:   RecommendationPanel + ParkingCard list
    +---> Centre:         Leaflet map with live price markers
    +---> Right sidebar:  AI Assistant chat panel
```

---

## Pricing Models

All prices are bounded to **[$5, $20]**.

### Model 1 — Baseline Linear (Stateless)
```
Price = BASE_PRICE + ALPHA * OccupancyRate
      = $10 + $5 * OccupancyRate
```

### Model 2 — Demand-Based
```
Demand = 0.6*OccRate + 0.1*Queue - 0.05*Traffic + 0.3*SpecialDay + 0.1*VehicleWeight
Price  = BASE_PRICE * (1 + 0.5 * NormalizedDemand_centered)
```

### Model 3 — Competitive (geo-proximity aware)
Builds on Model 2. Finds all lots within 2 km via Haversine distance.
- **Rerouting**: If occupancy >= 90%, scores nearby lots using:
  `Score = 0.5*(1-occ) + 0.3*(1-price/MAX) + 0.2*(1-dist/radius)`
  Hard rule: never recommend a completely full lot (occ >= 100%).
- **Competitive adjustment**: Raises/lowers price based on average competitor price.

Note: `BHMMBMMBX01` has geographically anomalous coordinates (lat=20.0, lon=78.0)
and lies outside the 2 km radius of all other lots. Model 3 = Model 2 for this lot.

---

## Recommendation Engine

**Separate from the pricing models.** Takes Model 3 prices as inputs.

Modes: `cheapest` | `closest` | `best_value` | `most_available`

Best value score:
```
Score = 0.35 * price_score
      + 0.30 * availability_score
      + 0.25 * distance_score
      + 0.10 * queue_score
```

Returns `reason_codes` (e.g. `low_occupancy`, `competitive_price`, `no_queue`)
for the LLM to explain to the user in natural language.

---

## LLM Assistant

**The LLM only explains data — it never determines prices.**

Flow:
1. User sends a message
2. LLM decides which tool(s) to call
3. Tools execute against `StateManager` (real backend data)
4. Tool results are fed back to LLM
5. LLM generates a natural-language response

Available tools:
`get_lot_status`, `get_nearby_lots`, `recommend_parking`, `compare_lots`,
`get_current_price`, `explain_price`, `find_cheapest_parking`, `find_closest_parking`

---

## Project Structure

```
project/one/
├── Dynamic_Pricing_Parking.ipynb   <- fixed capstone notebook (7 bugs corrected)
├── dataset.csv                     <- 18,368 rows, 14 lots, 73 days
├── results/
│   ├── model1_prices.csv
│   ├── model2_prices.csv
│   └── model3_prices.csv           <- NEW (saved by patched notebook)
├── backend/
│   ├── main.py                     <- FastAPI + WebSocket + lifespan
│   ├── config/
│   │   └── settings.py             <- ALL constants, env vars, weights
│   ├── pricing/
│   │   ├── model1.py               <- Baseline linear
│   │   ├── model2.py               <- Demand-based
│   │   ├── model3.py               <- Competitive + scoring reroute
│   │   └── engine.py               <- Unified entry point
│   ├── recommendation/
│   │   └── engine.py               <- Separate from pricing; 4 modes + scoring
│   ├── services/
│   │   ├── state_manager.py        <- Thread-safe state store + WS broadcast
│   │   └── llm/
│   │       ├── base.py             <- Abstract adapter interface
│   │       ├── gemini_adapter.py
│   │       ├── groq_adapter.py
│   │       ├── openrouter_adapter.py
│   │       ├── factory.py          <- get_llm() returns the right adapter
│   │       └── tools.py            <- OpenAI-compatible tool schemas
│   ├── api/
│   │   ├── parking.py
│   │   ├── pricing.py
│   │   ├── recommendation.py
│   │   └── assistant.py
│   ├── streaming/
│   │   └── pathway_runner.py       <- Pathway in background thread; pandas fallback
│   ├── database/
│   │   ├── connection.py           <- SQLAlchemy + MySQL
│   │   ├── models.py               <- ORM: parking_lots, parking_states, pricing_history, rerouting_events
│   │   └── repositories.py        <- (data access layer, next phase)
│   └── schemas/
│       └── models.py               <- Pydantic response schemas
└── frontend/
    ├── index.html
    ├── vite.config.js              <- proxy to :8000
    ├── package.json
    └── src/
        ├── App.jsx                 <- 3-column layout
        ├── index.css               <- dark glassmorphism design system
        ├── components/
        │   ├── Map.jsx             <- Leaflet dark map, price-coloured markers
        │   ├── ParkingCard.jsx     <- lot card with occ bar + reason tags
        │   ├── RecommendationPanel.jsx  <- mode selector + best-lot card
        │   └── AIAssistant.jsx     <- chat panel + quick prompts
        ├── hooks/
        │   ├── useParkingData.js   <- REST fetch + WebSocket merge
        │   └── useWebSocket.js     <- auto-reconnect WS client
        └── services/
            └── api.js              <- all fetch() calls centralised
```

---

## Setup

### 1. Copy and fill in environment variables
```bash
cp backend/.env.example backend/.env
# Edit backend/.env:
#   LLM_PROVIDER=gemini          # or groq / openrouter
#   LLM_API_KEY=your_key_here
#   DB_PASSWORD=your_mysql_password
```

### 2. Install backend dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 3. Create MySQL database
```sql
CREATE DATABASE smartparking CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

### 4. Start the backend
```bash
# From project root (project/one/)
python -m uvicorn backend.main:app --reload --port 8000
```

The Pathway streaming simulation starts automatically on launch.
If Pathway is not installed, the app falls back to a pandas-based simulation.

### 5. Start the frontend
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:5173
```

### 6. Open the app
Navigate to `http://localhost:5173`

---

## Notebook Fixes (Phase 1 Audit)

7 bugs were corrected in `Dynamic_Pricing_Parking.ipynb`:

| # | Bug | Fix |
|---|-----|-----|
| 1 | OccupancyRate could exceed 1.0 (241 rows) | Clamped to `clip(0, 1)` in cell 8 |
| 2 | Model 1 docstring said iterative formula, code was stateless | Corrected to match actual stateless implementation |
| 3 | Price bounds inconsistent ($20 in code, $25 in markdown) | Standardised to [$5, $20] everywhere |
| 4 | Model 3 rerouted to *nearest* lot regardless of suitability | Replaced with availability+price+distance scoring |
| 5 | Rerouting never passed competitor occupancy | `competitor_occ` dict now passed to `model3_price` |
| 6 | Model 3 results never saved to disk | Saves `results/model3_prices.csv` |
| 7 | README claimed "real-time" for daily tumbling windows | Added honest streaming-resolution note |

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET  | `/api/parking/lots` | All 14 lots (current state + prices) |
| GET  | `/api/parking/lots/{id}` | Single lot |
| GET  | `/api/pricing/{id}` | M1/M2/M3 prices |
| GET  | `/api/pricing/{id}/explain` | Full demand breakdown |
| POST | `/api/recommendation` | Ranked lots by mode |
| POST | `/api/compare` | Side-by-side lot comparison |
| POST | `/api/assistant` | AI chat with tool calling |
| WS   | `/ws/parking` | Real-time state push |
| GET  | `/health` | Backend health check |
