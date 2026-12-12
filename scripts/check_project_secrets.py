"""Heuristic public-file secret scan; never print matching values."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[A-Z0-9]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{24,}\b"),
)


def main() -> int:
    files = [ROOT / "README.md", ROOT / "pyproject.toml", ROOT / ".env.example"]
    for directory in ("src", "tests", "scripts", "docs", "phase-reports", "config"):
        files.extend(p for p in (ROOT / directory).rglob("*")
                     if p.suffix in {".py", ".md", ".yaml"} and ".local." not in p.name)
    failed = False
    for path in files:
        if any(pattern.search(path.read_text()) for pattern in PATTERNS):
            print(f"POTENTIAL_SECRET: {path.relative_to(ROOT)}")
            failed = True
    print("Secret heuristic check: " + ("FAILED" if failed else "passed"))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
