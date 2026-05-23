from __future__ import annotations
from pathlib import Path
from datetime import datetime
from rich.console import Console
from core.agent_base import AgentBase
from core.schemas import Spec, Architecture, LayerBuild, Layer
import config

console = Console()

README_PROMPT = """You are Grace, a Technical Writer. Write a clean, professional README.md for this project.

Format:
# Project Title

> One-line description

## What This Is
2-3 sentence overview.

## Features
- bullet list

## Tech Stack
- Frontend: Next.js 14 / React Native (Expo) / Python (pick what applies)
- Backend: FastAPI + SQLite
- Auth: JWT (if applicable)

## Quick Start (Docker)
```bash
cp .env.example .env
docker-compose up --build
```
Then open: http://localhost:3000 (web) or http://localhost:8000/docs (API)

## Local Development

### Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Frontend (if applicable)
```bash
cd frontend
npm install
npm run dev
```

### Mobile (if applicable)
```bash
cd mobile
npm install
npx expo start
```

## API Reference
Table: | Method | Endpoint | Description |

## Project Structure
```
file tree
```

## Running Tests
```bash
pytest backend/tests/ -v
```

Write ONLY the README content, no JSON wrapper."""


class Packager(AgentBase):
    name = "Grace"
    role = "Release Engineer"
    goal = "Bundle all layers into a clean, runnable output folder"
    emoji = "[G]"

    def run(
        self,
        spec: Spec,
        architecture: Architecture,
        layer_builds: dict[Layer, LayerBuild],
    ) -> Path:
        self._log("Packaging final output...")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        project_dir = config.OUTPUT_DIR / f"{spec.project_name}_{timestamp}"
        project_dir.mkdir(parents=True, exist_ok=True)

        total_files = 0

        # Write all files from all layers
        for lb in layer_builds.values():
            for f in lb.code.files:
                dest = project_dir / f.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                try:
                    dest.write_text(f.content, encoding="utf-8")
                    total_files += 1
                except Exception as e:
                    console.print(f"  [G] Warning: could not write {f.path}: {e}")

            # Write test files
            if lb.test_result and lb.test_result.test_files:
                for f in lb.test_result.test_files:
                    dest = project_dir / f.path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        dest.write_text(f.content, encoding="utf-8")
                        total_files += 1
                    except Exception as e:
                        pass

        # Generate README
        readme = self._generate_readme(spec, architecture, layer_builds)
        (project_dir / "README.md").write_text(readme, encoding="utf-8")

        # Write build report
        self._write_build_report(project_dir, spec, layer_builds)

        self._log(f"Packaged {total_files} files -> {project_dir}")
        return project_dir

    def _generate_readme(
        self,
        spec: Spec,
        architecture: Architecture,
        layer_builds: dict[Layer, LayerBuild],
    ) -> str:
        layers_info = []
        for lb in layer_builds.values():
            layers_info.append(f"Layer [{lb.layer}]: {len(lb.code.files)} files, run: {lb.code.run_instructions}")

        all_files = []
        for lb in layer_builds.values():
            for f in lb.code.files:
                all_files.append(f"  {f.path}")

        user_msg = f"""Project: {spec.title}
App type: {spec.app_type}
Description: {spec.description}
Auth: {spec.auth.enabled} ({spec.auth.strategy})
Features: {', '.join(f.name for f in spec.features)}
Layers:
{chr(10).join(layers_info)}
Files:
{chr(10).join(all_files[:30])}

Write the README.md."""

        # README is prose not JSON — use _call_llm directly
        return self._call_llm(README_PROMPT, user_msg, max_tokens=3000)

    def _write_build_report(
        self,
        project_dir: Path,
        spec: Spec,
        layer_builds: dict[Layer, LayerBuild],
    ) -> None:
        lines = [
            "# Build Report",
            f"Generated: {datetime.now().isoformat()}",
            f"Project: {spec.title}",
            f"App type: {spec.app_type}",
            f"Session: {self._session_id_str()}",
            "",
        ]
        for lb in layer_builds.values():
            lines.append(f"## Layer: {lb.layer}")
            lines.append(f"Files: {len(lb.code.files)}")
            if lb.build_result:
                lines.append(f"Build: {'PASS' if lb.build_result.passed else 'FAIL'}")
            if lb.test_result:
                lines.append(f"Tests: {'PASS' if lb.test_result.passed else 'FAIL'}")
            if lb.review:
                lines.append(f"Review score: {lb.review.score}/10")
            lines.append("")
            for f in lb.code.files:
                lines.append(f"  - `{f.path}`")
            lines.append("")

        lines += [
            "## Run Instructions",
            "```bash",
            "# Docker (recommended)",
            "docker-compose up --build",
            "",
        ]
        for lb in layer_builds.values():
            if lb.code.run_instructions:
                lines.append(f"# {lb.layer}: {lb.code.run_instructions}")
        lines.append("```")

        (project_dir / "BUILD_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    def _session_id_str(self) -> str:
        return self.session_id
