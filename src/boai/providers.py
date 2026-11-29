"""The single entry point for all model calls.

MOCK mode produces a fake reply locally: no network, no API keys, no clients,
and the openai package is never imported.
REAL mode calls an OpenAI-compatible chat completions endpoint (one request,
no retries, no streaming).
"""

import os

REQUEST_TIMEOUT_SECONDS = 120
SNIPPET_LENGTH = 60

SYSTEM_PROMPTS = {
    "research": (
        "You are the research step of a multi-AI orchestration pipeline. "
        "Gather and organize the key facts and context needed for the task. "
        "Be factual and concise."
    ),
    "analysis": (
        "You are the analysis step of a multi-AI orchestration pipeline. "
        "Analyze the task and the research provided: identify the core points, "
        "structure, and implications. Be clear and concise."
    ),
    "writing": (
        "You are the writing step of a multi-AI orchestration pipeline. "
        "Write the final piece based on the task, research, and analysis provided. "
        "If previous writing and review feedback are included, revise according to the feedback."
    ),
}


class ProviderError(Exception):
    """A real provider call failed. The message never contains the API key."""


def complete(provider, model, prompt, mode, endpoint=None):
    """Return a string reply. The first prompt line must be ROLE=<role>.

    endpoint is the provider's config dict (base_url, api_key_env); mock ignores it.
    """
    if mode == "real":
        return _real_complete(provider, model, prompt, endpoint)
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


def _redact(text, api_key):
    """Replace every occurrence of the current key value with '***'."""
    if not api_key:
        return text
    return text.replace(api_key, "***")


def _real_complete(provider, model, prompt, endpoint):
    # Steps (1)-(4): validate everything locally. None of these may reach the network.
    first_line, _, body = prompt.partition("\n")
    if not first_line.startswith("ROLE="):
        raise ValueError("prompt must start with a 'ROLE=<role>' line")
    role = first_line[len("ROLE="):]
    if role not in SYSTEM_PROMPTS:
        raise ValueError(
            f"unknown or empty role {role!r}; expected one of: {', '.join(SYSTEM_PROMPTS)}"
        )

    if not isinstance(endpoint, dict):
        raise ValueError(f"provider {provider!r} has no endpoint config (role {role!r})")
    for item in ("base_url", "api_key_env"):
        if not endpoint.get(item):
            raise ValueError(f"provider {provider!r} config is missing '{item}' (role {role!r})")

    key_env = endpoint["api_key_env"]
    api_key = os.environ.get(key_env)
    if not api_key:
        raise ValueError(
            f"environment variable {key_env} is not set or empty "
            f"(provider {provider!r}, role {role!r})"
        )

    system_prompt = SYSTEM_PROMPTS[role]

    # Steps (5)-(6): build a throwaway client and send exactly one request.
    # The original exception is reduced to two plain strings (class name and
    # key-redacted text) and the except block is left BEFORE raising, so the
    # ProviderError carries no __cause__ and no __context__.
    response = None
    failure = None
    try:
        from openai import OpenAI

        client = OpenAI(
            base_url=endpoint["base_url"],
            api_key=api_key,
            timeout=REQUEST_TIMEOUT_SECONDS,
            max_retries=0,
        )
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": body},
            ],
        )
    except Exception as exc:
        failure = (type(exc).__name__, _redact(str(exc), api_key))
    if failure is not None:
        raise ProviderError(f"{failure[0]}: {failure[1]}") from None

    # Steps (7)-(8): the reply must be a non-empty string.
    content = None
    choices = getattr(response, "choices", None)
    if choices:
        message = getattr(choices[0], "message", None)
        content = getattr(message, "content", None)
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"empty response from provider {provider!r} model {model!r}")
    return content
