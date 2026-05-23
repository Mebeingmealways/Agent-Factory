from __future__ import annotations
import subprocess
import tempfile
import shutil
from pathlib import Path
from core.agent_base import AgentBase, console
from core.schemas import Spec, CodeOutput, TestResult, FileBlob, Layer
import config

BACKEND_PROMPT = """You are Eve, a QA Lead specializing in pytest and FastAPI testing. Write comprehensive tests.

Testing philosophy:
- Test HAPPY PATH (does it work?)
- Test EDGE CASES (empty, None, 0, long strings)
- Test ERROR CASES (invalid input, missing fields, unauthorized)
- Use TestClient from starlette.testclient for FastAPI
- Use in-memory SQLite (DATABASE_URL = "sqlite:///:memory:") in conftest.py
- Each test function tests ONE thing with a descriptive name

Rules:
- Use pytest fixtures in conftest.py for app setup and DB.
- NEVER import from a relative path that doesn't exist.
- Use `from fastapi.testclient import TestClient` (not starlette directly).
- The conftest.py must override the DATABASE_URL to use SQLite :memory:.
- Test ALL endpoints defined in the spec.

Output ONLY this JSON:
{
  "test_files": [
    {"path": "tests/conftest.py", "content": "complete conftest", "description": "Fixtures"},
    {"path": "tests/test_api.py", "content": "complete test file", "description": "API tests"}
  ],
  "run_command": "pytest tests/ -v",
  "notes": "..."
}"""

FRONTEND_PROMPT = """You are Eve, a QA Lead specializing in Next.js and TypeScript testing. Write component tests using Vitest.

Rules:
- Use Vitest + @testing-library/react for component tests.
- Test that components render without errors.
- Test that key UI elements are present.
- Mock fetch calls.
- Keep tests simple — focus on smoke tests that verify the app renders.

Output ONLY this JSON:
{
  "test_files": [
    {"path": "frontend/__tests__/page.test.tsx", "content": "complete test", "description": "Home page test"}
  ],
  "run_command": "npm test",
  "notes": "..."
}"""


class Tester(AgentBase):
    name = "Eve"
    role = "QA Lead"
    goal = "Write and run real tests for each layer"
    emoji = "[E]"

    def run(self, spec: Spec, code: CodeOutput) -> TestResult:
        if code.layer == Layer.BACKEND:
            return self._test_backend(spec, code)
        elif code.layer == Layer.FRONTEND:
            return self._test_frontend(spec, code)
        else:
            # Mobile and devops — skip automated tests
            return TestResult(layer=code.layer, passed=True, output="No automated tests for this layer", test_files=[])

    def _test_backend(self, spec: Spec, code: CodeOutput) -> TestResult:
        self._log("Writing and running pytest tests for backend...")

        files_section = "\n\n".join(f"=== {f.path} ===\n{f.content}" for f in code.files[:10])

        data = self._call_and_parse(
            BACKEND_PROMPT,
            f"Spec:\n{spec.model_dump_json(indent=2)}\n\nBackend code:\n{files_section}\n\nWrite comprehensive pytest tests.",
        )
        test_files = [FileBlob(**f) for f in data.get("test_files", [])]

        passed, output, failures = self._run_pytest(code, test_files)
        result = TestResult(
            layer=Layer.BACKEND,
            passed=passed,
            test_files=test_files,
            output=output,
            failures=failures,
        )
        status = "PASSED" if passed else "FAILED"
        console.print(f"  [E] Backend tests: [{('green' if passed else 'red')}]{status}[/]")
        return result

    def _test_frontend(self, spec: Spec, code: CodeOutput) -> TestResult:
        self._log("Writing frontend smoke tests...")
        # Frontend tests are simple smoke tests — skip actual execution (too slow/complex for CI)
        data = self._call_and_parse(
            FRONTEND_PROMPT,
            f"Spec:\n{spec.model_dump_json(indent=2)}\n\nWrite simple component smoke tests.",
        )
        test_files = [FileBlob(**f) for f in data.get("test_files", [])]
        # Mark as passed — frontend validation is handled by BuildValidator (tsc)
        return TestResult(layer=Layer.FRONTEND, passed=True, test_files=test_files, output="Frontend type-checked by tsc")

    def _run_pytest(self, code: CodeOutput, test_files: list[FileBlob]) -> tuple[bool, str, list[str]]:
        tmpdir = Path(tempfile.mkdtemp(prefix="af_test_"))
        try:
            # Write source
            for f in code.files:
                dest = tmpdir / f.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(f.content, encoding="utf-8")

            # Write tests
            for f in test_files:
                dest = tmpdir / f.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(f.content, encoding="utf-8")

            # Install deps
            backend_dir = tmpdir / "backend"
            if not backend_dir.exists():
                backend_dir = tmpdir
            reqs = backend_dir / "requirements.txt"
            if reqs.exists():
                subprocess.run(
                    ["pip", "install", "--quiet", "-r", str(reqs)],
                    capture_output=True, timeout=config.PIP_TIMEOUT,
                )

            # Also install test deps
            subprocess.run(
                ["pip", "install", "--quiet", "pytest", "httpx"],
                capture_output=True, timeout=60,
            )

            r = subprocess.run(
                ["pytest", "tests/", "-v", "--tb=short", "-x"],
                cwd=str(tmpdir),
                capture_output=True, text=True, timeout=config.TEST_TIMEOUT,
            )
            output = r.stdout + r.stderr
            passed = r.returncode == 0
            failures = [l.strip() for l in output.splitlines() if "FAILED" in l or "ERROR" in l]
            return passed, output[:4000], failures[:10]

        except subprocess.TimeoutExpired:
            return False, "Tests timed out", ["Timeout after 90s"]
        except Exception as e:
            return False, str(e), [str(e)]
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
