from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

from .agent import save_json
from .state import ArchitectureRequest


def valid_thread_id(value: str) -> bool:
    try:
        parsed = UUID(value)
        return parsed.version == 4 and str(parsed) == value
    except ValueError:
        return False


def new_session(request: ArchitectureRequest) -> tuple[str, dict]:
    thread_id = str(uuid4())
    base = Path(request.output_directory).expanduser() if request.output_directory else Path.home() / "agentic-cloud-architect"
    base.mkdir(parents=True, exist_ok=True)
    folder = base / f"{datetime.now():%Y-%m-%d_%H-%M-%S-%f}_{thread_id}"
    folder.mkdir()
    data = request.model_dump()
    save_json(folder / "requirements.json", data)
    return thread_id, {"request": data, "output_dir": str(folder.resolve())}
