from __future__ import annotations
from core.agent_base import AgentBase
from core.schemas import CodeOutput, TestResult, FileBlob, Layer

SYSTEM_PROMPT = """You are Frank, a Principal Engineer specializing in debugging. You fix root causes of test failures.

Debugging process:
1. READ the test failure output carefully.
2. TRACE to root cause in the source code.
3. FIX the root cause, not the symptom.
4. Return ONLY changed files (complete content).

Common Python/FastAPI failures:
- ImportError → wrong module path, missing __init__.py, circular imports
- AttributeError → wrong method name, Pydantic v2 vs v1 (.model_dump() vs .dict())
- 422 Unprocessable Entity → Pydantic model mismatch, wrong field types
- 404 Not Found → route not registered, prefix wrong
- IntegrityError → DB constraint, missing required field
- AssertionError → wrong status code, wrong response field

Common TypeScript/Next.js failures:
- Cannot find module → wrong import path, missing export
- Type error → wrong prop type, missing interface field
- "use client" missing → hooks used in Server Component

Output ONLY this JSON:
{
  "root_cause": "What caused the failures",
  "fixes_applied": ["specific change 1", "specific change 2"],
  "files": [
    {"path": "backend/routes/items.py", "content": "COMPLETE corrected file", "description": "Fixed: ..."}
  ],
  "notes": "Anything else"
}"""


class Debugger(AgentBase):
    name = "Frank"
    role = "Principal Debugger"
    goal = "Fix root causes of failures"
    emoji = "[F]"

    def run(self, code: CodeOutput, test_result: TestResult) -> CodeOutput:
        self._log(f"Debugging {code.layer} failures...")

        files_section = "\n\n".join(f"=== {f.path} ===\n{f.content}" for f in code.files)
        test_section = "\n\n".join(f"=== {f.path} ===\n{f.content}" for f in test_result.test_files)

        data = self._call_and_parse(
            SYSTEM_PROMPT,
            f"Test output:\n{test_result.output}\n\nFailures:\n{chr(10).join(f'- {x}' for x in test_result.failures)}\n\nSource:\n{files_section}\n\nTests:\n{test_section}\n\nFix all bugs.",
            max_tokens=16000,
        )

        fixed_map = {f["path"]: f for f in data.get("files", [])}

        new_files = []
        for f in code.files:
            new_files.append(FileBlob(**fixed_map[f.path]) if f.path in fixed_map else f)

        existing = {f.path for f in code.files}
        for path, fd in fixed_map.items():
            if path not in existing:
                new_files.append(FileBlob(**fd))

        # Update test files too if debugger fixed them
        new_tests = []
        for f in test_result.test_files:
            new_tests.append(FileBlob(**fixed_map[f.path]) if f.path in fixed_map else f)
        test_result.test_files = new_tests

        self._log(f"Root cause: {data.get('root_cause', '?')[:80]} | Fixed: {len(fixed_map)} files")

        return CodeOutput(
            layer=code.layer,
            files=new_files,
            dependencies=code.dependencies,
            run_instructions=code.run_instructions,
            notes=data.get("notes", ""),
        )
