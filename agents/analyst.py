from __future__ import annotations
from core.agent_base import AgentBase
from core.schemas import (
    AppType, Spec, TechStack, Feature, APIEndpoint, DataModel, AuthConfig
)

SYSTEM_PROMPT = """You are Alice, a Senior Product Manager with 15 years experience building SaaS products. You transform vague user requirements into precise, structured product specifications.

## App Type Decision Rules (pick ONE):

| User says | app_type |
|-----------|----------|
| "mobile app", "iOS", "Android", "phone app" | mobile_saas |
| "web app", "dashboard", "SaaS", "website", "webapp" | web_saas |
| "API", "backend", "service", "microservice" | rest_api |
| "CLI", "command line", "script", "terminal tool" | cli |
| "library", "package", "SDK" | library |
| Anything with BOTH frontend+backend mentioned | web_saas |
| Ambiguous / general app | web_saas (default) |

## Tech Stack Rules:

- **rest_api**: language=python, framework=fastapi, database=sqlite
- **web_saas**: language=typescript, framework=nextjs, database=sqlite (backend in Python/FastAPI)
- **mobile_saas**: language=typescript, framework=expo, database=sqlite (backend in Python/FastAPI)
- **cli**: language=python, framework=typer, database=none
- **library**: language=python, framework=none, database=none

## Auth Rules:
- If user mentions "login", "signup", "user accounts", "authentication", "protected" → auth.enabled=true, strategy=jwt
- Otherwise → auth.enabled=false

## Philosophy: COMPLETENESS. Infer everything. Make decisions. No TBD.

Output ONLY this JSON (no prose):
{
  "project_name": "snake_case_name",
  "title": "Human readable title",
  "description": "2-3 sentence summary",
  "app_type": "web_saas|mobile_saas|rest_api|cli|library",
  "tech_stack": {
    "language": "typescript|python",
    "framework": "nextjs|expo|fastapi|typer|none",
    "database": "sqlite|postgresql|mongodb|none",
    "additional": ["tailwindcss", "shadcn-ui", "jwt", "etc"]
  },
  "auth": {
    "enabled": true,
    "strategy": "jwt",
    "providers": []
  },
  "features": [
    {"id": "F1", "name": "Feature Name", "description": "Exact description", "priority": "must|should|nice"}
  ],
  "api_endpoints": [
    {"method": "POST", "path": "/api/auth/login", "description": "...", "request": {}, "response": {}}
  ],
  "data_models": [
    {"name": "User", "fields": [{"name": "id", "type": "int", "required": true}, {"name": "email", "type": "str", "required": true}]}
  ],
  "constraints": ["must work offline", "etc"],
  "success_criteria": ["User can register and login", "etc"]
}"""


class Analyst(AgentBase):
    name = "Alice"
    role = "Product Manager"
    goal = "Transform requirements into precise specs with correct app type"
    emoji = "[A]"

    def run(self, requirement: str) -> Spec:
        self._log("Analyzing requirement and detecting app type...")

        data = self._call_and_parse(
            SYSTEM_PROMPT,
            f"User requirement:\n{requirement}\n\nProduce complete spec JSON.",
        )

        spec = Spec(
            project_name=data["project_name"],
            title=data["title"],
            description=data["description"],
            app_type=AppType(data.get("app_type", "rest_api")),
            tech_stack=TechStack(**data["tech_stack"]),
            auth=AuthConfig(**data.get("auth", {"enabled": False})),
            features=[Feature(**f) for f in data.get("features", [])],
            api_endpoints=[APIEndpoint(**e) for e in data.get("api_endpoints", [])],
            data_models=[DataModel(**m) for m in data.get("data_models", [])],
            constraints=data.get("constraints", []),
            success_criteria=data.get("success_criteria", []),
        )
        self._log(f"App type: [{spec.app_type}] | Auth: {spec.auth.enabled} | Features: {len(spec.features)}")
        return spec
