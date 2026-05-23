# Agent Factory

> Multi-agent software factory that builds, tests, and ships complete apps from a single sentence.

Inspired by [MetaGPT](https://github.com/FoundationAgents/MetaGPT) and [gstack](https://github.com/garrytan/gstack).  
Works with **any LLM** — Anthropic, OpenAI, Kimi, Gemini, Groq, Ollama, and more.

---

## What it does

You type one sentence. The factory:

1. **Analyses** your requirement and detects app type
2. **Architects** all layers (backend, frontend, mobile)
3. **Builds** code in parallel — FastAPI backend + Next.js frontend + Expo mobile
4. **Validates** the build (`npm build`, `pip install`, type-check) — fixes errors autonomously
5. **Reviews** code for bugs, security issues, logic errors — fixes them autonomously
6. **Tests** with real pytest / tsc — debugs recursively until passing
7. **Packages** everything with Docker, docker-compose, README, and run instructions

Zero manual intervention. Every failure loops recursively until resolved.

---

## Supported app types

| You say | Output |
|---------|--------|
| "web app", "SaaS", "dashboard" | Next.js 14 + FastAPI + SQLite |
| "mobile app", "iOS/Android" | Expo React Native + FastAPI |
| "API", "backend", "service" | FastAPI + SQLAlchemy |
| "CLI", "command line tool" | Python + Typer |
| "library", "package" | Python package |

---

## Supported LLM providers

| Provider | API_PROVIDER | BASE_URL |
|----------|-------------|----------|
| Anthropic (Claude) | `anthropic` | *(leave blank)* |
| OpenAI (GPT) | `openai` | `https://api.openai.com/v1` |
| Kimi (Moonshot) | `kimi` | `https://api.moonshot.cn/v1` |
| Google Gemini | `gemini` | `https://generativelanguage.googleapis.com/v1beta/openai/` |
| Groq | `groq` | `https://api.groq.com/openai/v1` |
| DeepSeek | `deepseek` | `https://api.deepseek.com/v1` |
| Mistral | `mistral` | `https://api.mistral.ai/v1` |
| Together AI | `together` | `https://api.together.xyz/v1` |
| Ollama (local, free) | `ollama` | `http://localhost:11434/v1` |
| LM Studio (local) | `lmstudio` | `http://localhost:1234/v1` |
| Cerebras | `cerebras` | `https://api.cerebras.ai/v1` |
| Azure OpenAI | `azure` | `https://YOUR.openai.azure.com/...` |

All providers share the same `.env` interface — just change 4 lines to switch.

---

## Quick start

```bash
git clone https://github.com/Mebeingmealways/Agent-Factory
cd Agent-Factory

pip install -r requirements.txt

cp .env.example .env
# Edit .env — set API_PROVIDER, API_KEY, MODEL
```

### Build something

```bash
# Web SaaS
python main.py build "build a SaaS project management app with user auth, projects, tasks, and a dashboard"

# Mobile app
python main.py build "build a mobile fitness tracker with workout logging, progress charts, and user profiles"

# REST API
python main.py build "build a REST API for an e-commerce platform with products, orders, and payments"

# Interactive mode
python main.py build --interactive
```

### Run your generated app

The output folder contains everything:

```bash
cd output/your_project_name/

# Docker (recommended — one command)
docker-compose up --build

# Or manually:
cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000
cd frontend && npm install && npm run dev
```

---

## Agent pipeline

```
Alice   (Analyst)        →  requirement → typed spec
Bob     (Architect)      →  spec → multi-layer system design
Carol-B (Backend Eng)   →  design → FastAPI + SQLAlchemy code
Carol-F (Frontend Eng)  →  design → Next.js 14 App Router code    ← parallel
Carol-M (Mobile Eng)    →  design → Expo React Native code         ← parallel
Ivan    (Build Validator)→  runs npm build / pip install / tsc, fixes errors recursively
Dave    (Reviewer)       →  code review for bugs/security, fixes recursively
Eve     (Tester)         →  writes + runs pytest, debugs recursively
Frank   (Debugger)       →  root-cause analysis of test failures
Henry   (DevOps)         →  Docker, docker-compose, .env, start scripts
Grace   (Packager)       →  final bundle, README, BUILD_REPORT.md
```

### Autonomous failure handling

Every failure loops until resolved — zero manual intervention:

| Failure | What happens |
|---------|-------------|
| API rate limit | Auto-retry with exponential backoff (up to 5x) |
| API 500 / connection drop | Auto-retry with backoff |
| Malformed JSON from LLM | Self-heals: asks LLM to fix its own JSON (up to 4x) |
| Build fails (npm/pip) | Fix loop: targeted patch → if stuck → full regen (up to 8x) |
| Review fails | Fix loop: inline patch or regen with feedback (up to 6x) |
| Tests fail | Debug loop: root-cause fix → re-test (up to 6x) |
| Same error repeats | Escalates strategy: switches from patch to full layer regeneration |

---

## Configuration

All settings in `.env`:

```env
API_PROVIDER=anthropic          # provider name
API_KEY=sk-ant-...              # your API key
BASE_URL=                       # blank for Anthropic, required for others
MODEL=claude-sonnet-4-6         # model name

# Optional
MAX_TOKENS=8192
ENG_TOKENS=32000
```

See `.env.example` for every provider's exact values.

---

## Project structure

```
agent-factory/
├── main.py                  # CLI (typer + rich)
├── config.py                # All settings loaded from .env
├── requirements.txt
├── .env.example             # Provider reference for 12+ LLMs
├── core/
│   ├── llm_client.py        # Unified client — Anthropic native + OpenAI compat
│   ├── agent_base.py        # Base class: retry, JSON self-heal, memory
│   ├── schemas.py           # Typed data models (Spec, Architecture, CodeOutput…)
│   ├── orchestrator.py      # Main pipeline: parallel builds, recursive loops
│   ├── message_bus.py       # Pub/sub routing between agents
│   └── memory.py            # SQLite session memory
├── agents/
│   ├── analyst.py           # Alice
│   ├── architect.py         # Bob
│   ├── backend_engineer.py  # Carol-B
│   ├── frontend_engineer.py # Carol-F
│   ├── mobile_engineer.py   # Carol-M
│   ├── build_validator.py   # Ivan
│   ├── reviewer.py          # Dave
│   ├── tester.py            # Eve
│   ├── debugger.py          # Frank
│   ├── devops.py            # Henry
│   └── packager.py          # Grace
└── output/                  # Generated projects land here
```

---

## License

MIT
