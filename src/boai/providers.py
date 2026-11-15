"""The single entry point for all model calls.

MOCK mode produces a fake reply locally: no network, no API keys, no clients.
REAL mode is not implemented yet.
"""

SNIPPET_LENGTH = 60


def complete(provider, model, prompt, mode):
    """Return a string reply. The first prompt line must be ROLE=<role>."""
    if mode == "real":
        raise NotImplementedError("REAL mode is not implemented yet")
    if mode != "mock":
        raise ValueError(f"unknown mode: {mode!r}")
    return _mock_complete(provider, model, prompt)


def _mock_complete(provider, model, prompt):
    first_line, _, input_text = prompt.partition("\n")
    if not first_line.startswith("ROLE="):
        raise ValueError("prompt must start with a 'ROLE=<role>' line")
    role = first_line[len("ROLE="):]
    snippet = input_text[:SNIPPET_LENGTH]
    ellipsis = "..." if len(input_text) > SNIPPET_LENGTH else ""
    return f"[MOCK {role}] ({provider}/{model}) received: \"{snippet}{ellipsis}\""
