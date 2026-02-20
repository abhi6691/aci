---
phase: 05-polish-error-handling-distribution
plan: 02
subsystem: cli
tags: [session-recovery, exit-codes, error-handling, repl, cli, click]

# Dependency graph
requires:
  - phase: 05-polish-error-handling-distribution
    provides: "CIShellError hierarchy (SessionExpiredError, CredentialError, NetworkError) and classify_aws_error"
provides:
  - "CLI with session expiry auto-recovery on exec, upload, download commands"
  - "REPL with transparent session recovery on all command types"
  - "Standardized exit codes (0=success, 1=user error, 2=system error) across all CLI commands"
  - "_recover_session helper for CLI session re-creation"
  - "InteractiveShell._recover_session method for REPL session re-creation"
affects: [05-03, distribution, packaging]

# Tech tracking
tech-stack:
  added: []
  patterns: ["session expiry catch-retry pattern (catch SessionExpiredError -> create new session -> retry once)", "REPL never-crash guard (CIShellError + generic Exception catch in run loop)"]

key-files:
  created: []
  modified:
    - src/ci_shell/cli.py
    - src/ci_shell/repl.py
    - tests/test_error_integration.py

key-decisions:
  - "_recover_session in CLI returns (session, transfer) tuple to rebind both session and FileTransferManager after recovery"
  - "REPL run() loop has CIShellError and generic Exception catch-all as final safety net to guarantee return-to-prompt"
  - "SessionExpiredError caught inside inner try/except, CIShellError caught at outer level for clean error propagation"

patterns-established:
  - "Session recovery pattern: catch SessionExpiredError -> _recover_session() -> retry operation once with new session"
  - "CLI exit code convention enforced: CIShellError.exit_code used for typed errors, RuntimeError defaults to 2"
  - "REPL resilience: every method catches CIShellError with e.exit_code, RuntimeError with code 1, and run() catches everything"

requirements-completed: [ERR-01]

# Metrics
duration: 7min
completed: 2026-02-20
---

# Phase 5 Plan 2: Session Expiry Recovery and Exit Code Standardization Summary

**Session expiry auto-recovery wired into CLI exec/upload/download and REPL shell/code/async/upload/download with standardized exit codes (0/1/2) across all commands**

## Performance

- **Duration:** 7 min
- **Started:** 2026-02-20T17:10:15Z
- **Completed:** 2026-02-20T17:17:34Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- CLI exec, upload, and download commands auto-recover from SessionExpiredError by creating a new session and retrying once
- REPL _execute_shell_command, _execute_code, _execute_async_command, _handle_upload, _handle_download all auto-recover from session expiry
- REPL run() loop catches CIShellError and generic Exception as final safety net -- REPL never crashes on errors
- All CLI commands use CIShellError.exit_code for typed errors and fall through to RuntimeError exit code 2
- All 246 tests pass with no regressions

## Task Commits

Each task was committed atomically:

1. **Task 1: Add session expiry recovery and exit codes to CLI** - `2f3a959` (feat)
2. **Task 2: Add session expiry auto-recovery to REPL** - `74a7c80` (feat)

## Files Created/Modified
- `src/ci_shell/cli.py` - Added _recover_session helper, SessionExpiredError catch-retry on exec/upload/download, CIShellError handlers on shell/start/upload/download
- `src/ci_shell/repl.py` - Added _recover_session method, SessionExpiredError catch-retry on all 5 execution methods, CIShellError + Exception catch-all in run() loop
- `tests/test_error_integration.py` - Fixed pre-existing CliRunner(mix_stderr=False) incompatibility with Click 8.3

## Decisions Made
- **_recover_session returns (session, transfer) tuple in CLI:** Both the session record and the FileTransferManager need to be rebound after session recovery, so the helper returns both to avoid stale state.
- **REPL run() loop has two-layer catch-all:** CIShellError for known errors (with appropriate exit code tracking) and generic Exception as absolute last resort to guarantee the REPL returns to prompt rather than crashing.
- **SessionExpiredError caught at inner level, CIShellError at outer level:** This ensures session recovery is attempted before the general error handler converts the error into a message. If recovery itself fails with a CIShellError, the outer handler catches it.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed CliRunner(mix_stderr=False) incompatibility in test_error_integration.py**
- **Found during:** Task 1 (CLI verification)
- **Issue:** test_error_integration.py (created in 05-01) used `CliRunner(mix_stderr=False)` which is not supported in Click 8.3.1 -- caused TypeError on all test runs
- **Fix:** Removed `mix_stderr=False` parameter and changed `result.stderr` assertions to `result.output` (Click 8.3 mixes stderr into output by default)
- **Files modified:** tests/test_error_integration.py
- **Verification:** All 8 error integration tests pass
- **Committed in:** 2f3a959 (Task 1 commit)

---

**Total deviations:** 1 auto-fixed (1 bug)
**Impact on plan:** Bug fix was necessary to unblock the full test suite. The test file was created in 05-01 with an incompatible API. No scope creep.

## Issues Encountered
None beyond the deviation documented above.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Session expiry is now invisible to users in both CLI and REPL modes
- Error hierarchy fully integrated across all code paths
- Ready for 05-03 (distribution/packaging) -- all error handling and resilience work complete
- All 246 tests pass

---
*Phase: 05-polish-error-handling-distribution*
*Completed: 2026-02-20*
