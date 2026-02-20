---
phase: 05-polish-error-handling-distribution
plan: 01
subsystem: api
tags: [retry, exponential-backoff, error-handling, botocore, exceptions]

# Dependency graph
requires:
  - phase: 02-agentcore-api
    provides: "AgentCoreClient with _invoke, start/stop_session, _handle_client_error"
provides:
  - "retry_on_transient decorator with exponential backoff for transient AWS errors"
  - "CIShellError exception hierarchy (SessionExpiredError, CredentialError, NetworkError, AccessDeniedError)"
  - "classify_aws_error function translating botocore exceptions to typed errors"
  - "AgentCoreClient integrated with retry and error classification"
affects: [05-02, 05-03, session-recovery, repl-error-handling]

# Tech tracking
tech-stack:
  added: []
  patterns: ["retry decorator with exponential backoff", "typed exception hierarchy extending RuntimeError for backward compat", "error classification function pattern"]

key-files:
  created:
    - src/ci_shell/errors.py
  modified:
    - src/ci_shell/agentcore.py
    - tests/test_agentcore.py
    - src/ci_shell/retry.py

key-decisions:
  - "CIShellError extends RuntimeError (not Exception) to maintain backward compatibility with all existing except RuntimeError handlers"
  - "Retryable errors (throttling, 5xx) re-raised past inner try/except to reach retry decorator; non-retryable errors classified immediately"
  - "_is_retryable static helper extracts duplicate retry-check logic from 3 methods"

patterns-established:
  - "Error classification: botocore exceptions -> classify_aws_error() -> typed CIShellError subclasses"
  - "Retry pattern: @retry_on_transient() decorator on methods that call AWS APIs, with inner re-raise for retryable errors"
  - "Exit code convention: 0=auto-recoverable (SessionExpiredError), 1=user error (ValidationException), 2=system error (credential/network/access)"

requirements-completed: [ERR-02, ERR-03, ERR-04]

# Metrics
duration: 6min
completed: 2026-02-20
---

# Phase 5 Plan 1: Retry and Error Classification Summary

**Exponential backoff retry decorator and typed error hierarchy (CIShellError) integrated into AgentCoreClient for resilient API calls**

## Performance

- **Duration:** 6 min
- **Started:** 2026-02-20T16:43:56Z
- **Completed:** 2026-02-20T16:50:26Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- Created errors.py with CIShellError hierarchy (SessionExpiredError, CredentialError, NetworkError, AccessDeniedError) with user-friendly actionable messages and exit codes
- Integrated retry_on_transient decorator on _invoke, start_session, stop_session with correct retryable error propagation
- Replaced monolithic _handle_client_error with single-line classify_aws_error delegation
- Updated client property to raise typed CredentialError and NetworkError instead of raw RuntimeError
- All 206 tests pass (5 new typed error tests added)

## Task Commits

Each task was committed atomically:

1. **Task 1: Create retry decorator and error classification modules** - `eae7aa8` (feat)
2. **Task 2: Integrate retry and error classification into AgentCoreClient** - `7b9202f` (feat)

## Files Created/Modified
- `src/ci_shell/errors.py` - Error classification module: CIShellError hierarchy and classify_aws_error function
- `src/ci_shell/retry.py` - Retry decorator with exponential backoff (existed on disk, now tracked in git)
- `src/ci_shell/agentcore.py` - Integrated retry decorator and error classification; replaced _handle_client_error
- `tests/test_agentcore.py` - Updated error handling tests to verify typed exceptions and RuntimeError compat

## Decisions Made
- **CIShellError extends RuntimeError:** The codebase has ~20 `except RuntimeError` handlers across cli.py, repl.py, session.py, file_transfer.py. Making CIShellError a subclass of RuntimeError ensures zero breakage while adding typed exception semantics.
- **Retryable error propagation pattern:** Inner try/except in _invoke/start_session/stop_session checks _is_retryable() and re-raises retryable ClientErrors so the @retry_on_transient() decorator can catch and retry them. Non-retryable errors are immediately classified via _handle_client_error.
- **_is_retryable static helper:** Extracted duplicate throttle/5xx check logic from 3 methods into a single static method for DRY code.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] CIShellError extends RuntimeError instead of Exception**
- **Found during:** Task 1 (error classification module creation)
- **Issue:** Plan specified `class CIShellError(Exception)` but the entire codebase catches RuntimeError (20+ handlers in cli.py, repl.py, session.py, file_transfer.py)
- **Fix:** Changed base class to RuntimeError so all existing error handlers work without modification
- **Files modified:** src/ci_shell/errors.py
- **Verification:** `issubclass(CIShellError, RuntimeError)` asserts True; all 206 tests pass
- **Committed in:** eae7aa8 (Task 1 commit)

**2. [Rule 1 - Bug] Added _is_retryable check to prevent retry decorator bypass**
- **Found during:** Task 2 (integration)
- **Issue:** _invoke's inner `except ClientError` caught ALL ClientErrors (including throttling/5xx) and converted them to CIShellError before the retry decorator could see them, making retries impossible
- **Fix:** Added _is_retryable() static helper; inner except re-raises retryable errors so the decorator can retry them
- **Files modified:** src/ci_shell/agentcore.py
- **Verification:** ThrottlingException propagates to retry decorator; non-retryable errors classified immediately
- **Committed in:** 7b9202f (Task 2 commit)

**3. [Rule 3 - Blocking] Tracked untracked retry.py in git**
- **Found during:** Task 2 (integration)
- **Issue:** src/ci_shell/retry.py existed on disk but was never committed to git
- **Fix:** Added to git tracking as part of Task 2 commit
- **Files modified:** src/ci_shell/retry.py
- **Verification:** git log shows retry.py in commit 7b9202f
- **Committed in:** 7b9202f (Task 2 commit)

---

**Total deviations:** 3 auto-fixed (2 bug prevention, 1 blocking)
**Impact on plan:** All auto-fixes necessary for correctness. The RuntimeError base class change prevents breaking 20+ existing error handlers. The retryable error propagation fix ensures the retry decorator actually works. No scope creep.

## Issues Encountered
None beyond the deviations documented above.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Error classification hierarchy ready for session expiry recovery (plan 05-02)
- SessionExpiredError with exit_code=0 designed for auto-recovery flow
- All existing callers continue to work via RuntimeError backward compatibility
- Retry decorator active on all AWS API methods

---
*Phase: 05-polish-error-handling-distribution*
*Completed: 2026-02-20*
