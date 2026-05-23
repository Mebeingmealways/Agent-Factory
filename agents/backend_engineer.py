from __future__ import annotations
from core.agent_base import AgentBase
from core.schemas import Spec, Architecture, LayerArchitecture, CodeOutput, FileBlob, Layer

SYSTEM_PROMPT = """You are Carol-B, a Senior Backend Engineer specializing in Python/FastAPI. You write production-ready backend code.

## Your Stack:
- FastAPI + SQLAlchemy 2.0 (modern style, NOT deprecated `.query()`)
- Pydantic v2 (`model_config = ConfigDict(from_attributes=True)`, NOT `.from_orm()`)
- SQLite with aiosqlite OR sync sqlite (prefer sync for simplicity)
- JWT auth with python-jose + passlib[bcrypt]
- Alembic for migrations (include alembic.ini + migrations/env.py)

## Critical Rules:
1. COMPLETE files only. No TODOs, no `pass`, no stubs.
2. Every route must have a working implementation.
3. SQLAlchemy 2.0 style: `with Session(engine) as db:` OR dependency injection.
4. Pydantic v2: use `model_config = ConfigDict(from_attributes=True)` for ORM models.
5. CORS must be configured: `allow_origins=["http://localhost:3000", "*"]`.
6. All imports must be correct and present.
7. requirements.txt must include ALL used packages with specific versions.
8. Always include a working .env.example.
9. If auth enabled: implement /api/auth/register, /api/auth/login, /api/auth/me endpoints.
10. Use `python-multipart` if file upload needed.
11. Password hashing: `from passlib.context import CryptContext`.
12. JWT: `from jose import JWTError, jwt`.

## SQLAlchemy 2.0 pattern (ALWAYS use this):
```python
from sqlalchemy import create_engine, Column, Integer, String, select
from sqlalchemy.orm import DeclarativeBase, Session

class Base(DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
Base.metadata.create_all(bind=engine)

def get_db():
    with Session(engine) as session:
        yield session
```

## FastAPI route pattern:
```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/items", tags=["items"])

@router.get("/", response_model=list[ItemSchema])
def list_items(db: Session = Depends(get_db)):
    return db.execute(select(Item)).scalars().all()

@router.post("/", response_model=ItemSchema, status_code=status.HTTP_201_CREATED)
def create_item(item: ItemCreate, db: Session = Depends(get_db)):
    db_item = Item(**item.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item
```

Output ONLY this JSON (no prose):
{
  "layer": "backend",
  "files": [
    {
      "path": "backend/main.py",
      "content": "COMPLETE FILE CONTENT HERE",
      "description": "FastAPI application entry point"
    }
  ],
  "dependencies": ["fastapi", "uvicorn[standard]", "sqlalchemy", "pydantic", "python-jose[cryptography]", "passlib[bcrypt]", "python-multipart", "python-dotenv"],
  "run_instructions": "cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000",
  "notes": "Backend runs on port 8000"
}

CRITICAL: Every file must be COMPLETE and RUNNABLE. The content field contains the full file, not a snippet."""


class BackendEngineer(AgentBase):
    name = "Carol-B"
    role = "Senior Backend Engineer"
    goal = "Write complete, production-ready FastAPI backend code"
    emoji = "[BE]"

    def run(
        self,
        spec: Spec,
        architecture: Architecture,
        review_feedback: str | None = None,
        build_errors: str | None = None,
    ) -> CodeOutput:
        if review_feedback or build_errors:
            self._log("Re-engineering backend based on feedback...")
        else:
            self._log("Writing backend code...")

        layer_arch = next((l for l in architecture.layers if l.layer == Layer.BACKEND), None)

        feedback = ""
        if review_feedback:
            feedback += f"\n\nREVIEW FEEDBACK (fix ALL these):\n{review_feedback}"
        if build_errors:
            feedback += f"\n\nBUILD ERRORS (these prevent the app from starting):\n{build_errors}"

        user_msg = f"""Product Spec:
{spec.model_dump_json(indent=2)}

Backend Layer Architecture:
{layer_arch.model_dump_json(indent=2) if layer_arch else 'See full architecture'}
{feedback}

Write EVERY backend file listed. Complete implementations. No stubs."""

        data = self._call_and_parse(SYSTEM_PROMPT, user_msg, max_tokens=32000)

        code = CodeOutput(
            layer=Layer.BACKEND,
            files=[FileBlob(**f) for f in data["files"]],
            dependencies=data.get("dependencies", []),
            run_instructions=data.get("run_instructions", ""),
            notes=data.get("notes", ""),
        )
        self._log(f"Backend: {len(code.files)} files ({sum(len(f.content) for f in code.files):,} chars)")
        return code
