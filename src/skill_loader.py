from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_skill(name: str) -> str:
    allowed = {
        "requirements": "01-requirements-discovery",
        "evaluation": "02-waf-evaluator",
        "specialist": "06-provider-specialist",
        "design": "03-provider-architect",
        "diagram": "04-diagram-generator",
        "terraform": "05-terraform-iac",
    }
    return (ROOT / ".github" / "skills" / allowed[name] / "SKILL.md").read_text(encoding="utf-8")
