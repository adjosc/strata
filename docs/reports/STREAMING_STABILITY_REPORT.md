# Streaming Stability Report (Prompt 38)

**Date:** 2026-05-16

## Problem

`ValueError: <Token ...> was created in a different Context` when `trace_id_var.reset(trace_token)` ran in `handle_stream` `finally` during async generator teardown (eval runs, early client disconnect).

## Root cause

ContextVar tokens must be reset in the same context they were created. Async generator cleanup can run in a different asyncio task than the consumer, invalidating the token.

## Fix

1. Added `trace_context()` async context manager in `strata/observability.py`
2. Added `_safe_reset()` using `contextlib.suppress(ValueError)` for cross-task cleanup
3. Wrapped streaming body in `async with trace_context(...)` in `handle_stream`
4. Removed bare `trace_id_var.reset()` from generator `finally`

## Verification

```bash
python -m strata.eval run --dataset eval-data/golden/   # no ValueError in stderr
pytest tests/test_trace_context.py -q
pytest tests/test_streaming.py -q
```

## Tests

- Concurrent trace isolation
- Stream lifecycle events (`request.received`, `routing.decision`, `response.completed`)
- Generator `aclose` without ContextVar errors
