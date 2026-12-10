# Extraction-only runtime routing

2026-11-01, Codex / gpt-6.1-sol. No model/reasoning setting changes.

## Contract

`config/local-runtime.json` can enable `mode: extraction`. This deliberately does **not** re-execute CLI, MCP or UI in the private environment. They retain the caller's Python, Playwright and Crawl4AI. Only the Trafilatura HTML extraction step runs in the validated private interpreter; returned text/metadata rejoin the existing extraction quality, fallback and archive flow. Readability, builtin extraction, document routing and attachment conversion are not moved by this mode.

The subprocess accepts one JSON request (`html`, `url`, `title`) over stdin, not command-line content or credentials. It returns the existing ExtractionResult fields as JSON. Provenance includes actual private interpreter, Trafilatura version and `route: private`. Exceptions, invalid results and timeouts use the previous local extraction and annotate `route: local_fallback`, an error type and an extraction error entry. No error output or HTML is printed into launcher logs. Payloads are capped at 8 MiB; the timeout is bounded to 0.05-60 seconds.

## Local setup and supervision

The disabled fictional runtime.example.json is a template only. The actual local file is ignored by Git. Runtime validation binds the private interpreter, dependency metadata/entry modules, extraction worker and local process supervisor to SHA-256 fingerprints and requires the prior successful dependency/entrypoint checks. `process_supervisor` points to the existing reviewed local Windows runtime module providing WindowsJob; it is not vendored into WCF. This mode currently supports Windows only, with local fallback elsewhere.

The owned worker is created suspended, assigned to a kill-on-close Job Object, then resumed. A timeout terminates the owned job and drains/reaps the worker. No unrelated processes are stopped. This supervision is distinct from the outer resource gate used for development tests.

Rollback: set `WCF_USE_SYSTEM_PYTHON=1` for a process, or disable the local configuration. This returns extraction to the previous local implementation without changing browser/backend environments or uninstalling anything. A changed/missing validation artifact also falls back with a diagnostic instead of silently claiming private execution.

## Evidence boundary

Opt-in `WCF_ROUTING_TESTS=1` tests exercise real private worker success, real nonzero exit, actual timeout/job cleanup and local fallback. Legacy backend dispatch is checked with a synthetic mocked capture, not a live browser. The CLI probe calls the actual parser/fetch/archive pipeline with synthetic HTTP input and confirms private extraction provenance in its machine-readable output. This proves adopted routing for synthetic content, not successful live authenticated capture, OCR/model inference or complete real-world article extraction.

MarkItDown remains installed in the private environment, but attachment routing is unchanged and model acceptance remains unperformed. Existing historical blocked receipts are not rewritten by successful routing adoption.

## Change rationale

Intent: adopt the updated extraction dependency without losing old browser backends. Decision: small single-request bridge plus one extraction dispatch wrapper, reusing runtime validation and the existing process supervisor. Reason: whole-entrypoint switching would remove optional backends from the minimal environment. Evidence: actual synthetic process/CLI tests and runtime provenance. Scope: extraction only; no transport rewrite, service restart, shared Python or registry changes. Rollback: disable the ignored local configuration or remove only this bridge/wrapper, preserving pre-existing edits.
