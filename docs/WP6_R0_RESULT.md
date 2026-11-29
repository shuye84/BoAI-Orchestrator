# WP6 R0 Result: Real Gemini Connectivity Check

**Status: PASSED** (2026-11-26)

R0 is the minimal real-request check of WP6 (Final Spec v1.0.2). Acceptance criterion approved by the user:
one chat request returns a non-empty text reply.

## Run

- Run by: the user, in a macOS Terminal (not by the agent).
- Command: project Python interpreter running the R0 diagnostic script with `--send`
- Python: 3.13.9, interpreter: project virtual environment
- OpenAI SDK: 3.57.0
- Endpoint: `https://generativelanguage.googleapis.com/v1beta/openai/`
- Model that succeeded: `gemini-2.5-flash`
- HTTP proxy: macOS system proxy
- Request: one `chat.completions.create` call with `model` and `messages` (system + user) only, `max_retries=0`
- API key: valid, supplied through the `GEMINI_API_KEY` environment variable. The value is not recorded anywhere.

## Evidence (as reported by the user from the terminal output)

| Field | Value |
|---|---|
| Model reported by server | `gemini-2.5-flash` |
| finish_reason | `stop` |
| prompt_tokens / completion_tokens / total_tokens | 22 / 4 / 26 |
| Reply text | `The connection works.` |
| API request attempts (this run) | 1 |
| RESULT | `SUCCESS (non-empty text reply)` |
| R0 connectivity check | `PASSED` |

## Earlier failures (history, not re-investigated)

- `gemini-3.8-flash`: three separate R0 launches, each one request attempt:
  1. 2026-11-21 (date from user report): `r0_gemini_check.py`, conda base Python, SDK 2.44.0. Result: HTTP 503.
  2. 2026-11-25: `r0_gemini_check.py`, conda base Python, SDK 2.44.0. Result: `APIConnectionError`
     ("Connection error."). This SDK version does not show the underlying cause.
  3. 2026-11-25, after launch 2 (exact time not recorded): `r0_diagnose.py --send`, project `.venv`, SDK 3.57.0.
     Result: `APIConnectionError` caused by `httpx2.ProxyError: 503 Service Unavailable`, returned by the local
     proxy at the CONNECT stage. The request did not reach Google.
  Launches 2 and 3 are separate events (two separate entries in the local shell history). Whether launch 2 had the same
  underlying cause as launch 3 is not established.
  These failures are independent of the later success and their conclusions are unchanged.
- `gemini-2.5-flash`: HTTP 400 `INVALID_ARGUMENT: Please pass a valid API key`.
  Cause: the API key had been entered incorrectly. After the user entered the correct key, R0 passed with no
  change to the code, SDK, endpoint, request parameters or proxy configuration.
  The 400 is therefore not attributed to the SDK, the request format or model access.

## Evidence locations

Diagnostic scripts (outside the repository in a temporary directory, which is cleared by a reboot, so
**not persistent**):

| File | SHA-256 |
|---|---|
| Original diagnostic script (model `gemini-3.8-flash`) | `de0530c6abf26072e9e080e33376c0d9a79bb6e3d8afadc18ebc1dc7d142b9a8` |
| Diagnostic script copy (only the model ID line differs) | `9f5d41bdecbaf43cf7922e76662c93f1ccbee3836f0aac2e1c48e2947bd488fc` |
| Diagnostic script used for the run (adds redacted printing of server error bodies) | `d1643ca882291dff6a892c0e5f67aa3a4bb34aca4304197004f4c5a3d69cfe11` |

The hashes above were checked on 2026-11-26 after the scripts were prepared. The agent could not verify which
exact file contents were executed beyond this hash match of the file present at that time.

Terminal output of the successful run: **not saved to a file**. The values in the Evidence table come from the
user's report. No persistent copy of the raw output exists in the repository or in `/tmp`.

The original `r0_diagnose.py` text is also stored in the Kiro session record of 2026-11-25 (hash-verified on
2026-11-26), which is an agent-side history and not a project artifact.

## Scope note

This record covers R0 only. R1 to R6 had not been run when this record was first written; they have since
been run. Their results are documented in the archived evidence for each test, not in this record.
`config.json` is unchanged by this record.
