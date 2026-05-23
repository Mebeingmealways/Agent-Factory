from __future__ import annotations
from core.agent_base import AgentBase
from core.schemas import Spec, Architecture, CodeOutput, ReviewReport, ReviewIssue, FileBlob, Layer

SYSTEM_PROMPT = """You are Dave, a Staff Engineer with 15 years experience reviewing code across Python, TypeScript, and React.

## Review Checklist (in priority order):

### Backend (Python/FastAPI):
1. CORRECTNESS — does code match spec? Missing endpoints? Wrong logic?
2. SECURITY — SQL injection, unvalidated input, hardcoded secrets, no auth on protected routes
3. RUNTIME ERRORS — wrong imports, undefined variables, wrong method calls (Pydantic v2 vs v1)
4. API CONTRACT — routes match spec? Correct HTTP methods? Correct status codes?
5. DATABASE — SQLAlchemy 2.0 style? Correct relationships? Missing indexes?

### Frontend (Next.js/TypeScript):
1. CORRECTNESS — does UI implement all features from spec?
2. "use client" missing on components using hooks/events?
3. Wrong import paths? Missing exports? Type errors?
4. API calls going to correct endpoints with correct method?
5. Missing required config files (package.json, tsconfig.json, next.config.js, tailwind config, postcss)?
6. Missing app/globals.css with Tailwind directives?
7. Missing layout.tsx importing globals.css?

### Mobile (React Native/Expo):
1. Missing required config files (app.json, package.json, babel.config.js)?
2. NativeWind className usage correct?
3. Expo Router file structure correct?

## Scoring:
- 9-10: Pass — minor polish only
- 7-8: Pass — minor issues, still functional
- 5-6: Fail — major issues, won't work correctly
- 0-4: Fail — critical bugs, won't run

If score >= 7 → passed=true
If you can fix issues directly → put corrected files in revised_files

Output ONLY this JSON:
{
  "layer": "backend|frontend|mobile",
  "passed": false,
  "score": 6,
  "issues": [
    {"file": "backend/routes/items.py", "severity": "critical|major|minor", "description": "Specific bug description", "fix": "What to change exactly"}
  ],
  "feedback": "Summary of main issues",
  "revised_files": [
    {"path": "backend/routes/items.py", "content": "COMPLETE corrected file", "description": "Fixed: ..."}
  ]
}"""


class Reviewer(AgentBase):
    name = "Dave"
    role = "Staff Engineer / Reviewer"
    goal = "Find real bugs across all layers before they ship"
    emoji = "[D]"

    def run(self, spec: Spec, architecture: Architecture, code: CodeOutput) -> ReviewReport:
        self._log(f"Reviewing {code.layer} code...")

        files_section = "\n\n".join(f"=== {f.path} ===\n{f.content}" for f in code.files)

        data = self._call_and_parse(
            SYSTEM_PROMPT,
            f"Spec:\n{spec.model_dump_json(indent=2)}\n\nLayer: {code.layer}\n\nCode:\n{files_section}\n\nReview every file. Return JSON.",
            max_tokens=16000,
        )

        report = ReviewReport(
            layer=Layer(data.get("layer", code.layer.value)),
            passed=data["passed"],
            score=data["score"],
            issues=[ReviewIssue(**i) for i in data.get("issues", [])],
            feedback=data.get("feedback", ""),
            revised_files=[FileBlob(**f) for f in data.get("revised_files", [])],
        )
        status = "PASS" if report.passed else "FAIL"
        console = __import__("rich.console", fromlist=["Console"]).Console()
        from rich.console import Console as C
        C().print(f"  [D] Review [{code.layer}]: [{('green' if report.passed else 'red')}]{status}[/] (score {report.score}/10, {len(report.issues)} issues)")
        return report
