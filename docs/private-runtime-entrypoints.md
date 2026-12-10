# Private runtime entrypoints

Updated 2026-10-31 by Codex; exact runtime model not independently verified.

The existing CLI (`python -m web_content_fetcher` and `.cli`), MCP (`.mcp_server`), and UI (`.ui`, including start-web-ui.cmd) now share an optional runtime handoff. Importing the library does not trigger it. Without `config/local-runtime.json`, or with `enabled: false`, the old entrypoints behave as before.

`config/runtime.example.json` is a fictional, disabled template. The real local file is already covered by the project's `config/local*.json` ignore rule. Do not commit runtime paths, environment binaries or local acceptance receipts.

Activation requires an explicit local configuration, a SHA-256-bound validation receipt, successful dependency and entrypoint checks, an exact interpreter match and runtime fingerprints. Invalid configured runtimes fail closed instead of silently executing with different dependencies. A receipt must include `python`, `pip_check_exit_code: 0`, `entrypoint_tests_passed: true` and a `fingerprints` dictionary of absolute file paths to SHA-256 values (at least the interpreter; include package entry modules and dependency METADATA in actual acceptance). Parent stdin/stdout/stderr are inherited so MCP framing is not replaced by launcher output. Child exit status is returned.

Rollback is reversible: disable/remove only the local configuration, or set `WCF_USE_SYSTEM_PYTHON=1` for the individual process. This does not uninstall or modify the private or shared environment. Do not enable a runtime merely because synthetic tests passed.

## Current evidence boundary

The 2026-10-31 linked continuation built a strict private venv with `include-system-site-packages = false`, reusing verified local wheels and local installed dependency files. No network/model download, model execution, shared installation, or default activation occurred. Module resolution and targeted mocked-detector tests are distinct from model acceptance.

The shared Magika 0.6.3 dependency conflict was also present in the copied closure: on Windows it requires onnxruntime<=1.20.1, while the available local distribution is 1.21.0. The private runtime remains unactivated until that compatibility decision is resolved and `pip check` succeeds. Do not fabricate a passing activation receipt. Other optional backends are not installed by this minimal runtime; a future activation must explicitly account for which optional backends are supported.

## Rationale

Intent: make selected dependency adoption local and reversible. Decision: one small handoff helper used by existing main functions; unchanged default when unconfigured. Reason: avoid shared Python writes and preserve existing CLI/MCP/UI contracts. Evidence: runtime entry unit tests, private interpreter/module evidence and scoped CLI/UI-help/MCP-discovery checks. Scope: entrypoint handoff only; no capture behavior, service, port, registry or account changes. Rollback: retain the old defaults or revert only these new helper calls and files, preserving prior dirty edits.
