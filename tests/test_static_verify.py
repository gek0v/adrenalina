"""Unit tests for scripts/static_verify.py (real workspace + synthetic failures)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import static_verify  # noqa: E402


def _seed_valid_repo(root: Path) -> None:
    (root / "AGENTS.md").write_text("# AGENTS\nShort router.\n", encoding="utf-8")
    agents_dir = root / "agents"
    agents_dir.mkdir(parents=True, exist_ok=True)
    (agents_dir / "decisions.tsv").write_text(
        f"{static_verify.DECISIONS_HEADER}\n"
        "2026-12-25\tDEC-001\tinit\ttest decision\tunit test\tdev\taccepted\n",
        encoding="utf-8",
    )


class StaticVerifyTests(unittest.TestCase):
    def test_real_workspace_passes(self) -> None:
        errors = static_verify.run_checks(REPO_ROOT)
        self.assertEqual(errors, [], f"Expected zero errors, got: {errors}")

    def test_agents_line_budget_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_valid_repo(root)
            (root / "AGENTS.md").write_text("\n".join(["line"] * 65), encoding="utf-8")
            errors = static_verify.run_checks(root)
            self.assertTrue(any("AGENTS.md exceeds line budget" in e for e in errors))

    def test_decisions_bad_header_and_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_valid_repo(root)
            (root / "agents" / "decisions.tsv").write_text(
                "bad\theader\n", encoding="utf-8"
            )
            errors = static_verify.run_checks(root)
            self.assertTrue(any("header must be exactly" in e for e in errors))

            (root / "agents" / "decisions.tsv").write_text(
                f"{static_verify.DECISIONS_HEADER}\n"
                "25-12-2026\tDEC-001\tinit\tbad date\tev\tdev\taccepted\n",
                encoding="utf-8",
            )
            errors = static_verify.run_checks(root)
            self.assertTrue(any("invalid date format" in e for e in errors))

    def test_env_file_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_valid_repo(root)
            (root / ".env").write_text("SECRET=123\n", encoding="utf-8")
            errors = static_verify.run_checks(root)
            self.assertTrue(any("Forbidden env file" in e for e in errors))

    def test_loc_limit_violation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_valid_repo(root)
            (root / "big.py").write_text("\n".join(["x = 1"] * 601), encoding="utf-8")
            errors = static_verify.run_checks(root)
            self.assertTrue(any("exceeds 600 LOC limit" in e for e in errors))

    def test_unsafe_js_and_rust_unwrap_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_valid_repo(root)
            (root / "app.ts").write_text("el.innerHTML = data;\n", encoding="utf-8")
            (root / "main.rs").write_text("fn f() { Some(1).unwrap(); }\n", encoding="utf-8")
            errors = static_verify.run_checks(root)
            self.assertTrue(any("innerHTML" in e for e in errors))
            self.assertTrue(any(".unwrap()" in e for e in errors))

    def test_broken_markdown_link_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_valid_repo(root)
            (root / "README.md").write_text("[missing](docs/nope.md)\n", encoding="utf-8")
            errors = static_verify.run_checks(root)
            self.assertTrue(any("Broken relative markdown link" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
