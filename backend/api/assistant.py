"""
AI Assistant API route.
POST /api/assistant — multi-turn conversation with tool calling.

LLM flow:
1. User message arrives
2. LLM decides which tool(s) to call
3. We execute each tool against the backend StateManager
4. Tool results are fed back to the LLM
5. LLM generates a natural-language reply based on REAL backend data
6. LLM never fabricates prices or occupancy numbers
"""
import json
import logging
from fastapi import APIRouter, HTTPException
from backend.schemas.models import AssistantRequest, AssistantResponse
from backend.services.llm.factory import get_llm
from backend.services.llm.base import Message
from backend.services.llm.tools import PARKING_TOOLS
from backend.services.state_manager import state_manager
from backend.recommendation.engine import LotCandidate, rank, recommend
from backend.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["assistant"])

SYSTEM_PROMPT = """You are SmartPark Assistant, an AI that helps users find parking.

RULES — you MUST follow these:
1. All parking data (prices, occupancy, distances, recommendations) comes from tool calls ONLY.
2. Never invent or estimate prices or occupancy numbers.
3. If a tool returns no data, say data is unavailable — do not guess.
4. Explain results in clear, friendly language.
5. When asked why a price is high/low, use the 'explain_price' tool first.
6. Always call a tool before making any claim about a specific lot.
7. Format prices as dollars with 2 decimal places (e.g. $11.20).
8. Format distances in metres for < 1km, kilometres otherwise.

You have access to: get_lot_status, get_nearby_lots, recommend_parking,
compare_lots, get_current_price, explain_price, find_cheapest_parking,
find_closest_parking.
"""


def _execute_tool(name: str, args: dict, user_lat=None, user_lon=None, radius_km=5.0) -> dict:
    """Execute a tool call against the backend and return structured results."""
    snaps = state_manager.get_all()

    if name == "get_lot_status":
        snap = state_manager.get_lot(args["lot_id"])
        return snap.to_dict() if snap else {"error": f"Lot '{args['lot_id']}' not found"}

    elif name == "get_current_price":
        snap = state_manager.get_lot(args["lot_id"])
        if not snap:
            return {"error": f"Lot '{args['lot_id']}' not found"}
        return {
            "lot_id":       snap.lot_id,
            "model1_price": snap.model1_price,
            "model2_price": snap.model2_price,
            "model3_price": snap.model3_price,
            "final_price":  snap.final_price,
        }

    elif name == "explain_price":
        exp = state_manager.get_pricing_explanation(args["lot_id"])
        return exp or {"error": f"Lot '{args['lot_id']}' not found"}

    elif name in ("get_nearby_lots", "find_cheapest_parking", "find_closest_parking"):
        lat = float(args.get("latitude", user_lat or 0))
        lon = float(args.get("longitude", user_lon or 0))
        r   = float(args.get("radius_km", radius_km))
        mode = "cheapest" if name == "find_cheapest_parking" else \
               "closest"  if name == "find_closest_parking"  else "best_value"
        candidates = [
            LotCandidate(
                lot_id=s.lot_id, latitude=s.latitude, longitude=s.longitude,
                capacity=s.capacity, occupancy=s.occupancy,
                occupancy_rate=s.occupancy_rate, queue_length=s.queue_length,
                final_price=s.final_price, model1_price=s.model1_price,
                model2_price=s.model2_price, reroute_to=s.reroute_to,
            ) for s in snaps
        ]
        ranked = rank(candidates, lat, lon, mode, r)
        return {
            "mode": mode,
            "lots": [
                {
                    "rank":          r.rank,
                    "lot_id":        r.lot_id,
                    "distance_m":    r.distance_m,
                    "final_price":   r.final_price,
                    "occupancy_rate":r.occupancy_rate,
                    "queue_length":  r.queue_length,
                    "reason_codes":  r.reason_codes,
                    "score":         r.score,
                }
                for r in ranked[:5]
            ],
        }

    elif name == "recommend_parking":
        lat  = float(args.get("latitude", user_lat or 0))
        lon  = float(args.get("longitude", user_lon or 0))
        mode = args.get("mode", "best_value")
        r    = float(args.get("radius_km", radius_km))
        candidates = [
            LotCandidate(
                lot_id=s.lot_id, latitude=s.latitude, longitude=s.longitude,
                capacity=s.capacity, occupancy=s.occupancy,
                occupancy_rate=s.occupancy_rate, queue_length=s.queue_length,
                final_price=s.final_price, model1_price=s.model1_price,
                model2_price=s.model2_price, reroute_to=s.reroute_to,
            ) for s in snaps
        ]
        best = recommend(candidates, lat, lon, mode, r)
        if not best:
            return {"error": "No eligible lots found within radius"}
        return {
            "recommended_lot":  best.lot_id,
            "rank":             1,
            "distance_m":       best.distance_m,
            "final_price":      best.final_price,
            "occupancy_rate":   best.occupancy_rate,
            "queue_length":     best.queue_length,
            "availability_pct": best.availability_pct,
            "reason_codes":     best.reason_codes,
            "score":            best.score,
            "score_breakdown":  best.score_breakdown,
        }

    elif name == "compare_lots":
        results = []
        for lid in args.get("lot_ids", []):
            snap = state_manager.get_lot(lid)
            if snap:
                results.append(snap.to_dict())
        return {"lots": results}

    else:
        return {"error": f"Unknown tool '{name}'"}


@router.post("/api/assistant", response_model=AssistantResponse)
def chat_with_assistant(req: AssistantRequest):
    """
    Multi-turn AI assistant with tool calling.
    LLM selects tools; tools execute against real backend state.
    """
    if not settings.LLM_API_KEY:
        raise HTTPException(503, "LLM_API_KEY not configured. Set it in .env.")

    if not state_manager.is_ready():
        raise HTTPException(503, "Parking state not yet initialised.")

    try:
        llm = get_llm()
    except (ImportError, ValueError) as e:
        raise HTTPException(503, str(e))

    # Build message history
    messages = [Message(role="system", content=SYSTEM_PROMPT)]
    for m in req.messages:
        messages.append(Message(role=m.role, content=m.content))

    tool_call_log = []
    MAX_TOOL_ROUNDS = 4   # prevent infinite tool loops

    for _ in range(MAX_TOOL_ROUNDS):
        response = llm.chat(messages, tools=PARKING_TOOLS)

        if not response.tool_calls:
            # LLM has a final text answer
            return AssistantResponse(
                reply      = response.content,
                tool_calls = tool_call_log,
                provider   = llm.provider_name,
                model      = llm.model_name,
            )

        # Execute tool calls and feed results back
        messages.append(Message(role="assistant", content=response.content or ""))
        for tc in response.tool_calls:
            result = _execute_tool(
                tc.name, tc.arguments,
                user_lat  = req.user_lat,
                user_lon  = req.user_lon,
                radius_km = req.radius_km,
            )
            tool_call_log.append({"tool": tc.name, "args": tc.arguments, "result": result})
            messages.append(Message(
                role    = "tool",
                content = json.dumps(result, default=str),
            ))

    # If we exhausted tool rounds, return whatever the LLM last said
    final = llm.chat(messages)
    return AssistantResponse(
        reply      = final.content or "I couldn't complete the request. Please try again.",
        tool_calls = tool_call_log,
        provider   = llm.provider_name,
        model      = llm.model_name,
    )
