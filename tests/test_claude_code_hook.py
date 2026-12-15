"""Unit tests for the Claude Code PreToolUse subagent model-routing hook."""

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
    / "claude-code"
    / "hooks"
    / "enforce_subagent_model.py"
)
TIERS = json.loads((REPO_ROOT / "core" / "tiers.json").read_text(encoding="utf-8"))[
    "claude-code"
]
LIGHTWEIGHT = TIERS["lightweight"]
STANDARD = TIERS["standard"]
HEAVY = TIERS["heavy"]


def _load_hook_module():
    spec = importlib.util.spec_from_file_location("claude_code_hook", HOOK_PATH)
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


def run_hook(payload: dict) -> dict | None:
    proc = run_hook_proc(payload)
    return json.loads(proc.stdout) if proc.stdout.strip() else None


class TestClaudeCodeHook(unittest.TestCase):
    def test_routes_explore_subagent_to_haiku(self) -> None:
        out = run_hook(
            {
                "tool_name": "Agent",
                "tool_input": {
                    "subagent_type": "Explore",
                    "description": "Find API routes",
                    "prompt": "Locate API route files.",
                },
            }
        )
        self.assertIsNotNone(out)
        updated = out["hookSpecificOutput"]["updatedInput"]
        self.assertEqual(updated["model"], LIGHTWEIGHT)
        self.assertEqual(updated["description"], "Find API routes")

    def test_routes_test_subagent_to_sonnet(self) -> None:
        out = run_hook(
            {
                "tool_name": "Task",
                "tool_input": {
                    "subagent_type": "general-purpose",
                    "description": "Implement unit tests for billing",
                },
            }
        )
        self.assertIsNotNone(out)
        self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["model"], STANDARD)

    def test_respects_explicit_opus_escalation(self) -> None:
        out = run_hook(
            {
                "tool_name": "Agent",
                "tool_input": {
                    "subagent_type": "Explore",
                    "description": "Deep concurrency audit",
                    "model": HEAVY,
                },
            }
        )
        self.assertIsNone(out)

    def test_ignores_other_tools(self) -> None:
        out = run_hook(
            {
                "tool_name": "Bash",
                "tool_input": {"command": "pytest -q"},
            }
        )
        self.assertIsNone(out)

    def test_substring_false_positives_do_not_trigger_downgrade(self) -> None:
        for description in (
            "Build product catalog",
            "Design login flow",
            "Refactor dialog component",
            "Update docker image",
            "Fetch latest schema",
            "Write blogging module",
        ):
            with self.subTest(description=description):
                out = run_hook(
                    {
                        "tool_name": "Agent",
                        "tool_input": {
                            "subagent_type": "general-purpose",
                            "description": description,
                        },
                    }
                )
                self.assertIsNone(out)

    def test_security_blocklist_never_downgraded(self) -> None:
        cases = [
            ("Explore", "Explore codebase", "Check security configuration"),
            ("Explore", "Scan logs", "Perform audit of access rules"),
            ("general-purpose", "Find auth middleware", "Locate auth middleware files."),
            ("Explore", "Search files", "Inspect crypto key rotation"),
            ("general-purpose", "Scan logs for errors", "Debug payment checkout failure"),
            ("Explore", "Explore codebase", "Review authentication and payments"),
            ("Explore", "Explore payment_flow", "Trace payment_flow state transitions"),
            ("general-purpose", "Scan auth_service logs", "Check auth_service token parsing"),
            ("Explore", "Search auth-service routes", "Inspect auth-service middleware"),
            ("general-purpose", "Scan logs", "Run security_audit on endpoints"),
            ("Explore", "Search files", "Inspect crypto_utils key derivation"),
        ]
        for subagent_type, description, prompt in cases:
            with self.subTest(subagent_type=subagent_type, description=description, prompt=prompt):
                out = run_hook(
                    {
                        "tool_name": "Agent",
                        "tool_input": {
                            "subagent_type": subagent_type,
                            "description": description,
                            "prompt": prompt,
                        },
                    }
                )
                self.assertIsNone(out)

    def test_legitimate_whole_word_matches_route_as_expected(self) -> None:
        out_scan_logs = run_hook(
            {
                "tool_name": "Agent",
                "tool_input": {
                    "subagent_type": "general-purpose",
                    "description": "Scan logs for warnings",
                },
            }
        )
        self.assertIsNotNone(out_scan_logs)
        self.assertEqual(
            out_scan_logs["hookSpecificOutput"]["updatedInput"]["model"],
            LIGHTWEIGHT,
        )

        out_explore = run_hook(
            {
                "tool_name": "Task",
                "tool_input": {
                    "subagent_type": "general-purpose",
                    "description": "Explore codebase layout",
                },
            }
        )
        self.assertIsNotNone(out_explore)
        self.assertEqual(
            out_explore["hookSpecificOutput"]["updatedInput"]["model"],
            LIGHTWEIGHT,
        )

        out_author = run_hook(
            {
                "tool_name": "Agent",
                "tool_input": {
                    "subagent_type": "Explore",
                    "description": "Find author metadata",
                },
            }
        )
        self.assertIsNotNone(out_author)
        self.assertEqual(
            out_author["hookSpecificOutput"]["updatedInput"]["model"],
            LIGHTWEIGHT,
        )

        out_test_runner = run_hook(
            {
                "tool_name": "Agent",
                "tool_input": {
                    "subagent_type": "general-purpose",
                    "description": "Run test_runner suite",
                },
            }
        )
        self.assertIsNotNone(out_test_runner)
        self.assertEqual(
            out_test_runner["hookSpecificOutput"]["updatedInput"]["model"],
            STANDARD,
        )

    def test_tiers_env_var_contract_and_clean_json_stdout(self) -> None:
        payload = {
            "tool_name": "Agent",
            "tool_input": {
                "subagent_type": "Explore",
                "description": "Find API routes",
            },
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
                        "claude-code": {
                            "lightweight": "cc-new-lite",
                            "standard": "cc-new-std",
                            "heavy": "cc-new-heavy",
                        }
                    }
                ),
                encoding="utf-8",
            )
            legacy_file.write_text(
                json.dumps(
                    {
                        "claude-code": {
                            "lightweight": "cc-legacy-lite",
                            "standard": "cc-legacy-std",
                            "heavy": "cc-legacy-heavy",
                        }
                    }
                ),
                encoding="utf-8",
            )

            proc_new = run_hook_proc(payload, env={**base_env, "GOAT_ORCS_TIERS_FILE": str(new_file)})
            self.assertEqual(proc_new.stderr, "")
            self.assertEqual(
                json.loads(proc_new.stdout)["hookSpecificOutput"]["updatedInput"]["model"],
                "cc-new-lite",
            )

            proc_legacy = run_hook_proc(
                payload, env={**base_env, "QUOTA_ROUTER_TIERS_FILE": str(legacy_file)}
            )
            self.assertIn("QUOTA_ROUTER_TIERS_FILE is deprecated", proc_legacy.stderr)
            self.assertIn("GOAT_ORCS_TIERS_FILE", proc_legacy.stderr)
            self.assertEqual(
                json.loads(proc_legacy.stdout)["hookSpecificOutput"]["updatedInput"]["model"],
                "cc-legacy-lite",
            )

            proc_both = run_hook_proc(
                payload,
                env={
                    **base_env,
                    "GOAT_ORCS_TIERS_FILE": str(new_file),
                    "QUOTA_ROUTER_TIERS_FILE": str(legacy_file),
                },
            )
            self.assertEqual(proc_both.stderr, "")
            self.assertEqual(
                json.loads(proc_both.stdout)["hookSpecificOutput"]["updatedInput"]["model"],
                "cc-new-lite",
            )

            missing_new = pathlib.Path(tmp) / "missing_new.json"
            with patch.dict(os.environ, {"GOAT_ORCS_TIERS_FILE": str(missing_new)}, clear=True):
                with self.assertRaisesRegex(FileNotFoundError, "GOAT_ORCS_TIERS_FILE"):
                    hook_mod.load_tiers("claude-code")

            missing_legacy = pathlib.Path(tmp) / "missing_legacy.json"
            with (
                patch.dict(os.environ, {"QUOTA_ROUTER_TIERS_FILE": str(missing_legacy)}, clear=True),
                redirect_stderr(io.StringIO()),
            ):
                with self.assertRaisesRegex(FileNotFoundError, "QUOTA_ROUTER_TIERS_FILE"):
                    hook_mod.load_tiers("claude-code")


if __name__ == "__main__":
    unittest.main()
