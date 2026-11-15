BoAI Orchestrator — Project Rules

Fixed pipeline only: research → analysis → writing → human review. Never add steps, agents, or an AI manager layer; the execution order lives in workflow.py as plain deterministic code.

The reviewer is a human. Never call a model for the review step.

On rejection, only the writing step re-runs, at most workflow.max_rewrites times (default 1). Never loop indefinitely.

All model calls go through the single interface in providers.py. API keys come from environment variables only; never hardcode a key, and never write one into config.json, .env.example, or any file that will be committed.

Every step reads its inputs from, and writes its output to, the run folder as JSON. Any error must name the failing step and the reason.

Do not add a database, web framework, message queue, Docker, or any dependency the current work package does not need. Do not add features that are not in the spec; ask first.

Work in small packages: build only the package I ask for, then stop and wait for me to run it.

MOCK mode must not make network requests, validate API keys, or initialize real model clients. REAL mode may initialize model clients only when explicitly selected.

Never overwrite, delete, or modify existing files outside the current work package. Before changing an existing file, inspect it and explain the intended change.
