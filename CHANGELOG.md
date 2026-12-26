# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.1] - 2026-12-26

### Fixed
- **Antigravity Pipeline Event Loop (`#55`):** Fixed `orcs_pipeline.py` to run the workflow coroutine to completion when invoked inside an already-active asyncio event loop, with regression tests in `tests/test_orcs_pipeline.py`.

### Changed
- **Documentation & Brand Assets (`#53`, `#54`):** Added the `goat-orcs` banner to `README.md` and `README.pt-BR.md` and cleaned up unused PNG brand assets.

## [0.2.0] - 2026-12-14

### Changed
- **Rebrand to `goat-orcs` (`#51`):** Renamed the project, canonical repository (`github.com/nailtonoliveira/goat-orcs`), orchestration skill (`goat-orcs`), Antigravity pipeline script (`orcs_pipeline.py`), Agensi skill (`goat-orcs-lite`), installer paths, policy markers, and release artifacts from `Quota Router` / `quota-router` / `goat-router` to `goat-orcs`.
- **Environment Variable:** Switched custom tiers configuration override from `QUOTA_ROUTER_TIERS_FILE` to `GOAT_ORCS_TIERS_FILE`. `QUOTA_ROUTER_TIERS_FILE` remains supported as a deprecated fallback with a stderr warning until `v0.3.0`.
- **Installer Migration (`v0.1.0` -> `v0.2.0`):** `./install.sh` automatically detects legacy `v0.1.0` directories and `<!-- quota-router:start -->` / `<!-- quota-router:end -->` policy blocks, creates `.bak` backups, migrates to `goat-orcs` paths and markers, and warns in `--check` if legacy installations remain.
- **Release Packaging:** Added `TRADEMARK.md` to release archives and updated release asset names to `goat-orcs-v{version}.tar.gz`, `goat-orcs-v{version}.zip`, and `goat-orcs-lite-agensi-v{version}.zip`.

### Migration Guide (Before -> After)

| Item | Before (`v0.1.0`) | After (`v0.2.0`) |
| :--- | :--- | :--- |
| **Repository / Package** | `nailtonoliveira/quota-router` | `nailtonoliveira/goat-orcs` |
| **Skill Name** | `goat-router` | `goat-orcs` |
| **Pipeline Script** | `goat_pipeline.py` | `orcs_pipeline.py` |
| **Agensi Skill** | `adapters/agensi/quota-router-lite/SKILL.md` | `adapters/agensi/goat-orcs-lite/SKILL.md` |
| **Tiers Env Var** | `QUOTA_ROUTER_TIERS_FILE` | `GOAT_ORCS_TIERS_FILE` (deprecated fallback until `v0.3.0`) |
| **Antigravity Install Path** | `~/.gemini/config/plugins/quota-router` | `~/.gemini/config/plugins/goat-orcs` |
| **CLI Skill Install Paths** | `~/.claude/skills/goat-router`, `~/.codex/skills/goat-router`, `~/.config/opencode/skills/goat-router` | `~/.claude/skills/goat-orcs`, `~/.codex/skills/goat-orcs`, `~/.config/opencode/skills/goat-orcs` |
| **Managed Policy Markers** | `<!-- quota-router:start -->` / `<!-- quota-router:end -->` | `<!-- goat-orcs:start -->` / `<!-- goat-orcs:end -->` |
| **Release Artifacts** | `quota-router-v{version}.{tar.gz,zip}`, `quota-router-lite-agensi-v{version}.zip` | `goat-orcs-v{version}.{tar.gz,zip}`, `goat-orcs-lite-agensi-v{version}.zip` |

## [0.1.0] - 2026-12-14

### Added
- Initial multi-CLI `quota-router` and `goat-router` architecture (`core/` + adapters for Antigravity, Claude Code, Codex CLI, and OpenCode).
- Centralized model tier mappings in `core/tiers.json` with runtime discovery and env overrides (`#18`).
- Reversible `install.sh` with `--uninstall`, `--check`, `--dry-run`, `.bak` backups, Python >= 3.10 validation, `VERSION` tracking (`#3`), and safe Claude Code `~/.claude/settings.json` `PreToolUse` hook merging (`#19`).
- Self-contained Agensi.io skill package (`adapters/agensi/quota-router-lite/SKILL.md` and `LISTING.md`) with automated zero-URL compliance tests (`#6`).
- Deterministic N=12 modeled token & cost benchmark suite (`benchmarks/run_benchmark.py`, `docs/benchmarks/BENCHMARK-v0.1.md`) (`#8`).
- Untracked file visibility in `goat_pipeline.py` diffs without mutating the Git index (`#16`).
- Unit test suite covering hooks, pipeline security, installer lifecycle, tiers, Agensi skill, benchmark determinism, and README compliance (`#7`, `#9`).
- GitHub Actions CI pipeline (Python 3.10–3.13 matrix, strict `ruff`, `bandit` across `adapters/` and `benchmarks/`, `shellcheck`, JSON/YAML/SemVer validation, installer dry-run smoke tests, `gitleaks`, workflow supply-chain checks, DCO verification, and `ci-status` gate) (`#2`).
- Tag-triggered Release pipeline (`.github/workflows/release.yml`) generating clean `.tar.gz`/`.zip` distributions, standalone Agensi Lite `.zip`, `SHA256SUMS`, and Sigstore build provenance attestations (`#5`).
- Repository security and governance baseline (`SECURITY.md`, `CONTRIBUTING.md`, `.github/CODEOWNERS`, `.github/dependabot.yml`, `.coderabbit.yaml`, and Issue/PR templates) (`#4`, `#17`, `#28`).

### Security
- Removed `shell=True` from `goat_pipeline.py` and gated LLM `suggested_test_cmd` behind opt-in `allow_suggested_test_cmd` with strict runner/flag allowlists and path-traversal rejection (`SEC-01`, `#13`).
- Switched `PreToolUse` hooks to whole-word regex matching with a security/auth/audit/crypto/payment downgrade blocklist (`SEC-03`, `#15`).
- Added secret redaction for test outputs and git diffs forwarded to escalation/review subagents (`SEC-04`, `#14`).
- Fixed `re.sub` backreference handling in `install.sh` managed policy blocks (`SEC-05`, `#3`).

### Changed
- **Breaking (`test_cmd`):** `goat_pipeline.py` enforces single-command execution via `shell=False` (`shlex.split`) and rejects shell operators/metacharacters (`&&`, `||`, `;`, `|`, redirects, command substitution) for SEC-01 command-injection hardening, so chained commands such as `cd subproject && npx vitest run` are refused. Migrate subdirectory test runs to tool directory flags (e.g., `npm --prefix subproject test`, `pytest subproject/tests -q`, `python3 -m unittest discover -s subproject/tests`) or set `Cwd` on `run_workflow` (`#44`).
- `goat-router` pipeline (`goat_pipeline.py`) now reports `status: "unverified"` (with `trace.test_passed: null` and an explanatory `test.reason`) instead of `"passed"` when no automated test command executes (`#30`).
- Updated `README.md` and `README.pt-BR.md` with modeled benchmark numbers, non-affiliation legal notices, and official-vs-fork guidance (`#9`).
