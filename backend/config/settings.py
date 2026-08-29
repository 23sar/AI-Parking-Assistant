"""
Central configuration for the Smart Parking Assistant.
All environment variables, pricing constants, and feature weights live here.
"""
import os
from dataclasses import dataclass, field
from typing import Literal


# ─── LLM Provider ────────────────────────────────────────────────────────────

LLM_PROVIDER: Literal["gemini", "groq", "openrouter"] = os.getenv("LLM_PROVIDER", "gemini")
LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
LLM_MODEL: str = os.getenv("LLM_MODEL", "")          # override default model per provider
LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "1024"))
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))

# Per-provider default models (used when LLM_MODEL is not set)
LLM_DEFAULT_MODELS = {
    "gemini":      "gemini-2.0-flash",
    "groq":        "llama-3.3-70b-versatile",
    "openrouter":  "google/gemini-2.0-flash-001",
}


# ─── Database ─────────────────────────────────────────────────────────────────

DB_HOST: str     = os.getenv("DB_HOST", "localhost")
DB_PORT: int     = int(os.getenv("DB_PORT", "3306"))
DB_NAME: str     = os.getenv("DB_NAME", "smartparking")
DB_USER: str     = os.getenv("DB_USER", "root")
DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")

DATABASE_URL: str = os.getenv(
    "DATABASE_URL",
    f"mysql+mysqlconnector://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# ─── Pricing Constants ────────────────────────────────────────────────────────

BASE_PRICE: float = 10.0       # Starting price for all models ($)
PRICE_MIN:  float = 5.0        # Hard lower bound ($)
PRICE_MAX:  float = 20.0       # Hard upper bound ($)

# Model 1 — Baseline Linear
M1_ALPHA: float = 5.0          # Price increment at 100% occupancy

# Model 2 — Demand-Based
M2_ALPHA_D: float = 0.6        # Occupancy rate weight
M2_BETA_D:  float = 0.1        # Queue length weight
M2_GAMMA_D: float = 0.05       # Traffic level weight (negative)
M2_DELTA_D: float = 0.3        # Special day weight
M2_EPS_D:   float = 0.1        # Vehicle type weight
M2_LAMBDA:  float = 0.5        # Demand-to-price sensitivity
M2_DEMAND_MIN: float = -0.5    # Normalisation lower bound
M2_DEMAND_MAX: float =  1.5    # Normalisation upper bound

# Model 3 — Competitive
M3_PROXIMITY_RADIUS_KM: float  = 2.0    # Competitor search radius
M3_REROUTE_OCC_THRESHOLD: float = 0.90  # Occupancy level that triggers reroute check
M3_REROUTE_W_AVAIL: float = 0.5         # Availability weight in reroute score
M3_REROUTE_W_PRICE: float = 0.3         # Price weight in reroute score
M3_REROUTE_W_DIST:  float = 0.2         # Distance weight in reroute score

# Feature encoding
VEHICLE_WEIGHTS: dict = {"bike": 0.5, "cycle": 0.5, "car": 1.0, "truck": 1.5}
TRAFFIC_LEVELS:  dict = {"low": 0, "average": 1, "high": 2}

# ─── Recommendation Engine ────────────────────────────────────────────────────

REC_W_PRICE:    float = 0.35   # Weight: price affordability
REC_W_AVAIL:    float = 0.30   # Weight: availability (1 - occ_rate)
REC_W_DIST:     float = 0.25   # Weight: proximity
REC_W_QUEUE:    float = 0.10   # Weight: short queue
REC_MAX_RADIUS_KM: float = float(os.getenv("REC_MAX_RADIUS_KM", "5.0"))

# ─── Data paths ───────────────────────────────────────────────────────────────

def _find_dataset() -> str:
    """
    Auto-discover dataset.csv.
    Search order:
      1. DATA_DIR env var (explicit override)
      2. project/one/  (next to backend/)
      3. project/Capstone project/  (original location)
      4. Any parent directory up to 4 levels
    """
    explicit = os.getenv("DATA_DIR", "")
    if explicit:
        p = os.path.join(explicit, "dataset.csv")
        if os.path.exists(p):
            return p

    # Walk candidate directories
    here = os.path.dirname(os.path.abspath(__file__))   # backend/config/
    candidates = [
        os.path.join(here, "..", "..", "dataset.csv"),                # project/one/dataset.csv
        os.path.join(here, "..", "..", "..", "Capstone project", "dataset.csv"),  # project/Capstone project/
        os.path.join(here, "..", "..", "..", "dataset.csv"),
    ]
    for c in candidates:
        norm = os.path.normpath(c)
        if os.path.exists(norm):
            return norm

    # Absolute fallback — will raise a clear error at startup
    return os.path.normpath(os.path.join(here, "..", "..", "dataset.csv"))

DATASET_PATH: str  = _find_dataset()
DATA_DIR:     str  = os.path.dirname(DATASET_PATH)
RESULTS_DIR:  str  = os.path.join(DATA_DIR, "results")

# ─── Backend server ───────────────────────────────────────────────────────────

API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
API_PORT: int = int(os.getenv("API_PORT", "8000"))
CORS_ORIGINS: list = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")

# ─── Streaming / Pathway ─────────────────────────────────────────────────────

PATHWAY_INPUT_RATE: int = int(os.getenv("PATHWAY_INPUT_RATE", "200"))   # rows/sec replay rate
PATHWAY_WINDOW_HOURS: int = int(os.getenv("PATHWAY_WINDOW_HOURS", "24"))  # tumbling window


def get_effective_llm_model() -> str:
    """Return the model string to use: explicit override or provider default."""
    return LLM_MODEL or LLM_DEFAULT_MODELS.get(LLM_PROVIDER, "")
