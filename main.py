#!/usr/bin/env python3
"""
Agent Factory — Multi-agent SaaS software building system.
Works with ANY LLM: Anthropic, OpenAI, Kimi, Gemini, Groq, Ollama, and more.

Usage:
  python main.py build "build a SaaS todo app with auth"
  python main.py build --interactive
  python main.py agents
  python main.py providers
"""
import os
import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

app = typer.Typer(add_completion=False, help="Agent Factory — multi-agent software factory")
console = Console()

BANNER = """
[bold cyan]
    _                    _     ______         _
   / \\   __ _  ___ _ __ | |_  |  ____|_ _  ___| |_ ___  _ __ _   _
  / _ \\ / _` |/ _ \\ '_ \\| __| | |__ / _` |/ __| __/ _ \\| '__| | | |
 / ___ \\ (_| |  __/ | | | |_  |  __| (_| | (__| || (_) | |  | |_| |
/_/   \\_\\__, |\\___|_| |_|\\__| |_|   \\__,_|\\___|\\__\\___/|_|   \\__, |
         |___/                                                  |___/
[/bold cyan]
[dim]  Multi-Agent Software Factory  |  REST API  |  Web SaaS  |  Mobile  |  CLI[/dim]
"""


def _check_config() -> None:
    """Validate API key is set, show active provider."""
    import config
    if not config.API_KEY:
        console.print(f"[red]Error:[/red] API_KEY not set for provider '{config.API_PROVIDER}'.")
        console.print("Copy [cyan].env.example[/cyan] to [cyan].env[/cyan] and fill in your key.")
        raise typer.Exit(1)
    console.print(
        f"  Provider: [cyan]{config.API_PROVIDER}[/cyan]  "
        f"Model: [cyan]{config.MODEL}[/cyan]  "
        f"Base: [dim]{config.BASE_URL or 'default'}[/dim]"
    )


def _run_build(requirement: str) -> None:
    _check_config()
    from core.orchestrator import Orchestrator
    Orchestrator().build(requirement)


@app.command()
def build(
    requirement: str = typer.Argument(None, help="What to build, in plain English"),
    interactive: bool = typer.Option(False, "--interactive", "-i", help="Prompt for requirement"),
):
    """Build any app from a natural language requirement."""
    console.print(BANNER)

    if interactive or not requirement:
        console.print(Panel(
            "[bold]Examples:[/bold]\n"
            "  - Build a SaaS todo app with user auth, projects and tasks\n"
            "  - Build a mobile fitness tracker with workout logging and charts\n"
            "  - Build a REST API for an e-commerce platform\n"
            "  - Build a CLI tool that monitors a folder and logs file changes\n"
            "  - Build a React dashboard that shows real-time analytics",
            title="[cyan]What do you want to build?[/cyan]",
            border_style="cyan",
        ))
        requirement = Prompt.ask("\n[bold cyan]>[/bold cyan]")

    if not requirement or not requirement.strip():
        console.print("[red]No requirement provided.[/red]")
        raise typer.Exit(1)

    _run_build(requirement.strip())


@app.command()
def agents():
    """List all agents in the pipeline."""
    console.print(Panel(
        "[bold]11 Specialist Agents:[/bold]\n\n"
        "  [cyan] 1. Alice[/cyan]   Analyst          Detects app type, writes precise spec\n"
        "  [cyan] 2. Bob[/cyan]     Architect        Designs all layers (backend/frontend/mobile)\n"
        "  [cyan] 3. Carol-B[/cyan] Backend Eng      FastAPI + SQLAlchemy + JWT auth\n"
        "  [cyan] 4. Carol-F[/cyan] Frontend Eng     Next.js 14 App Router + Tailwind\n"
        "  [cyan] 5. Carol-M[/cyan] Mobile Eng       Expo React Native + NativeWind\n"
        "  [cyan] 6. Ivan[/cyan]    Build Validator  Runs npm build / pip install, fixes errors\n"
        "  [cyan] 7. Dave[/cyan]    Reviewer         Multi-layer code review\n"
        "  [cyan] 8. Eve[/cyan]     Tester           pytest + frontend type-check\n"
        "  [cyan] 9. Frank[/cyan]   Debugger         Fixes root causes recursively\n"
        "  [cyan]10. Henry[/cyan]   DevOps           Docker, docker-compose, .env\n"
        "  [cyan]11. Grace[/cyan]   Packager         Final bundle + README + BUILD_REPORT\n\n"
        "[bold]App types:[/bold] rest_api | web_saas | mobile_saas | cli | library\n"
        "[bold]Loops:[/bold]     build(x8) -> review(x6) -> test(x6)  — fully autonomous\n"
        "[bold]Escalation:[/bold] same error 2x -> full layer regeneration",
        title="[cyan]Agent Factory Pipeline[/cyan]",
        border_style="cyan",
    ))


@app.command()
def providers():
    """List all supported LLM providers and how to configure them."""
    t = Table(title="Supported LLM Providers", border_style="cyan")
    t.add_column("Provider", style="cyan")
    t.add_column("API_PROVIDER=")
    t.add_column("BASE_URL")
    t.add_column("Example MODEL")

    rows = [
        ("Anthropic (Claude)", "anthropic", "(leave blank)", "claude-sonnet-4-6"),
        ("OpenAI (GPT)",       "openai",    "https://api.openai.com/v1", "gpt-4o"),
        ("Kimi (Moonshot)",    "kimi",      "https://api.moonshot.cn/v1", "moonshot-v1-128k"),
        ("Google Gemini",      "gemini",    "https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-2.0-flash"),
        ("Groq",               "groq",      "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
        ("DeepSeek",           "deepseek",  "https://api.deepseek.com/v1", "deepseek-chat"),
        ("Mistral",            "mistral",   "https://api.mistral.ai/v1", "mistral-large-latest"),
        ("Together AI",        "together",  "https://api.together.xyz/v1", "meta-llama/Llama-3.3-70B-Instruct-Turbo"),
        ("Ollama (local)",     "ollama",    "http://localhost:11434/v1", "llama3.2"),
        ("LM Studio (local)",  "lmstudio",  "http://localhost:1234/v1", "your-local-model"),
        ("Cerebras",           "cerebras",  "https://api.cerebras.ai/v1", "llama3.1-70b"),
        ("Azure OpenAI",       "azure",     "https://YOUR.openai.azure.com/openai/deployments/MODEL/", "gpt-4o"),
    ]
    for row in rows:
        t.add_row(*row)

    console.print()
    console.print(t)
    console.print()
    console.print(Panel(
        "[bold]To switch provider:[/bold]\n"
        "  1. Open [cyan].env[/cyan]\n"
        "  2. Set [cyan]API_PROVIDER[/cyan], [cyan]API_KEY[/cyan], [cyan]BASE_URL[/cyan], [cyan]MODEL[/cyan]\n"
        "  3. Run [cyan]python main.py build 'your idea'[/cyan]\n\n"
        "[bold]Example (.env for Groq):[/bold]\n"
        "  API_PROVIDER=groq\n"
        "  API_KEY=gsk_your_key_here\n"
        "  BASE_URL=https://api.groq.com/openai/v1\n"
        "  MODEL=llama-3.3-70b-versatile\n\n"
        "[bold]Example (.env for Ollama — free, local):[/bold]\n"
        "  API_PROVIDER=ollama\n"
        "  API_KEY=ollama\n"
        "  BASE_URL=http://localhost:11434/v1\n"
        "  MODEL=llama3.2",
        title="[cyan]How to configure[/cyan]",
        border_style="cyan",
    ))


if __name__ == "__main__":
    app()
