# BoAI Orchestrator

BoAI Orchestrator is a small command-line program that runs a fixed multi-AI writing pipeline:

**Research → Analysis → Writing → Human review**

Each AI step produces a result, saves it as a JSON file, and passes it on to the next step. A person
reviews the draft at the end. If the reviewer rejects it, only the writing step runs again, at most once. Each
run gets its own folder that records the step results, including handled step failures. If the real-mode
pre-flight check fails, the program stops before any run folder is created.

The project was built in six work packages (WP1–WP6). WP6, the current version, adds real model calls to
Google Gemini and NVIDIA through their OpenAI-compatible APIs.

## Design goals

- **Deterministic orchestration.** The step order is plain Python code in `workflow.py`. There is no AI
  "manager" deciding what happens next.
- **A human makes the final decision.** The review step is never delegated to a model.
- **Bounded behaviour.** One request per step, no automatic retries, and at most one rewrite.
- **Failures are visible.** When a step fails with a handled error, it is saved with its provider, model and
  error, the pipeline stops, and the program exits with code 1.
- **Keys stay out of records.** API keys come from shell environment variables or a local `.env` file. The
  program does not write them to run records, and it replaces the current key value with `***` in provider error
  messages before they are saved.
- **Mock mode always works offline.** Mock mode needs no network, no API keys and no third-party packages.

## Features

- Fixed three-step pipeline with cumulative inputs: analysis receives the task and the research output; writing
  receives the task, research and analysis.
- Human review in the terminal: `approve`, or `reject` with required written feedback.
- One optional rewrite after a rejection (`workflow.max_rewrites` accepts only `0` or `1`).
- Two modes: `mock` (local placeholder replies) and `real` (live model calls).
- Per-role provider and model assignment in `config/config.json`.
- Pre-flight check in real mode: before any request is sent, the program verifies that every AI role has a
  defined provider, a non-empty API key and a configured, non-placeholder model name.
- Atomic JSON writes (temporary file plus `os.replace`), reducing the risk of partially written records.
- `show` command to inspect a saved run without modifying it.

## Architecture

```
config/config.json        mode, providers, role assignment, max_rewrites
src/boai/main.py          CLI, config loading, .env loading, real-mode pre-flight
src/boai/workflow.py      fixed step order, run folders, failure records
src/boai/research.py      research step
src/boai/analysis.py      analysis step
src/boai/writing.py       first draft and rewrite
src/boai/review.py        human review prompts and review.json
src/boai/providers.py     the only place that calls a model (mock or real)
src/boai/storage.py       atomic JSON writes
runs/<RUN_ID>/            one folder per run (not tracked by Git)
docs/                     WP6 specification and project records
```

A run folder can contain:

| File | Written when |
|---|---|
| `research.json`, `analysis.json`, `writing.json` | after each step, with `status` `ok` or `failed` |
| `review.json` | when review starts; holds every decision and the final status |
| `writing_rewrite.json` | only after a rejection, when a rewrite runs |

Each step record has the fields `step`, `provider`, `model`, `input`, `output` and `status`. Failed steps add
`error` with `type` and `message`.

## Provider and role configuration

The committed configuration:

| Role | Provider | Model |
|---|---|---|
| research | Google Gemini | `gemini-2.5-flash` |
| analysis | NVIDIA | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| writing (first draft) | Google Gemini | `gemini-3.1-flash-lite` |
| rewrite (after a rejection) | NVIDIA | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| reviewer | human | — |

Endpoints:

- Gemini: `https://generativelanguage.googleapis.com/v1beta/openai/`
- NVIDIA: `https://integrate.api.nvidia.com/v1`

**Note on the specification.** The signed WP6 specification
([`docs/WP6_FINAL_SPECIFICATION_v1.0.2.txt`](docs/WP6_FINAL_SPECIFICATION_v1.0.2.txt)) describes a first version
with one provider and one model for all three roles. During testing, the project owner approved a limited
deviation: separate models per role, NVIDIA for analysis, and a separate `rewrite` role. The specification file is
unchanged. The deviation and the code changes it required are recorded in
[`docs/PROJECT_NOTES.md`](docs/PROJECT_NOTES.md).

In mock mode the rewrite uses the `writing` role, as in the WP5 baseline. In real mode it uses `rewrite`.

## Requirements

- Python 3. Development and testing used Python 3.13.9; no minimum version is declared.
- Mock mode uses only the Python standard library.
- Real mode needs the OpenAI Python SDK (`openai>=3,<4`, see `requirements.txt`; tested with 3.57.0) and API keys
  for both Gemini and NVIDIA.

## Installation

```bash
git clone https://github.com/shuye84/BoAI-Orchestrator.git
cd BoAI-Orchestrator
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt   # only needed for real mode
```

The repository is private. Cloning it requires access to the repository on GitHub.

## API keys

Real mode reads two environment variables:

| Variable | Used by |
|---|---|
| `GEMINI_API_KEY` | research, writing |
| `NVIDIA_API_KEY` | analysis, rewrite |

Set them in your shell:

```bash
export GEMINI_API_KEY="<your-gemini-api-key>"
export NVIDIA_API_KEY="<your-nvidia-api-key>"
```

Or copy `.env.example` to `.env` in the repository root and fill in the values. At startup the program loads
`.env` into its environment; variables already set in the shell take priority. `.env` is listed in
`.gitignore`.

The startup summary shows only whether each key is `set` or `missing`, never its value. Mock mode does not need
either key.

## Running

Run the commands from the repository root:

```bash
# Run the pipeline in the mode set in config/config.json (mock by default)
PYTHONPATH=src python -m boai.main run

# Override the mode for this run only (config.json is not changed)
PYTHONPATH=src python -m boai.main run --mode mock
PYTHONPATH=src python -m boai.main run --mode real

# Inspect a saved run
PYTHONPATH=src python -m boai.main show <RUN_ID>
```

Each run uses the built-in demo task: *"Explain what multi-AI orchestration is and why it is useful."* There is
no option to pass a different task.

At the review prompt, type `approve` or `reject`. A rejection asks for feedback, which must not be empty.
Pressing Ctrl-C or ending input (EOF) at a prompt records an `aborted` event and exits with code 1.

Exit codes:

| Code | Meaning |
|---|---|
| 0 | the run finished (`Status: approved` or `Status: rejected`) |
| 1 | pre-flight failed (no run folder is created), a step failed, or review was aborted |

## Mock mode and real mode

| | Mock | Real |
|---|---|---|
| Network | none | one chat completion request per step |
| API keys | not read or checked | both required; checked before the run starts |
| OpenAI SDK | never imported | imported only when a real call is made |
| Output | placeholder text starting with `[MOCK <role>]` | model text |

Real-mode request settings:

- timeout 120 seconds per request;
- `max_retries=0` (no automatic retry, back-off or fallback model);
- no streaming, no structured output, no usage tracking.

When a real call raises an error from the SDK or the network (for example a timeout, connection error,
authentication error, rate limit or unknown model), or the provider returns an empty reply, the step is saved as
failed, the pipeline stops, and the program exits with code 1.

- SDK and network errors are recorded as `ProviderError`. The message starts with the original SDK error class,
  for example `APITimeoutError: Request timed out.`, and any occurrence of the current API key is replaced with
  `***`.
- An empty reply is recorded as `ValueError`.
- An interruption such as Ctrl-C during a real call is not converted into `ProviderError` (see Limitations).

## Testing and verification

WP1–WP5 were accepted and committed one package at a time between 2026-11-14 and 2026-11-19. WP6 was tested
from 2026-11-20 to 2026-11-27. Development used AI assistance for implementation and review. The project owner
approved each specification, directed the verification, and personally ran the real-API tests and the final
pre-commit checks in a local terminal.

WP6 tests, defined in section 7 of the specification:

| Test | What was checked | Result |
|---|---|---|
| M1–M5 | Offline mock regression: approve, reject → rewrite → approve, reject → reject, `show` of older runs against the WP5 baseline, mock without `.env` | Passed (run during implementation, before the real-API tests) |
| R0 | Minimal real Gemini request | Passed with `gemini-2.5-flash`. Earlier attempts with `gemini-3.8-flash` failed (HTTP 503 and connection errors), so that model was not used |
| R1, R2 | Pre-flight blocks a missing key and a placeholder model name without sending a request | Passed |
| R3 | Three real calls followed by approval | Passed, with three Gemini models (configuration at that time) |
| R4 | Full multi-provider run: Gemini research, NVIDIA analysis, Gemini draft, human rejection, NVIDIA rewrite, approval | Passed. Three earlier attempts ended with HTTP 503 from the provider |
| R5 | Unknown model name | Passed: HTTP 404, failed step saved, pipeline stopped, exit code 1 |
| R6 | Invalid API key; key redaction; exception chain | Passed: HTTP 400; neither the fake key nor the real keys appeared in records or terminal output; `__cause__` and `__context__` of the error were `None` |
| R7a | Connection refused (on a separate copy of the project) | Passed: `APIConnectionError` recorded at research |
| R7b | Timeout reduced to 1 second (on the copy only) | Passed: `APITimeoutError` recorded at research on the first attempt |
| R7c | HTTP 429 rate limit | Passed as a code review only, as the specification requires; not triggered live |
| Pre-commit | Search for both real API keys in the repository, run records and Git history; offline mock run | Passed. The mock run was made with Wi-Fi off and no keys set: three steps `ok`, `approved` |

Run records (`runs/`) and the detailed test evidence are kept locally and are not part of this repository. The R0
record is included as [`docs/WP6_R0_RESULT.md`](docs/WP6_R0_RESULT.md).

## Limitations

- The task is fixed to the built-in demo task.
- The rewrite regenerates only the writing step. It does not repeat research or analysis.
- No automatic retry. A temporary provider error (for example HTTP 503) ends the run; the user decides when to run
  again.
- The rate-limit path (HTTP 429) was verified by code review only.
- The R7b timeout test shows that a timeout is recorded correctly. It does not show at which network stage the
  timeout happened.
- The specification sets a budget of 40 real calls for the test phase. This is a testing rule, not a limit
  enforced by the program.
- Key redaction replaces exact occurrences of the current key value. Some deeper cases noted during R6 (for
  example values kept in traceback frames, and Ctrl-C during a real call, which is not wrapped as
  `ProviderError`) were left for later review and are outside the WP6 scope.
- If a key variable is set but empty in the shell while `.env` has a value, the startup summary shows `set`, but
  the pre-flight correctly rejects the run. The summary wording was not changed in WP6.
- Single-user command-line tool. There is no web interface, database or concurrent runs.

## Project status

WP6 is implemented, tested and committed. The program runs end to end in both modes with the configuration above.

This project is licensed under the [MIT License](LICENSE).
