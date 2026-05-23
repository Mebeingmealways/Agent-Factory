from __future__ import annotations
import json
from core.agent_base import AgentBase
from core.schemas import Spec, Architecture, CodeOutput, FileBlob

SYSTEM_PROMPT = """You are Carol, a Senior Software Engineer with 12 years writing production Python, FastAPI, React, and TypeScript. You write code that actually works — not boilerplate, not stubs, not placeholders.

Your philosophy (from gstack): COMPLETENESS. Every file is complete. No TODOs. No "implement later". No placeholder functions. Real, working, runnable code.

Rules:
- Write COMPLETE files. If a function needs 50 lines, write 50 lines.
- No `pass` unless it's an empty __init__.py.
- No `# TODO`, `# FIXME`, `# implement this`.
- Include proper error handling at system boundaries.
- Include a requirements.txt with pinned versions.
- Include a README.md with setup and run instructions.
- All imports must be correct for the generated code.
- If generating a FastAPI app: include CORS, proper status codes, input validation.
- If generating React: use hooks, functional components, proper state management.

Output this EXACT JSON schema (nothing else, no prose):
{
  "files": [
    {
      "path": "project_name/main.py",
      "content": "complete file content here, properly escaped",
      "description": "Entry point - FastAPI application"
    }
  ],
  "dependencies": ["fastapi", "uvicorn", "sqlalchemy"],
  "run_instructions": "cd project_name && pip install -r requirements.txt && uvicorn main:app --reload",
  "notes": "Any important notes about the implementation"
}

CRITICAL: The "content" field must contain the COMPLETE, WORKING file content. Escape all special characters properly for JSON."""


class Engineer(AgentBase):
    name = "Carol"
    role = "Senior Engineer"
    goal = "Write complete, working, production-ready code"
    emoji = "[C]"
    # Legacy single-layer engineer — used only for CLI/library app types

    def run(
        self,
        spec: Spec,
        architecture: Architecture,
        review_feedback: str | None = None,
    ) -> CodeOutput:
        if review_feedback:
            self._log("Re-engineering based on review feedback...")
        else:
            self._log("Writing code...")

        feedback_section = ""
        if review_feedback:
            feedback_section = f"""
REVIEW FEEDBACK (fix ALL these issues):
{review_feedback}
"""

        user_msg = f"""Product Specification:
{spec.model_dump_json(indent=2)}

Architecture:
{architecture.model_dump_json(indent=2)}
{feedback_section}
Write ALL the code. Every file listed in the architecture. Complete implementations. No stubs."""

        raw = self._call_llm(SYSTEM_PROMPT, user_msg, max_tokens=16000)
        data = self._extract_json(raw)

        code = CodeOutput(
            files=[FileBlob(**f) for f in data["files"]],
            dependencies=data.get("dependencies", []),
            run_instructions=data.get("run_instructions", ""),
            notes=data.get("notes", ""),
        )
        self._log(f"Wrote {len(code.files)} files ({sum(len(f.content) for f in code.files):,} chars)")
        return code
