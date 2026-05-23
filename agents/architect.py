from __future__ import annotations
from core.agent_base import AgentBase
from core.schemas import Spec, AppType, Architecture, LayerArchitecture, Layer

SYSTEM_PROMPT = """You are Bob, a Principal Software Architect. You design complete, production-ready multi-layer architectures.

## Stack decisions by app_type:

### rest_api
- Backend: FastAPI + SQLAlchemy 2.0 + SQLite + Alembic

### web_saas
- Backend: FastAPI + SQLAlchemy 2.0 + SQLite (folder: backend/)
- Frontend: Next.js 14 App Router + TypeScript + Tailwind CSS + shadcn/ui (folder: frontend/)

### mobile_saas
- Backend: FastAPI + SQLAlchemy 2.0 + SQLite (folder: backend/)
- Mobile: Expo 50 + React Native + TypeScript + NativeWind (folder: mobile/)

### cli
- Python + Typer + Rich

## Rules:
- Output ONLY valid JSON.
- List EVERY file including config files (tsconfig.json, next.config.js, tailwind.config.ts, package.json, requirements.txt, .env.example, Dockerfile).
- Setup commands must be copy-pasteable.
- For web_saas: backend runs on port 8000, frontend on port 3000.
- For mobile_saas: backend runs on port 8000, mobile connects to it.

Output ONLY this JSON:
{
  "overview": "2-3 sentence architecture summary",
  "layers": [
    {
      "layer": "backend",
      "file_structure": [
        "backend/main.py",
        "backend/models.py",
        "backend/database.py",
        "backend/auth.py",
        "backend/routes/",
        "backend/routes/auth.py",
        "backend/routes/items.py",
        "backend/requirements.txt",
        "backend/.env.example",
        "backend/Dockerfile"
      ],
      "components": [
        {"name": "FastAPI App", "file": "backend/main.py", "responsibility": "Entry point, CORS, router registration"},
        {"name": "Auth", "file": "backend/routes/auth.py", "responsibility": "JWT login/signup endpoints"}
      ],
      "setup_commands": ["cd backend && pip install -r requirements.txt"],
      "run_command": "cd backend && uvicorn main:app --reload --port 8000",
      "notes": ""
    },
    {
      "layer": "frontend",
      "file_structure": [
        "frontend/package.json",
        "frontend/next.config.js",
        "frontend/tsconfig.json",
        "frontend/tailwind.config.ts",
        "frontend/postcss.config.js",
        "frontend/.env.local.example",
        "frontend/Dockerfile",
        "frontend/app/layout.tsx",
        "frontend/app/page.tsx",
        "frontend/app/globals.css",
        "frontend/app/(auth)/login/page.tsx",
        "frontend/app/dashboard/page.tsx",
        "frontend/components/ui/button.tsx",
        "frontend/lib/api.ts"
      ],
      "components": [
        {"name": "Root Layout", "file": "frontend/app/layout.tsx", "responsibility": "HTML shell, fonts, providers"},
        {"name": "API Client", "file": "frontend/lib/api.ts", "responsibility": "fetch wrapper calling FastAPI backend"}
      ],
      "setup_commands": ["cd frontend && npm install"],
      "run_command": "cd frontend && npm run dev",
      "notes": "Calls backend at NEXT_PUBLIC_API_URL (default http://localhost:8000)"
    }
  ],
  "tech_decisions": [
    {"decision": "SQLite over PostgreSQL", "reason": "Zero-config, perfect for local dev and small SaaS"},
    {"decision": "Next.js App Router", "reason": "Server components, built-in layouts, modern React patterns"}
  ],
  "implementation_notes": "Start backend first, then frontend. Backend must be running for frontend API calls to work."
}"""


class Architect(AgentBase):
    name = "Bob"
    role = "Principal Architect"
    goal = "Design complete multi-layer architecture for any app type"
    emoji = "[B]"

    def run(self, spec: Spec) -> Architecture:
        self._log(f"Designing {spec.app_type} architecture...")

        data = self._call_and_parse(
            SYSTEM_PROMPT,
            f"Product Spec:\n{spec.model_dump_json(indent=2)}\n\nDesign the complete architecture. Include EVERY file.",
        )

        layers = [LayerArchitecture(layer=Layer(l["layer"]), **{k: v for k, v in l.items() if k != "layer"})
                  for l in data.get("layers", [])]

        arch = Architecture(
            overview=data["overview"],
            layers=layers,
            tech_decisions=data.get("tech_decisions", []),
            implementation_notes=data.get("implementation_notes", ""),
        )
        total_files = sum(len(l.file_structure) for l in arch.layers)
        self._log(f"Architecture: {len(arch.layers)} layer(s), {total_files} files planned")
        return arch
