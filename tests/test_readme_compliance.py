"""Compliance tests for README.md and README.pt-BR.md claims, quickstart, and legal notices."""

import pathlib
import re
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
README_EN = REPO_ROOT / "README.md"
README_PT = REPO_ROOT / "README.pt-BR.md"
README_DOCS: tuple[tuple[str, pathlib.Path], ...] = (
    ("README.md", README_EN),
    ("README.pt-BR.md", README_PT),
)


class TestReadmeCompliance(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.texts = {
            name: path.read_text(encoding="utf-8")
            for name, path in README_DOCS
        }

    def test_no_unverified_60_80_claims(self) -> None:
        forbidden_pattern = re.compile(r"60\s*[–—-]\s*80\s*%")
        for name, text in self.texts.items():
            with self.subTest(readme=name):
                self.assertNotIn("60–80%", text)
                self.assertNotIn("60-80%", text)
                self.assertIsNone(
                    forbidden_pattern.search(text),
                    msg=f"{name} must not contain unverified 60-80% claims",
                )

    def test_benchmark_reference_and_modeled_numbers_present(self) -> None:
        required_tokens = (
            "docs/benchmarks/BENCHMARK-v0.1.md",
            "benchmarks/run_benchmark.py",
            "960,050",
            "813,800",
            "15.2%",
            "$1.8629",
            "$0.5562",
            "$1.3067",
            "70.1%",
        )
        for name, text in self.texts.items():
            for token in required_tokens:
                with self.subTest(readme=name, token=token):
                    self.assertIn(token, text)

    def test_quickstart_install_check_uninstall_and_dry_run(self) -> None:
        required_flags = (
            "--dry-run",
            "--check",
            "./install.sh --uninstall --all",
            ".bak",
            "3.10",
        )
        bare_uninstall_pattern = re.compile(
            r"\./install\.sh\s+--uninstall(?!\s+--(?:all|antigravity|claude-code|codex|opencode)\b)"
        )
        for name, text in self.texts.items():
            for flag in required_flags:
                with self.subTest(readme=name, flag=flag):
                    self.assertIn(flag, text)
            with self.subTest(readme=name, check="no_bare_uninstall"):
                self.assertIsNone(
                    bare_uninstall_pattern.search(text),
                    msg=f"{name} must not contain bare ./install.sh --uninstall without a target flag",
                )

    def test_opt_in_security_note_present(self) -> None:
        for name, text in self.texts.items():
            with self.subTest(readme=name):
                self.assertIn("allow_suggested_test_cmd", text)
                self.assertIn("shell=False", text)

    def test_when_not_to_use_section_present(self) -> None:
        self.assertIn("## When NOT to Use", self.texts["README.md"])
        self.assertIn("## Quando NÃO usar", self.texts["README.pt-BR.md"])
        self.assertNotIn("pipeline security blocklist", self.texts["README.md"].lower())
        self.assertNotIn(
            "lista de bloqueio de segurança do pipeline",
            self.texts["README.pt-BR.md"].lower(),
        )

    def test_official_repo_vs_forks_and_release_checksums(self) -> None:
        for name, text in self.texts.items():
            with self.subTest(readme=name):
                self.assertIn("nailtonoliveira/goat-orcs", text)
                self.assertIn("VERSION", text)
                self.assertIn("SHA256SUMS", text)

    def test_rebrand_headings_version_changelog_and_badges(self) -> None:
        self.assertRegex(
            self.texts["README.md"],
            r"(?m)^# goat-orcs — Smart Quota & Multi-Agent Orchestrator$",
        )
        version_text = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version_text, r"^\d+\.\d+\.\d+$")

        self.assertIn("formerly Quota Router", self.texts["README.md"])
        self.assertIn(f"v{version_text}", self.texts["README.md"])
        self.assertNotIn("for release v0.1.0", self.texts["README.md"])

        self.assertRegex(
            self.texts["README.pt-BR.md"],
            r"(?m)^# goat-orcs — Orquestração inteligente de cota e agentes de IA$",
        )
        self.assertIn("anteriormente Quota Router", self.texts["README.pt-BR.md"])
        self.assertIn(f"v{version_text}", self.texts["README.pt-BR.md"])
        self.assertNotIn("para a release v0.1.0", self.texts["README.pt-BR.md"])

        changelog_text = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## [{version_text}] -", changelog_text)
        for token in (
            "nailtonoliveira/goat-orcs",
            "orcs_pipeline.py",
            "GOAT_ORCS_TIERS_FILE",
            "goat-orcs-lite",
        ):
            self.assertIn(token, changelog_text)

    def test_no_forbidden_franchise_names_in_repo(self) -> None:
        forbidden_terms = (
            "World of " + "Warcraft",
            "Bliz" + "zard",
            "War" + "hammer",
            "Tol" + "kien",
        )
        pattern = re.compile("|".join(re.escape(term) for term in forbidden_terms), re.IGNORECASE)
        skip_dirs = {".git", "__pycache__"}
        internal_docs_dirs = {
            "adrs",
            "design",
            "handoffs",
            "juridico",
            "qa",
            "seguranca",
            "specs",
        }

        for path in REPO_ROOT.rglob("*"):
            if not path.is_file() or any(part in skip_dirs for part in path.parts):
                continue
            rel_parts = path.relative_to(REPO_ROOT).parts
            if len(rel_parts) >= 2 and rel_parts[0] == "docs" and rel_parts[1] in internal_docs_dirs:
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            match = pattern.search(content)
            self.assertIsNone(
                match,
                f"Forbidden franchise term found in {path.relative_to(REPO_ROOT)}: {match.group(0) if match else ''}",
            )

    def test_non_affiliation_mentions_required_vendors(self) -> None:
        vendors = ("Google", "Anthropic", "OpenAI", "OpenCode")
        for name, text in self.texts.items():
            for vendor in vendors:
                with self.subTest(readme=name, vendor=vendor):
                    self.assertIn(vendor, text)

        self.assertIn("Non-Affiliation", self.texts["README.md"])
        self.assertIn("Não Afiliação", self.texts["README.pt-BR.md"])

    def test_provider_tos_and_as_is_disclaimer_present(self) -> None:
        self.assertIn("Terms of Service", self.texts["README.md"])
        self.assertIn("AS IS", self.texts["README.md"])
        self.assertIn("Termos de Serviço", self.texts["README.pt-BR.md"])
        self.assertIn("AS IS", self.texts["README.pt-BR.md"])
        for name, text in self.texts.items():
            with self.subTest(readme=name):
                self.assertIn("MIT", text)
                self.assertIn("telemetr", text.lower())
