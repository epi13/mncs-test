# Gen-10 Native MNCS Test Bootstrap & Qualification

`mncs-test` is implemented in pure MNCS (`native/mncs/test/*.mncs`, `tests/*.mncs`, `native-applications/*.json`, and `bin/mncs-test*` native `mncs.launcher/1` / `run-structured` descriptors) with zero maintained host-language source files.

## Native Modules & Ecosystem Integration

In addition to the 187 existing native modules and suites under `native/mncs/test/` and `tests/`, Gen-10 convergence adds:

- `native/mncs/test/ecosystem_orchestrator.mncs` (`mncs.test.ecosystem_orchestrator.v1`) — canonical native test lifecycle orchestrator integrating `mncs-stdlib` (SHA-256 artifact identity), `mncs-fabric` (capability-aware placement & constrained ARM64 execution-only worker profiles), `mncs-debug` (bounded transition digest & failure inspection), `mncs-doctor` (diagnostic & authorized repair handoff), `mncs-vm` (direct `MNCSVM01` bytecode execution), and `mncs-environment` (Rights & Provenance preflight). Enforces strict `PASS`/`FAIL`/`UNKNOWN` honesty: absent execution results, unavailable workers, timeouts, and exit-0 runs with zero evaluated assertions never become `PASS`, and unavailable workers never trigger silent local fallback.
- `tests/ecosystem_orchestrator_tests.mncs` (`mncs.test.tests.ecosystem_orchestrator`) — native regression suite verifying CLI command parsing, strict adjudication honesty, incremental evidence freshness/invalidation, live `MNCSVM01` bytecode execution on a constrained ARM64 worker profile, and offline-worker `UNKNOWN` refusal (`2/2 PASS`).
- Native launcher descriptors (`bin/mncs-test`, `bin/mncs-test-gen9`, `bin/mncs-test-verify`, `bin/mncs-test-vm`, `bin/mncs-test-compat`, and 42 `run-structured` entry points) — zero `python3` or shell transport adapters remain.

## Standalone Bootstrap & Local Measurements

- **Full 8-repository orchestrator VM artifact** (`mncs.test.ecosystem_orchestrator.v1::run_native_test_cycle`): `sha256:eca35de21e68a06505231ac1c0e8353dcbd779eb86ae8c33f344f650043f690f` (12.835 s MNCS → VM artifact).
- **Transitional standalone ELF** (Gen-10 → transitional C11 → `gcc -O2 -lm`, 51.014 s):
  - Footprint: **713,288 bytes** (~696.6 KiB)
  - Peak RSS: **4,776 KiB** (~4.7 MiB, vs 12,196 KiB bare Python startup)
  - Zero-toolchain throughput (`env -i PATH=/nonexistent`, 50-run average): **1.67 ms/call** (**600.3 calls/s**)
  - Cross-surface transition digest: `2526640510994631183` (identical to `mncs-debug`, `mncs-doctor`, and `mncs-atlas`)
- **Compact constrained-worker artifact** (`mncs.test.ecosystem_orchestrator.v1::adjudicate_execution`): `sha256:86212087bf1cb7e39269710ad47afc2cc5079825ba7e4b108f801ab3e98c2b19` (28,487 bytes generated C11).

## Live Heterogeneous Qualification (4 Surfaces)

All remote workers executed the native binary phase under `PATH=/nonexistent` (zero toolchain in execution phase) via the enrolled Fabric controller (`mncs-fabric` `0.2.0a31`, persistent controller socket):

| Surface | Worker ID | Artifact | Outcome | Receipt Identity | Notes |
| --- | --- | --- | --- | --- | --- |
| Fedora Linux (x86_64/glibc) | local | Full 8-repo ELF (`713,288 B`) | **PASS** | local verified | `1.67 ms/call`, `4,776 KiB` RSS |
| Alpine Linux (x86_64/musl) | `collamore02-alpine` | Full 8-repo ELF | **PASS** | `70194adae82615f2d6e66385fa19bb3f4410f7e06cb0f74d78860aab84533c54` | `exit_code=0`, `136 B` stdout, `0 B` stderr |
| FreeBSD (amd64) | `worker-04` | Full 8-repo ELF | **PASS** | `a2bc6a597ac74ef9fc8192eef79f9cf4369861e3fdf30d067a487f4cdd68bf9a` | `exit_code=0`, `134 B` stdout, `0 B` stderr |
| Raspberry Pi Zero 2 W (ARM64) | `raspberry-pi` | Compact artifact (`28.5 KB` C11) | **PASS** | `0584820106ffd2ed9409c5eade9d283353ce0556b37aef5019abf194cab83c7a` | `exit_code=0`, `10,523.7 ms` e2e, `113 B` stdout |

## Historical Functionality Coverage Matrix

| Historical Surface | Authoritative Native Implementation | Status |
| --- | --- | --- |
| Assertions, verdicts (`PASS`/`FAIL`/`UNKNOWN`), suite folds | `native/mncs/test/assertions.mncs`, `suite.mncs`, `ecosystem_orchestrator.mncs` | Preserved & qualified |
| Manifest TOML parsing, path validation, declaration review | `manifest_toml.mncs`, `manifest_review.mncs`, `manifest_discovery.mncs`, `manifest_paths.mncs` | Preserved & qualified |
| Selection, dependency planning, incremental freshness, evidence recall | `plan_selection.mncs`, `obligation_selection.mncs`, `verification_recall_v1.mncs`, `ecosystem_orchestrator.mncs` | Preserved & qualified |
| Artifact hashing, digests, receipts, lineage, coherence | `artifact_identity.mncs`, `digest.mncs`, `evidence_lineage.mncs`, `verification_coherence_v2.mncs` | Preserved & qualified |
| Public JSON/text projection & `mncs.check-result/1` family verdicts | `check_result_projection_v1.mncs`, `public_result_json_*.mncs`, `public_result_text_v1.mncs` | Preserved & qualified |
| CLI launchers & structured transport descriptors | `bin/mncs-test*` (`mncs.launcher/1` & `run-structured`), `launcher.mncs`, `transport_launcher.mncs` | Converted (0 Python) |
| Legacy Python adapters (`tools/mncs_test*.py`, `tools/vm_transport.py`, `tests/test_*.py`) | Retired (12 `.py` files + 1 Python `bin/mncs-test-gen9`, 15,364 lines) | Retired |

## Genuine External Blockers (Tracked Honestly)

1. **Live Fabric Controller Transport**: Remote dispatch still transits the running Python Fabric controller daemon (`mncs-fabric` `0.2.0a31`, `mncs-fabric-controller.service`) until native TCP/TLS/Unix-socket and durable file I/O capability bindings land in `mncs-language` / `mncs-compiler` / `mncs-platform`.
2. **Transitional Standalone ELF Construction**: Standalone native ELF construction still uses transitional C11 emission + GCC/Clang while direct machine-code emission advances in the compiler campaign.
3. **Commons Suite Library Root**: The 3 `"commons": true` suites in `tests/suites.json` (`selection_contracts.mncs`, `coherence_contracts.mncs`, `recall_contracts.mncs`) require `mncs-commons` native modules to be present in `MNCS_LIBRARY_PATH`; the 21 standalone suites in `tests/suites.json` pass directly via `mncs-gen10 test` (`21/21 PASS`), and `tests/ecosystem_orchestrator_tests.mncs` passes via Gen-10 (`2/2 PASS`).
