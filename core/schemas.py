from __future__ import annotations
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class AppType(str, Enum):
    REST_API    = "rest_api"      # FastAPI only
    WEB_SAAS    = "web_saas"      # Next.js 14 + FastAPI
    MOBILE_SAAS = "mobile_saas"   # Expo React Native + FastAPI
    FULLSTACK   = "fullstack"     # Next.js + FastAPI (alias)
    CLI         = "cli"           # Python CLI
    LIBRARY     = "library"       # Python package


class Layer(str, Enum):
    BACKEND  = "backend"
    FRONTEND = "frontend"
    MOBILE   = "mobile"
    DEVOPS   = "devops"


class AgentRole(str, Enum):
    ANALYST          = "analyst"
    ARCHITECT        = "architect"
    BACKEND_ENGINEER = "backend_engineer"
    FRONTEND_ENGINEER = "frontend_engineer"
    MOBILE_ENGINEER  = "mobile_engineer"
    REVIEWER         = "reviewer"
    TESTER           = "tester"
    DEBUGGER         = "debugger"
    DEVOPS           = "devops"
    BUILD_VALIDATOR  = "build_validator"
    PACKAGER         = "packager"


class MessageType(str, Enum):
    REQUIREMENT  = "requirement"
    SPEC         = "spec"
    ARCHITECTURE = "architecture"
    CODE         = "code"
    REVIEW       = "review"
    TEST_RESULT  = "test_result"
    BUILD_RESULT = "build_result"
    FIXED_CODE   = "fixed_code"
    FINAL_OUTPUT = "final_output"


class Message(BaseModel):
    type: MessageType
    from_agent: AgentRole | str
    to_agent: AgentRole | str
    content: Any
    iteration: int = 0


# ── Tech & Spec models ────────────────────────────────────────────────────────

class TechStack(BaseModel):
    language: str
    framework: str = "none"
    database: str = "sqlite"
    additional: list[str] = Field(default_factory=list)


class Feature(BaseModel):
    id: str
    name: str
    description: str
    priority: str = "must"


class APIEndpoint(BaseModel):
    method: str
    path: str
    description: str
    request: dict = Field(default_factory=dict)
    response: dict = Field(default_factory=dict)


class DataModel(BaseModel):
    name: str
    fields: list[dict] = Field(default_factory=list)


class AuthConfig(BaseModel):
    enabled: bool = False
    strategy: str = "jwt"        # jwt | session | oauth
    providers: list[str] = Field(default_factory=list)  # google, github


class Spec(BaseModel):
    project_name: str
    title: str
    description: str
    app_type: AppType = AppType.REST_API
    tech_stack: TechStack
    auth: AuthConfig = Field(default_factory=AuthConfig)
    features: list[Feature] = Field(default_factory=list)
    api_endpoints: list[APIEndpoint] = Field(default_factory=list)
    data_models: list[DataModel] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)


# ── Architecture models ───────────────────────────────────────────────────────

class LayerArchitecture(BaseModel):
    layer: Layer
    file_structure: list[str] = Field(default_factory=list)
    components: list[dict] = Field(default_factory=list)
    setup_commands: list[str] = Field(default_factory=list)
    run_command: str = ""
    notes: str = ""


class Architecture(BaseModel):
    overview: str
    layers: list[LayerArchitecture] = Field(default_factory=list)
    tech_decisions: list[dict] = Field(default_factory=list)
    implementation_notes: str = ""

    # Convenience: flat file structure for backward compat
    @property
    def file_structure(self) -> list[str]:
        files = []
        for layer in self.layers:
            files.extend(layer.file_structure)
        return files

    @property
    def setup_commands(self) -> list[str]:
        cmds = []
        for layer in self.layers:
            cmds.extend(layer.setup_commands)
        return cmds


# ── Code models ───────────────────────────────────────────────────────────────

class FileBlob(BaseModel):
    path: str
    content: str
    description: str = ""


class CodeOutput(BaseModel):
    layer: Layer = Layer.BACKEND
    files: list[FileBlob] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    run_instructions: str = ""
    notes: str = ""


# ── Review models ─────────────────────────────────────────────────────────────

class ReviewIssue(BaseModel):
    file: str
    severity: str   # critical | major | minor
    description: str
    fix: str


class ReviewReport(BaseModel):
    layer: Layer = Layer.BACKEND
    passed: bool
    score: int
    issues: list[ReviewIssue] = Field(default_factory=list)
    feedback: str
    revised_files: list[FileBlob] = Field(default_factory=list)


# ── Build validation models ───────────────────────────────────────────────────

class BuildResult(BaseModel):
    layer: Layer
    passed: bool
    output: str = ""
    errors: list[str] = Field(default_factory=list)
    fixed_files: list[FileBlob] = Field(default_factory=list)


# ── Test models ───────────────────────────────────────────────────────────────

class TestResult(BaseModel):
    layer: Layer = Layer.BACKEND
    passed: bool
    test_files: list[FileBlob] = Field(default_factory=list)
    output: str = ""
    failures: list[str] = Field(default_factory=list)
    coverage_note: str = ""


# ── Layer build container ─────────────────────────────────────────────────────

class LayerBuild(BaseModel):
    """Complete build state for one layer (backend/frontend/mobile)."""
    layer: Layer
    code: CodeOutput
    build_result: BuildResult | None = None
    review: ReviewReport | None = None
    test_result: TestResult | None = None
