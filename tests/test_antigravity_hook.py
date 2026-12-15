"""Unit tests for the Antigravity PreToolUse subagent model-routing hook."""

import importlib.util
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
HOOK_PATH = (
    REPO_ROOT
    / "adapters"
    / "antigravity"
    / "scripts"
    / "enforce_subagent_model.py"
)
TIERS = json.loads((REPO_ROOT / "core" / "tiers.json").read_text(encoding="utf-8"))[
    "antigravity"
]
LIGHTWEIGHT = TIERS["lightweight"]
STANDARD = TIERS["standard"]
HEAVY = TIERS["heavy"]


def _load_hook_module():
    spec = importlib.util.spec_from_file_location("antigravity_hook", HOOK_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


def run_hook_proc(
    payload: dict, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(HOOK_PATH)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        check=True,
    )


def run_hook(payload: dict) -> dict:
    proc = run_hook_proc(payload)
    return json.loads(proc.stdout)


class TestAntigravityHook(unittest.TestCase):
    def test_downgrades_research_inherit_to_flash(self) -> None:
        out = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "research",
                        "Role": "Codebase Explorer",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out["decision"], "allow")
        self.assertEqual(out["overwrite"], {"Model": STANDARD})
        self.assertTrue(out["reason"].startswith("goat-orcs:"))

    def test_downgrades_scanner_research_to_flash_lite(self) -> None:
        out = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "research",
                        "Role": "Symbol Scanner",
                    },
                }
            }
        )
        self.assertEqual(out["decision"], "allow")
        self.assertEqual(out["overwrite"], {"Model": LIGHTWEIGHT})
        self.assertTrue(out["reason"].startswith("goat-orcs:"))

    def test_respects_explicit_pro_escalation(self) -> None:
        out = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "self",
                        "Role": "Security Auditor",
                        "Model": HEAVY,
                    },
                }
            }
        )
        self.assertEqual(out, {"decision": "allow"})

    def test_leaves_unmatched_non_research_role_alone(self) -> None:
        out = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "self",
                        "Role": "Architecture Designer",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out, {"decision": "allow"})

    def test_substring_false_positives_do_not_trigger_downgrade(self) -> None:
        for role in (
            "Catalog Manager",
            "Login Flow Designer",
            "Dialog Coordinator",
            "Docker Architect",
            "Latest Release Planner",
            "Blogging Platform Designer",
        ):
            with self.subTest(role=role):
                out = run_hook(
                    {
                        "toolCall": {
                            "name": "invoke_subagent",
                            "args": {
                                "TypeName": "self",
                                "Role": role,
                                "Model": "inherit",
                            },
                        }
                    }
                )
                self.assertEqual(out, {"decision": "allow"})

        # Substring false positives inside research role should route to flash, not flash_lite.
        out = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "research",
                        "Role": "Catalog Login Docker Latest Blogging",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out["decision"], "allow")
        self.assertEqual(out["overwrite"], {"Model": STANDARD})

    def test_security_blocklist_never_downgraded(self) -> None:
        cases = [
            ("research", "Codebase Explorer", "Review security posture and scan logs"),
            ("research", "Log Scanner", "Audit user permissions"),
            ("research", "Symbol Lookup", "Explore auth middleware"),
            ("self", "Crypto Explorer", "Scan key storage"),
            ("research", "Log Analyzer", "Verify payment webhook handling"),
            ("research", "Codebase Explorer", "Inspect authentication and payments flows"),
            ("research", "Codebase Explorer", "Trace payment_flow state transitions"),
            ("research", "Log Scanner", "Check auth_service token parsing"),
            ("self", "Symbol Lookup", "Inspect auth-service middleware"),
            ("research", "Log Scanner", "Run security_audit on endpoints"),
            ("self", "Symbol Finder", "Inspect crypto_utils key derivation"),
        ]
        for type_name, role, prompt in cases:
            with self.subTest(type_name=type_name, role=role, prompt=prompt):
                out = run_hook(
                    {
                        "toolCall": {
                            "name": "invoke_subagent",
                            "args": {
                                "TypeName": type_name,
                                "Role": role,
                                "Prompt": prompt,
                                "Model": "inherit",
                            },
                        }
                    }
                )
                self.assertEqual(out, {"decision": "allow"})

    def test_legitimate_whole_word_matches_route_as_expected(self) -> None:
        out_lite = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "self",
                        "Role": "Scan logs",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out_lite["overwrite"], {"Model": LIGHTWEIGHT})

        out_flash = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "self",
                        "Role": "Explore codebase",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out_flash["overwrite"], {"Model": STANDARD})

        out_author = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "research",
                        "Role": "Author Docs",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out_author["overwrite"], {"Model": STANDARD})

        out_test_runner = run_hook(
            {
                "toolCall": {
                    "name": "invoke_subagent",
                    "args": {
                        "TypeName": "self",
                        "Role": "test_runner",
                        "Model": "inherit",
                    },
                }
            }
        )
        self.assertEqual(out_test_runner["overwrite"], {"Model": STANDARD})
        self.assertTrue(out_test_runner["reason"].startswith("goat-orcs:"))

    def test_tiers_env_var_contract_and_clean_json_stdout(self) -> None:
        payload = {
            "toolCall": {
                "name": "invoke_subagent",
                "args": {
                    "TypeName": "research",
                    "Role": "Symbol Scanner",
                    "Model": "inherit",
                },
            }
        }
        base_env = os.environ.copy()
        base_env.pop("GOAT_ORCS_TIERS_FILE", None)
        base_env.pop("QUOTA_ROUTER_TIERS_FILE", None)
        hook_mod = _load_hook_module()

        with tempfile.TemporaryDirectory() as tmp:
            new_file = pathlib.Path(tmp) / "new_tiers.json"
            legacy_file = pathlib.Path(tmp) / "legacy_tiers.json"
            new_file.write_text(
                json.dumps(
                    {
                        "antigravity": {
                            "lightweight": "new-lite",
                            "standard": "new-std",
                            "heavy": "new-heavy",
                        }
                    }
                ),
                encoding="utf-8",
            )
            legacy_file.write_text(
                json.dumps(
                    {
                        "antigravity": {
                            "lightweight": "legacy-lite",
                            "standard": "legacy-std",
                            "heavy": "legacy-heavy",
                        }
                    }
                ),
                encoding="utf-8",
            )

            proc_new = run_hook_proc(payload, env={**base_env, "GOAT_ORCS_TIERS_FILE": str(new_file)})
            self.assertEqual(proc_new.stderr, "")
            self.assertEqual(json.loads(proc_new.stdout)["overwrite"], {"Model": "new-lite"})

            proc_legacy = run_hook_proc(
                payload, env={**base_env, "QUOTA_ROUTER_TIERS_FILE": str(legacy_file)}
            )
            self.assertIn("QUOTA_ROUTER_TIERS_FILE is deprecated", proc_legacy.stderr)
            self.assertIn("GOAT_ORCS_TIERS_FILE", proc_legacy.stderr)
            legacy_json = json.loads(proc_legacy.stdout)
            self.assertEqual(legacy_json["overwrite"], {"Model": "legacy-lite"})
            self.assertTrue(legacy_json["reason"].startswith("goat-orcs:"))

            proc_both = run_hook_proc(
                payload,
                env={
                    **base_env,
                    "GOAT_ORCS_TIERS_FILE": str(new_file),
                    "QUOTA_ROUTER_TIERS_FILE": str(legacy_file),
                },
            )
            self.assertEqual(proc_both.stderr, "")
            self.assertEqual(json.loads(proc_both.stdout)["overwrite"], {"Model": "new-lite"})

            missing_new = pathlib.Path(tmp) / "missing_new.json"
            with patch.dict(os.environ, {"GOAT_ORCS_TIERS_FILE": str(missing_new)}, clear=True):
                with self.assertRaisesRegex(FileNotFoundError, "GOAT_ORCS_TIERS_FILE"):
                    hook_mod.load_tiers("antigravity")

            missing_legacy = pathlib.Path(tmp) / "missing_legacy.json"
            with (
                patch.dict(os.environ, {"QUOTA_ROUTER_TIERS_FILE": str(missing_legacy)}, clear=True),
                redirect_stderr(io.StringIO()),
            ):
                with self.assertRaisesRegex(FileNotFoundError, "QUOTA_ROUTER_TIERS_FILE"):
                    hook_mod.load_tiers("antigravity")


if __name__ == "__main__":
    unittest.main()
