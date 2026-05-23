from __future__ import annotations
import subprocess
import tempfile
import shutil
import json
from pathlib import Path
from core.agent_base import AgentBase, console
from core.schemas import CodeOutput, BuildResult, Layer, FileBlob, Spec
import config

SYSTEM_PROMPT = """You are Ivan, a Build Engineer. You analyze build errors and produce exact corrected files.

Given build errors and source code, return ONLY the corrected files (complete content, not diffs).

Rules:
- Fix every error listed. Don't miss any.
- Return ONLY files that changed.
- For npm/TypeScript errors: fix imports, types, missing exports.
- For Python errors: fix imports, syntax, indentation.
- Return complete file content, not snippets.

Output ONLY this JSON:
{
  "fixes": ["description of each fix"],
  "files": [
    {"path": "backend/main.py", "content": "COMPLETE corrected content", "description": "Fixed import error"}
  ]
}"""


class BuildValidator(AgentBase):
    name = "Ivan"
    role = "Build Engineer"
    goal = "Validate that code actually compiles and fix errors if not"
    emoji = "[BV]"

    def validate(self, code: CodeOutput) -> BuildResult:
        """Run actual build commands and return result."""
        if code.layer == Layer.BACKEND:
            return self._validate_python(code)
        elif code.layer == Layer.FRONTEND:
            return self._validate_nextjs(code)
        elif code.layer == Layer.MOBILE:
            return self._validate_expo(code)
        return BuildResult(layer=code.layer, passed=True, output="No validation for this layer")

    def fix_errors(self, code: CodeOutput, build_result: BuildResult) -> CodeOutput:
        """Ask LLM to fix build errors."""
        self._log(f"Fixing {code.layer} build errors...")

        files_section = "\n\n".join(f"=== {f.path} ===\n{f.content}" for f in code.files)

        data = self._call_and_parse(
            SYSTEM_PROMPT,
            f"Build errors:\n{build_result.output}\n\nErrors:\n{chr(10).join(build_result.errors)}\n\nSource files:\n{files_section}\n\nFix all errors. Return corrected files.",
            max_tokens=16000,
        )

        fixed_map = {f["path"]: f for f in data.get("files", [])}
        new_files = []
        for f in code.files:
            if f.path in fixed_map:
                new_files.append(FileBlob(**fixed_map[f.path]))
            else:
                new_files.append(f)

        self._log(f"Fixed {len(fixed_map)} file(s): {list(fixed_map.keys())}")
        return CodeOutput(
            layer=code.layer,
            files=new_files,
            dependencies=code.dependencies,
            run_instructions=code.run_instructions,
            notes=code.notes,
        )

    # ── Private validators ────────────────────────────────────────────────────

    def _write_layer(self, code: CodeOutput, tmpdir: Path) -> None:
        for f in code.files:
            dest = tmpdir / f.path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(f.content, encoding="utf-8")

    def _validate_python(self, code: CodeOutput) -> BuildResult:
        self._log("Validating Python backend (pip install + import check)...")
        tmpdir = Path(tempfile.mkdtemp(prefix="af_backend_"))
        try:
            self._write_layer(code, tmpdir)

            # Find backend dir
            backend_dir = tmpdir / "backend"
            if not backend_dir.exists():
                backend_dir = tmpdir

            reqs = backend_dir / "requirements.txt"

            # Install deps
            if reqs.exists():
                r = subprocess.run(
                    ["pip", "install", "--quiet", "-r", str(reqs)],
                    capture_output=True, text=True, timeout=config.PIP_TIMEOUT,
                )
                if r.returncode != 0:
                    errors = self._extract_errors(r.stdout + r.stderr)
                    return BuildResult(layer=Layer.BACKEND, passed=False, output=r.stdout + r.stderr, errors=errors)

            # Syntax check all Python files
            errors = []
            output_lines = []
            for py_file in backend_dir.rglob("*.py"):
                r = subprocess.run(
                    ["python", "-m", "py_compile", str(py_file)],
                    capture_output=True, text=True, timeout=10,
                )
                if r.returncode != 0:
                    msg = f"Syntax error in {py_file.relative_to(tmpdir)}: {r.stderr}"
                    errors.append(msg)
                    output_lines.append(msg)

            # Try importing main
            main_py = backend_dir / "main.py"
            if main_py.exists() and not errors:
                r = subprocess.run(
                    ["python", "-c", f"import sys; sys.path.insert(0, '{str(backend_dir)}'); import main; print('Import OK')"],
                    capture_output=True, text=True, timeout=15,
                )
                output_lines.append(r.stdout + r.stderr)
                if r.returncode != 0:
                    errors.extend(self._extract_errors(r.stderr))

            passed = len(errors) == 0
            status = "PASS" if passed else "FAIL"
            console.print(f"  [BV] Backend build: [{('green' if passed else 'red')}]{status}[/]")
            return BuildResult(layer=Layer.BACKEND, passed=passed, output="\n".join(output_lines), errors=errors)

        except subprocess.TimeoutExpired:
            return BuildResult(layer=Layer.BACKEND, passed=False, output="Timeout", errors=["Build timed out"])
        except Exception as e:
            return BuildResult(layer=Layer.BACKEND, passed=False, output=str(e), errors=[str(e)])
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _validate_nextjs(self, code: CodeOutput) -> BuildResult:
        self._log("Validating Next.js frontend (npm install + tsc)...")
        tmpdir = Path(tempfile.mkdtemp(prefix="af_frontend_"))
        try:
            self._write_layer(code, tmpdir)

            frontend_dir = tmpdir / "frontend"
            if not frontend_dir.exists():
                frontend_dir = tmpdir

            pkg = frontend_dir / "package.json"
            if not pkg.exists():
                return BuildResult(layer=Layer.FRONTEND, passed=False, output="No package.json found", errors=["Missing package.json"])

            # npm install
            r = subprocess.run(
                ["npm", "install", "--legacy-peer-deps"],
                cwd=str(frontend_dir),
                capture_output=True, text=True, timeout=config.NPM_TIMEOUT,
            )
            if r.returncode != 0:
                errors = self._extract_errors(r.stdout + r.stderr)
                return BuildResult(layer=Layer.FRONTEND, passed=False, output=r.stdout + r.stderr, errors=errors)

            # TypeScript type check
            r = subprocess.run(
                ["npx", "--yes", "tsc", "--noEmit"],
                cwd=str(frontend_dir),
                capture_output=True, text=True, timeout=120,
            )
            output = r.stdout + r.stderr
            passed = r.returncode == 0
            errors = self._extract_errors(output) if not passed else []
            status = "PASS" if passed else "FAIL"
            console.print(f"  [BV] Frontend build: [{('green' if passed else 'red')}]{status}[/]  (tsc)")
            return BuildResult(layer=Layer.FRONTEND, passed=passed, output=output[:3000], errors=errors[:10])

        except subprocess.TimeoutExpired:
            return BuildResult(layer=Layer.FRONTEND, passed=False, output="Timeout", errors=["npm install timed out"])
        except Exception as e:
            return BuildResult(layer=Layer.FRONTEND, passed=False, output=str(e), errors=[str(e)])
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _validate_expo(self, code: CodeOutput) -> BuildResult:
        self._log("Validating Expo mobile (npm install + tsc)...")
        tmpdir = Path(tempfile.mkdtemp(prefix="af_mobile_"))
        try:
            self._write_layer(code, tmpdir)

            mobile_dir = tmpdir / "mobile"
            if not mobile_dir.exists():
                mobile_dir = tmpdir

            r = subprocess.run(
                ["npm", "install", "--legacy-peer-deps"],
                cwd=str(mobile_dir),
                capture_output=True, text=True, timeout=config.NPM_TIMEOUT,
            )
            if r.returncode != 0:
                errors = self._extract_errors(r.stdout + r.stderr)
                return BuildResult(layer=Layer.MOBILE, passed=False, output=r.stdout + r.stderr, errors=errors)

            # TypeScript check
            r = subprocess.run(
                ["npx", "--yes", "tsc", "--noEmit"],
                cwd=str(mobile_dir),
                capture_output=True, text=True, timeout=120,
            )
            output = r.stdout + r.stderr
            passed = r.returncode == 0
            errors = self._extract_errors(output) if not passed else []
            status = "PASS" if passed else "FAIL"
            console.print(f"  [BV] Mobile build: [{('green' if passed else 'red')}]{status}[/]")
            return BuildResult(layer=Layer.MOBILE, passed=passed, output=output[:3000], errors=errors[:10])

        except subprocess.TimeoutExpired:
            return BuildResult(layer=Layer.MOBILE, passed=False, output="Timeout", errors=["npm install timed out"])
        except Exception as e:
            return BuildResult(layer=Layer.MOBILE, passed=False, output=str(e), errors=[str(e)])
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def _extract_errors(self, output: str) -> list[str]:
        errors = []
        for line in output.splitlines():
            l = line.strip()
            if any(kw in l.lower() for kw in ["error", "err!", "cannot find", "does not exist", "is not assignable", "failed"]):
                errors.append(l[:200])
        return errors[:15]

    def run(self, *args, **kwargs):
        pass
