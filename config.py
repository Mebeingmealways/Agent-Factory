import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

# ── Provider settings (set in .env) ──────────────────────────────────────────
# Switch provider by changing just these four lines.
# See .env.example for reference values for every provider.

API_PROVIDER = os.environ.get("API_PROVIDER", "anthropic")   # anthropic | openai | kimi | gemini | groq | ollama | custom
API_KEY      = os.environ.get("API_KEY") or os.environ.get("ANTHROPIC_API_KEY", "")
BASE_URL     = os.environ.get("BASE_URL", "")                 # blank = SDK default
MODEL        = os.environ.get("MODEL", "claude-sonnet-4-6")

# ── Token limits ──────────────────────────────────────────────────────────────
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", 8192))
ENG_TOKENS = int(os.environ.get("ENG_TOKENS", 32000))   # engineers need more room

# ── Autonomous loop ceilings ──────────────────────────────────────────────────
# Loops never give up before these are hit (safety rails; resolve in 1-3 in practice)
HARD_MAX_BUILD  = 8   # build-fix loops per layer
HARD_MAX_REVIEW = 6   # review-fix loops per layer
HARD_MAX_TEST   = 6   # test/debug loops per layer
HARD_MAX_JSON   = 4   # JSON self-heal retries per LLM call
HARD_MAX_API    = 5   # API call retries on transient errors

# After this many consecutive identical failures, escalate to full layer regen
ESCALATE_AFTER = 2

# ── Output ────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

# ── Subprocess timeouts (seconds) ─────────────────────────────────────────────
BUILD_TIMEOUT = 180
TEST_TIMEOUT  = 120
PIP_TIMEOUT   = 240
NPM_TIMEOUT   = 360
