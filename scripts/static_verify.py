"""Zero-dependency deterministic static verifier for aim-coach-ml (pstack)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

AGENTS_MAX_LINES = 60
AGENTS_MAX_BYTES = 4500
MAX_FILE_LINES = 600
DECISIONS_HEADER = "date\tid\tphase\tdecision\tevidence\towner\tstatus"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

IGNORE_DIRS = {
    ".git",
    ".blood",
    "node_modules",
    "target",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    "assets",
    "data",
}

TEXT_EXTENSIONS = {
    ".blood",
    ".c",
    ".h",
    ".py",
    ".ps1",
    ".sh",
    ".rs",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".json",
    ".toml",
    ".yaml",
    ".yml",
    ".md",
    ".tsv",
}

SECRET_PATTERNS = (
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key pattern"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "Private key block"),
    (re.compile(r"ghp_[A-Za-z0-9]{36}"), "GitHub personal access token"),
    (re.compile(r"sk-[A-Za-z0-9]{32,}"), "API secret key pattern"),
)

UNSAFE_JS_PATTERNS = (
    (re.compile(r"\bdangerouslySetInnerHTML\b"), "dangerouslySetInnerHTML"),
    (re.compile(r"\.innerHTML\s*="), "innerHTML assignment"),
    (re.compile(r"\beval\s*\("), "eval() call"),
)

RUST_UNWRAP_RE = re.compile(r"\.unwrap\s*\(")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]+)?\)")


def iter_repo_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel_parts = path.relative_to(root).parts
        if any(part in IGNORE_DIRS for part in rel_parts):
            continue
        files.append(path)
    return sorted(files)


def check_agents_budget(root: Path) -> list[str]:
    errors: list[str] = []
    agents_file = root / "AGENTS.md"
    if not agents_file.is_file():
        return ["Missing AGENTS.md"]
    raw = agents_file.read_bytes()
    if len(raw) > AGENTS_MAX_BYTES:
        errors.append(
            f"AGENTS.md exceeds byte budget: {len(raw)} > {AGENTS_MAX_BYTES}"
        )
    lines = raw.decode("utf-8", errors="replace").splitlines()
    if len(lines) > AGENTS_MAX_LINES:
        errors.append(
            f"AGENTS.md exceeds line budget: {len(lines)} > {AGENTS_MAX_LINES}"
        )
    return errors


def check_decisions_tsv(root: Path) -> list[str]:
    errors: list[str] = []
    decisions_file = root / "agents" / "decisions.tsv"
    if not decisions_file.is_file():
        return ["Missing agents/decisions.tsv"]
    lines = [
        line
        for line in decisions_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not lines or lines[0] != DECISIONS_HEADER:
        return [f"agents/decisions.tsv header must be exactly: {DECISIONS_HEADER!r}"]
    for idx, line in enumerate(lines[1:], start=2):
        cols = line.split("\t")
        if len(cols) != 7:
            errors.append(
                f"agents/decisions.tsv:{idx}: expected 7 tab-separated columns, got {len(cols)}"
            )
            continue
        if not DATE_RE.match(cols[0]):
            errors.append(
                f"agents/decisions.tsv:{idx}: invalid date format {cols[0]!r} (expected YYYY-MM-DD)"
            )
    return errors


def check_env_files(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    for path in files:
        name = path.name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            rel = path.relative_to(root).as_posix()
            errors.append(f"Forbidden env file committed: {rel}")
    return errors


def check_file_contents(files: list[Path], root: Path) -> list[str]:
    errors: list[str] = []
    for path in files:
        if path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        rel = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        line_count = len(text.splitlines())
        if line_count > MAX_FILE_LINES:
            errors.append(
                f"File exceeds {MAX_FILE_LINES} LOC limit: {rel} ({line_count} lines)"
            )

        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                errors.append(f"Potential secret ({label}) in {rel}")

        suffix = path.suffix.lower()
        if suffix in {".js", ".jsx", ".ts", ".tsx"}:
            for pattern, label in UNSAFE_JS_PATTERNS:
                if pattern.search(text):
                    errors.append(f"Unsafe pattern ({label}) in {rel}")

        if suffix == ".rs" and "tests" not in path.parts:
            if RUST_UNWRAP_RE.search(text):
                errors.append(f"Disallowed .unwrap() in production Rust file: {rel}")

        if suffix == ".md":
            for match in MD_LINK_RE.finditer(text):
                target = match.group(1)
                if target.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    errors.append(f"Broken relative markdown link in {rel}: {target}")
    return errors


def run_checks(root: Path) -> list[str]:
    files = iter_repo_files(root)
    errors: list[str] = []
    errors.extend(check_agents_budget(root))
    errors.extend(check_decisions_tsv(root))
    errors.extend(check_env_files(files, root))
    errors.extend(check_file_contents(files, root))
    return errors


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parents[1]
    errors = run_checks(root)
    if errors:
        print(f"STATIC VERIFY FAILED ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(f"STATIC VERIFY OK ({root.name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
