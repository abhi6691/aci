---
phase: 01-project-setup-api-discovery
plan: 01
subsystem: cli
tags: [python, click, pyproject-toml, xdg, config-management]

# Dependency graph
requires: []
provides:
  - "pip-installable ci-shell package with cli entry point"
  - "ConfigManager with 3-layer precedence (file < env < CLI)"
  - "ci-shell --version, --help, info subcommand"
  - "XDG-compliant config and data directory helpers"
affects: [01-02, 01-03, phase-02, phase-03]

# Tech tracking
tech-stack:
  added: [click, boto3, pytest, pytest-cov, ruff, setuptools]
  patterns: [src-layout, click-group, xdg-config, 3-layer-precedence]

key-files:
  created:
    - pyproject.toml
    - src/ci_shell/__init__.py
    - src/ci_shell/cli.py
    - src/ci_shell/config.py
    - src/ci_shell/py.typed
    - tests/__init__.py
    - tests/conftest.py
    - tests/test_config.py
    - .gitignore
    - LICENSE
  modified: []

key-decisions:
  - "Click group (not command) for CLI to support future subcommands like exec"
  - "No Click envvar= on options to preserve 3-layer precedence (ConfigManager handles env vars)"
  - "Autouse conftest fixture to clean AWS/CI_SHELL env vars for test isolation"

patterns-established:
  - "3-layer config precedence: config file < env vars < CLI flags"
  - "src/ layout with ci_shell package"
  - "Click group with pass_context for config sharing"
  - "XDG Base Directory compliance for config/data paths"

requirements-completed: [SETUP-01, SETUP-02, SETUP-03, SETUP-04]

# Metrics
duration: 4min
completed: 2026-02-20
---

# Phase 01 Plan 01: Package Structure + ConfigManager Summary

**Pip-installable ci-shell CLI with Click group, ConfigManager implementing file/env/CLI precedence, and 10 passing tests**

## Performance

- **Duration:** 4 min
- **Started:** 2026-02-20T05:34:14Z
- **Completed:** 2026-02-20T05:38:09Z
- **Tasks:** 2
- **Files modified:** 10

## Accomplishments
- Created pip-installable Python package with src layout and pyproject.toml
- Implemented ConfigManager with strict 3-layer precedence (config file < env vars < CLI flags)
- Built Click CLI group with info subcommand, --ci-id, --region, --profile, --config options
- Wrote 10 tests covering the full precedence matrix including None-preservation regression test

## Task Commits

Each task was committed atomically:

1. **Task 1: Create Python package scaffolding** - `49b80ae` (feat)
2. **Task 2: Implement ConfigManager, CLI entry point, and tests** - `7417c8d` (feat)

## Files Created/Modified
- `pyproject.toml` - Package metadata, dependencies (boto3, click), entry point, dev tools config
- `src/ci_shell/__init__.py` - Package init with __version__ = "0.1.0"
- `src/ci_shell/cli.py` - Click group CLI with version, options, info subcommand
- `src/ci_shell/config.py` - ConfigManager with 3-layer precedence, XDG directory helpers
- `src/ci_shell/py.typed` - PEP 561 type marker
- `tests/__init__.py` - Test package init
- `tests/conftest.py` - Autouse fixture cleaning CI_SHELL/AWS env vars
- `tests/test_config.py` - 10 tests covering defaults, file loading, env overrides, CLI overrides, XDG
- `.gitignore` - Standard Python ignore patterns
- `LICENSE` - MIT license

## Decisions Made
- Used Click group (not command) to support future subcommands (exec in Plan 03, interactive shell in Phase 3)
- Did NOT use Click's envvar= parameter on options -- this would break the 3-layer precedence model because Click fills the parameter value when the flag is not passed, making it indistinguishable from an explicit CLI flag
- Added autouse conftest fixture to clean AWS_REGION, AWS_PROFILE, CI_SHELL_CI_ID env vars before each test for isolation

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Added conftest.py with autouse env-cleaning fixture**
- **Found during:** Task 2 (test execution)
- **Issue:** Tests failed because AWS_REGION and AWS_PROFILE were set in the developer shell environment, causing _apply_env_overrides() to override config file values in tests that did not explicitly monkeypatch these vars
- **Fix:** Created tests/conftest.py with an autouse fixture that deletes CI_SHELL_CI_ID, AWS_REGION, AWS_PROFILE, XDG_CONFIG_HOME, XDG_DATA_HOME before each test
- **Files modified:** tests/conftest.py (created)
- **Verification:** All 10 tests pass with clean environment
- **Committed in:** 7417c8d (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (1 bug)
**Impact on plan:** Essential for test correctness. No scope creep.

## Issues Encountered
None beyond the env var pollution issue resolved via conftest.py.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- ci-shell package installed and working with `ci-shell --help`, `ci-shell --version`, `ci-shell info`
- ConfigManager ready for use by Plan 02 (AWSClient) and Plan 03 (exec subcommand)
- Click group ready for additional subcommands (exec in Plan 03)

## Self-Check: PASSED

- All 10 created files verified present on disk
- Commits 49b80ae and 7417c8d verified in git log
- All 10 tests pass
- ci-shell --version prints 0.1.0

---
*Phase: 01-project-setup-api-discovery*
*Completed: 2026-02-20*
