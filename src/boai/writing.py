"""Writing step: receives the analysis output and returns a result dict."""

from . import providers

ROLE = "writing"


def run(analysis_output, config):
    spec = config["roles"].get(ROLE)
    if not spec:
        raise RuntimeError(f"no '{ROLE}' role in config")
    prompt = f"ROLE={ROLE}\n{analysis_output}"
    output = providers.complete(spec["provider"], spec["model"], prompt, config["mode"], config["providers"].get(spec["provider"]))
    return {
        "step": ROLE,
        "provider": spec["provider"],
        "model": spec["model"],
        "input": analysis_output,
        "output": output,
        "status": "ok",
    }


REWRITE_ROLE = "rewrite"


def run_rewrite(rewrite_input, config):
    """Rewrite after a human rejection; the record keeps step 'writing'.

    REAL mode uses roles.rewrite. MOCK mode keeps the bf8a8db baseline and uses roles.writing.
    """
    if config["mode"] != "real":
        return run(rewrite_input, config)
    spec = config["roles"].get(REWRITE_ROLE)
    if not spec:
        raise RuntimeError(f"no '{REWRITE_ROLE}' role in config")
    prompt = f"ROLE={ROLE}\n{rewrite_input}"
    output = providers.complete(spec["provider"], spec["model"], prompt, config["mode"], config["providers"].get(spec["provider"]))
    return {
        "step": ROLE,
        "provider": spec["provider"],
        "model": spec["model"],
        "input": rewrite_input,
        "output": output,
        "status": "ok",
    }
