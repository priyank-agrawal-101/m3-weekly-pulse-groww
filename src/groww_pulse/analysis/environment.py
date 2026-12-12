"""Read only known provider keys from a bounded private project .env file."""

import os
from pathlib import Path


def load_model_environment(path: Path) -> None:
    if not path.exists():
        return
    if path.stat().st_size > 65536:
        raise ValueError("ENV_FILE_TOO_LARGE")
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].strip()
        name, separator, value = stripped.partition("=")
        name = name.strip()
        if not separator or name not in {"GROQ_API_KEY", "OPENAI_API_KEY"}:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if value:
            os.environ.setdefault(name, value)
