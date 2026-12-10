# Selected extraction dependencies

## Current adoption note (2026-11-01)

The candidate-stage account below is historical. Trafilatura 2.3.1 and MarkItDown 0.1.9 were subsequently installed in a dedicated validated environment, leaving shared Python unchanged. Extraction-only routing is now adopted for synthetic CLI/archive use; see [extraction-runtime-routing.md](extraction-runtime-routing.md). Browser orchestration remains in the original interpreter. MarkItDown attachment consumers have not been migrated by this routing change, and detector/model acceptance is still not claimed. Do not apply these constraints to the shared Crawl4AI environment: its lxml requirement is incompatible. The dependency declarations are an upgrade candidate, not proof that every optional-extra combination is installable.

Updated 2026-10-31 by Codex (exact runtime model not independently verified).

## Scope and provenance

The selected baseline is Trafilatura 2.3.1 (Apache-2.0) and MarkItDown 0.1.9 (MIT), used as dependencies, not vendored or rewritten. Official PyPI wheels were checked against their published SHA-256 digests and their actual Python source and METADATA reviewed. `constraints-upstream-selected.txt` fixes the selected versions and necessary Trafilatura dependencies; it is not a full environment lock. No Scrapling, browser, model, or unrelated optional upgrade is included.

Trafilatura 2.3.1 requires charset-normalizer>=3.5.2, htmldate>=1.11.0, lxml>=6.1.3 and urllib3>=2.8.0; htmldate also requires dateparser>=1.4.3. The existing courlan/justext requirements must still be checked by the environment owner. MarkItDown requires certifi>=2026.10.19 and accepts magika>=0.6.1,<2. Its optional DOCX extra requires mammoth>=1.12.2,<2; DOCX adoption was not verified in this update. Do not install `all` to resolve that optional requirement.

## Validation and limitations

`tests/test_selected_upstream.py` is explicitly opt-in with `WCF_SELECTED_UPSTREAM_TESTS=1`. It covers duplicate paragraphs/inline code, source metadata, fragmented nonseekable streams, 64 KiB response reads, late Unicode, UTF-8 boundary sampling, and the existing attachment output/digest contract. Inputs are synthetic; the response is not an actual HTTP request. The existing extractor coverage recovery tests are also included in the scoped candidate run.

MarkItDown constructs a Magika detector even with built-in converters disabled. The opt-in tests replace that detector and supply explicit stream metadata, then exercise the real plain-text converter and WCF attachment adapter. This proves neither live detector/model behavior nor end-to-end PDF/DOCX/OCR support. Default tests skip this opt-in class rather than silently initializing a model.

Candidate validation is distinct from runtime adoption. The registered CLI/MCP/UI currently resolve the shared Python installation. Changing this file or validating a candidate directory does not upgrade that installation. Its single writer must verify idle ownership, dependency/reverse-dependency compatibility, rollback artifacts, and the exact executable before applying the selected constraints. Never replace packages while the shared environment is occupied.

After approved installation, the owner should run the opt-in tests and `pip check` in the actual executable, record imported package locations/versions, and keep prior wheels for rollback. A pre-existing incompatible dependency must be reported separately, not fixed by an unrelated upgrade. An actual full MarkItDown check additionally needs authorization for its detector model.

## Change rationale

- Intent: adopt the selected upstream duplicate-text, stream, and encoding fixes without adding another extractor.
- Decision: narrow dependency ranges, selected constraints, opt-in synthetic tests; leave adapters and unrelated dirty edits unchanged.
- Evidence: official wheel source/METADATA and the scoped candidate test receipt; shared-runtime adoption remains a separate gate.
- Scope: dependency declarations and these tests/documentation only. No production install, service restart, or live content operation is implied.
- Rollback: revert only this upgrade's three dependency lines and added constraints/test/document; environment owner may restore recorded prior wheels after its own occupancy/compatibility checks. Preserve all pre-existing changes.
