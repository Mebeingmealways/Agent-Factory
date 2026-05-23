from __future__ import annotations
import uuid
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule

from .message_bus import MessageBus
from .schemas import (
    AppType, Layer, Spec, Architecture, CodeOutput, LayerBuild,
    BuildResult, TestResult,
)
from agents.analyst import Analyst
from agents.architect import Architect
from agents.backend_engineer import BackendEngineer
from agents.frontend_engineer import FrontendEngineer
from agents.mobile_engineer import MobileEngineer
from agents.reviewer import Reviewer
from agents.tester import Tester
from agents.debugger import Debugger
from agents.devops import DevOps
from agents.build_validator import BuildValidator
from agents.packager import Packager
import config

console = Console()

# ── Formatting helpers ────────────────────────────────────────────────────────

def _stage(label: str) -> None:
    console.print()
    console.print(Rule(f">> {label}", style="bold cyan"))

def _ok(msg: str)   -> None: console.print(f"  [green]{msg}[/green]")
def _warn(msg: str) -> None: console.print(f"  [yellow]{msg}[/yellow]")
def _err(msg: str)  -> None: console.print(f"  [red]{msg}[/red]")
def _info(msg: str) -> None: console.print(f"  [dim]{msg}[/dim]")
def _attempt(loop: str, n: int, total: int) -> None:
    console.print(f"  [yellow]{loop} — attempt {n}/{total}[/yellow]")


class Orchestrator:
    def __init__(self):
        self.session_id    = str(uuid.uuid4())[:8]
        self.bus           = MessageBus()
        self.analyst       = Analyst(self.session_id)
        self.architect     = Architect(self.session_id)
        self.backend_eng   = BackendEngineer(self.session_id)
        self.frontend_eng  = FrontendEngineer(self.session_id)
        self.mobile_eng    = MobileEngineer(self.session_id)
        self.reviewer      = Reviewer(self.session_id)
        self.tester        = Tester(self.session_id)
        self.debugger      = Debugger(self.session_id)
        self.devops        = DevOps(self.session_id)
        self.validator     = BuildValidator(self.session_id)
        self.packager      = Packager(self.session_id)

    # ── Engineer router ───────────────────────────────────────────────────────

    def _engineer(self, layer: Layer):
        return {
            Layer.BACKEND:  self.backend_eng,
            Layer.FRONTEND: self.frontend_eng,
            Layer.MOBILE:   self.mobile_eng,
        }[layer]

    def _generate_layer(
        self,
        layer: Layer,
        spec: Spec,
        architecture: Architecture,
        review_feedback: str | None = None,
        build_errors: str | None = None,
    ) -> CodeOutput:
        return self._engineer(layer).run(
            spec, architecture,
            review_feedback=review_feedback,
            build_errors=build_errors,
        )

    # ── Build validation loop — never gives up ────────────────────────────────

    def _validate_until_pass(
        self, lb: LayerBuild, spec: Spec, arch: Architecture
    ) -> LayerBuild:
        if lb.layer == Layer.DEVOPS:
            return lb

        prev_errors: list[str] = []
        consecutive_same = 0

        for attempt in range(1, config.HARD_MAX_BUILD + 1):
            _attempt(f"Build validation [{lb.layer}]", attempt, config.HARD_MAX_BUILD)

            result = self.validator.validate(lb.code)
            lb.build_result = result

            if result.passed:
                _ok(f"[{lb.layer}] build validated OK (attempt {attempt})")
                return lb

            # Show errors
            for e in result.errors[:3]:
                _err(f"  {e[:120]}")

            # Detect if errors are identical (stuck) → escalate to full regen
            if result.errors == prev_errors:
                consecutive_same += 1
            else:
                consecutive_same = 0
            prev_errors = list(result.errors)

            if consecutive_same >= config.ESCALATE_AFTER:
                _warn(f"[{lb.layer}] Same errors {consecutive_same}x — escalating to full regeneration")
                lb.code = self._generate_layer(
                    lb.layer, spec, arch,
                    build_errors="\n".join(result.errors),
                )
                consecutive_same = 0
            else:
                # Targeted fix via build validator's LLM
                lb.code = self.validator.fix_errors(lb.code, result)

        # Hard ceiling hit — this is exceptional and should almost never happen
        _warn(f"[{lb.layer}] Build ceiling ({config.HARD_MAX_BUILD}) hit. Continuing with best effort.")
        return lb

    # ── Code review loop — never gives up ────────────────────────────────────

    def _review_until_pass(
        self, lb: LayerBuild, spec: Spec, arch: Architecture
    ) -> LayerBuild:
        if lb.layer == Layer.DEVOPS:
            return lb

        prev_feedback = ""
        consecutive_same = 0

        for attempt in range(1, config.HARD_MAX_REVIEW + 1):
            _attempt(f"Code review [{lb.layer}]", attempt, config.HARD_MAX_REVIEW)

            review = self.reviewer.run(spec, arch, lb.code)
            lb.review = review

            if review.passed:
                _ok(f"[{lb.layer}] review passed — score {review.score}/10 (attempt {attempt})")
                return lb

            _warn(f"[{lb.layer}] review score {review.score}/10 — {len(review.issues)} issues")
            for issue in review.issues[:2]:
                _err(f"  [{issue.severity}] {issue.description[:80]}")

            # Detect stuck loop
            if review.feedback == prev_feedback:
                consecutive_same += 1
            else:
                consecutive_same = 0
            prev_feedback = review.feedback

            if consecutive_same >= config.ESCALATE_AFTER:
                _warn(f"[{lb.layer}] Review stuck — full regeneration with feedback")
                lb.code = self._generate_layer(
                    lb.layer, spec, arch,
                    review_feedback=review.feedback,
                )
                consecutive_same = 0
            elif review.revised_files:
                # Reviewer fixed it inline — apply those fixes
                lb.code.files = review.revised_files
            else:
                lb.code = self._generate_layer(
                    lb.layer, spec, arch,
                    review_feedback=review.feedback,
                )

        _warn(f"[{lb.layer}] Review ceiling ({config.HARD_MAX_REVIEW}) hit. Continuing.")
        return lb

    # ── Test + debug loop — never gives up ───────────────────────────────────

    def _test_until_pass(self, lb: LayerBuild, spec: Spec) -> LayerBuild:
        if lb.layer == Layer.DEVOPS:
            lb.test_result = TestResult(layer=lb.layer, passed=True)
            return lb

        prev_failures: list[str] = []
        consecutive_same = 0

        for attempt in range(1, config.HARD_MAX_TEST + 1):
            _attempt(f"Testing [{lb.layer}]", attempt, config.HARD_MAX_TEST)

            test_result = self.tester.run(spec, lb.code)
            lb.test_result = test_result

            if test_result.passed:
                _ok(f"[{lb.layer}] all tests passed (attempt {attempt})")
                return lb

            _warn(f"[{lb.layer}] tests failing — {len(test_result.failures)} failures")
            for f in test_result.failures[:3]:
                _err(f"  {f[:100]}")

            # Detect stuck loop
            if test_result.failures == prev_failures:
                consecutive_same += 1
            else:
                consecutive_same = 0
            prev_failures = list(test_result.failures)

            if consecutive_same >= config.ESCALATE_AFTER:
                _warn(f"[{lb.layer}] Debugger stuck — re-validating and re-reviewing before next debug")
                # Reset state: re-validate the current code, then debug fresh
                validate_result = self.validator.validate(lb.code)
                if not validate_result.passed:
                    lb.code = self.validator.fix_errors(lb.code, validate_result)
                consecutive_same = 0

            lb.code = self.debugger.run(lb.code, test_result)

        _warn(f"[{lb.layer}] Test ceiling ({config.HARD_MAX_TEST}) hit. Continuing with best effort.")
        return lb

    # ── Layer pipeline ────────────────────────────────────────────────────────

    def _run_layer_pipeline(
        self, layer: Layer, spec: Spec, arch: Architecture
    ) -> LayerBuild:
        """Build → Validate → Review → Test for one layer. All loops are recursive."""
        # 1. Generate
        code = self._generate_layer(layer, spec, arch)
        lb = LayerBuild(layer=layer, code=code)

        # 2. Build validation (recursive until passes)
        lb = self._validate_until_pass(lb, spec, arch)

        # 3. Code review (recursive until passes)
        lb = self._review_until_pass(lb, spec, arch)

        # 4. Re-validate after review changes
        if lb.review and not lb.review.passed and lb.build_result:
            lb = self._validate_until_pass(lb, spec, arch)

        # 5. Tests (recursive until passes)
        lb = self._test_until_pass(lb, spec)

        return lb

    # ── App type → layers ─────────────────────────────────────────────────────

    def _layers_for(self, app_type: AppType) -> list[Layer]:
        return {
            AppType.REST_API:     [Layer.BACKEND],
            AppType.WEB_SAAS:    [Layer.BACKEND, Layer.FRONTEND],
            AppType.FULLSTACK:   [Layer.BACKEND, Layer.FRONTEND],
            AppType.MOBILE_SAAS: [Layer.BACKEND, Layer.MOBILE],
            AppType.CLI:         [Layer.BACKEND],
            AppType.LIBRARY:     [Layer.BACKEND],
        }.get(app_type, [Layer.BACKEND])

    # ── Main entry ────────────────────────────────────────────────────────────

    def build(self, requirement: str) -> Path:
        start = time.time()
        console.print()
        console.print(Panel(
            f"[bold white]{requirement}[/bold white]",
            title="[cyan]New Build Request[/cyan]",
            border_style="cyan",
        ))
        console.print(f"  Session: [dim]{self.session_id}[/dim]")

        # ── 1. Analysis ───────────────────────────────────────────────────────
        _stage("1/6 -- Requirement Analysis")
        spec: Spec = self.analyst.run(requirement)
        console.print(Panel(
            f"[bold]{spec.title}[/bold]\n{spec.description}\n"
            f"Type: [cyan]{spec.app_type}[/cyan]  "
            f"Auth: {spec.auth.enabled}  "
            f"Features: {len(spec.features)}",
            border_style="blue",
        ))

        # ── 2. Architecture ───────────────────────────────────────────────────
        _stage("2/6 -- System Architecture")
        arch: Architecture = self.architect.run(spec)
        total_planned = sum(len(l.file_structure) for l in arch.layers)
        _ok(f"{len(arch.layers)} layer(s), {total_planned} files planned")
        for la in arch.layers:
            _info(f"  [{la.layer}] {len(la.file_structure)} files — {la.run_command}")

        # ── 3-5. Engineering + Validate + Review + Test (parallel per layer) ──
        layers = self._layers_for(spec.app_type)
        _stage(f"3-5/6 -- Build, Validate, Review, Test ({len(layers)} layer(s) in parallel)")
        _info(f"Layers: {[l.value for l in layers]}")
        _info("Each layer runs: generate -> validate -> review -> test (recursive until all pass)")

        layer_builds: dict[Layer, LayerBuild] = {}

        if len(layers) > 1:
            with ThreadPoolExecutor(max_workers=len(layers)) as ex:
                futures = {
                    ex.submit(self._run_layer_pipeline, l, spec, arch): l
                    for l in layers
                }
                for fut in as_completed(futures):
                    lb = fut.result()
                    layer_builds[lb.layer] = lb
                    tests_ok = lb.test_result.passed if lb.test_result else True
                    build_ok = lb.build_result.passed if lb.build_result else True
                    review_ok = lb.review.passed if lb.review else True
                    _ok(f"[{lb.layer}] complete — build:{build_ok} review:{review_ok} tests:{tests_ok} ({len(lb.code.files)} files)")
        else:
            lb = self._run_layer_pipeline(layers[0], spec, arch)
            layer_builds[lb.layer] = lb

        # ── 6. DevOps + Package ───────────────────────────────────────────────
        _stage("6/6 -- DevOps + Packaging")
        all_code = [lb.code for lb in layer_builds.values()]
        devops_code = self.devops.run(spec, all_code)
        layer_builds[Layer.DEVOPS] = LayerBuild(
            layer=Layer.DEVOPS,
            code=devops_code,
            test_result=TestResult(layer=Layer.DEVOPS, passed=True),
        )

        output_path = self.packager.run(spec, arch, layer_builds)

        # ── Summary ───────────────────────────────────────────────────────────
        elapsed = int(time.time() - start)
        total_files = sum(len(lb.code.files) for lb in layer_builds.values())
        build_ok = all(lb.build_result.passed for lb in layer_builds.values() if lb.build_result)
        tests_ok = all(lb.test_result.passed for lb in layer_builds.values() if lb.test_result)

        console.print()
        console.print(Panel(
            f"[bold green]Build complete![/bold green]\n\n"
            f"App type:  [cyan]{spec.app_type}[/cyan]\n"
            f"Output:    [cyan]{output_path}[/cyan]\n"
            f"Files:     {total_files}\n"
            f"Layers:    {', '.join(l.value for l in layer_builds)}\n"
            f"Build OK:  {'[green]yes[/green]' if build_ok else '[yellow]partial[/yellow]'}\n"
            f"Tests OK:  {'[green]yes[/green]' if tests_ok else '[yellow]partial[/yellow]'}\n"
            f"Time:      {elapsed}s\n"
            f"Session:   {self.session_id}",
            title="[green]Done[/green]",
            border_style="green",
        ))

        console.print()
        console.print("[bold]To run:[/bold]")
        for lb in layer_builds.values():
            if lb.code.run_instructions:
                console.print(f"  [{lb.layer.value}] {lb.code.run_instructions}")
        if spec.app_type in (AppType.WEB_SAAS, AppType.FULLSTACK, AppType.MOBILE_SAAS):
            console.print(f"  [docker] cd {output_path} && docker-compose up --build")

        return output_path
