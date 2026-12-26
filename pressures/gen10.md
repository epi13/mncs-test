# Gen 10 runner validation

The Gen 10 compiler resolves P-018. Language 8f2c934 and Stdlib 053c71f
supply the opt-in ProcessCapture result used by the Test capture application.
The one-shot operation exposes both bounded streams through pages.
ProcessObservation and ProcessResult retain the existing 1024-byte window.
The lifecycle and retained VM session work in P-001 and P-006 stays open.

Run these from the Test root with the Gen 10 compiler installed. The
runner still uses the Gen 9 transport command. The planner, test cases
and folds run on the selected compiler.

```bash
export MNCS_COMPILER_GENERATION=10
bin/mncs-test gen9 --dependency ../mncs-stdlib/library/core/bytes.mncs \
  --dependency ../mncs-stdlib/library/std/decimal.mncs \
  --dependency native/mncs/test/gen9_plan.mncs \
  --dependency native/mncs/test/generation_options.mncs tests/generation_options.mncs
bin/mncs-test gen9 --dependency native/mncs/test/manifest_paths.mncs tests/manifest_paths.mncs
bin/mncs-test gen9 --dependency ../MNCS-Commons/src/mncs_commons/mesh/mncs/commons/family/obligations.mncs --dependency native/mncs/test/verification_coherence.mncs --dependency native/mncs/test/verification_coherence_v2.mncs --dependency native/mncs/test/verification_recall_v1.mncs tests/recall_contracts.mncs
bin/mncs-test gen9 --dependency native/mncs/test/inventory_filter_v2.mncs tests/inventory_filter.mncs
bin/mncs-test gen9 --dependency native/mncs/test/exact_identity_selection_v2.mncs tests/identity_windows.mncs
bin/mncs-test gen9 --dependency native/mncs/test/gen9_plan.mncs \
  tests/self_suite.mncs tests/provider_cross_module.mncs \
  tests/runner_policy.mncs tests/gen9_contracts.mncs
bin/mncs-test gen9 --dependency native/mncs/test/execution_adjudication_v1.mncs \
  --dependency native/mncs/test/process_transport_adjudication_v1.mncs \
  --dependency native/mncs/test/result_summary_v1.mncs \
  --dependency native/mncs/test/compile_verdict_v1.mncs \
  tests/execution_contracts.mncs tests/process_contracts.mncs \
  tests/summary_contracts.mncs tests/compile_contracts.mncs
bin/mncs-test gen9 --dependency ../mncs-stdlib/library/std/process.mncs \
  --dependency native/mncs/test/process_capture.mncs tests/capture_contracts.mncs
bin/mncs-test gen9 \
  --dependency ../mncs-stdlib/library/std/budget.mncs \
  --dependency native/mncs/test/verification_selection_v1.mncs \
  --dependency native/mncs/test/selection_pages.mncs \
  tests/selection_work.mncs tests/selection_admission.mncs tests/selection_pages.mncs
bin/mncs-test gen9 \
  --dependency ../mncs-stdlib/library/core/sequences.mncs \
  --dependency ../mncs-stdlib/library/std/process.mncs \
  --dependency native/mncs/test/process_capture.mncs \
  --dependency native/mncs/test/batch.mncs \
  tests/batch_contracts.mncs
bin/mncs-test gen9 --dependency ../mncs-stdlib/library/core/sequences.mncs --dependency native/mncs/test/digest.mncs tests/digest_contracts.mncs
bin/mncs-test gen9 --dependency ../MNCS-Commons/src/mncs_commons/mesh/mncs/commons/family/obligations.mncs --dependency native/mncs/test/verification_coherence.mncs tests/coherence_contracts.mncs
```

The provider and selection commands below also use the selected compiler.
The process precedence test covers all 32 flag combinations. The five new
suites add 30 declarations. They exercise native decisions independently
of the Python integration checks that still cover transport. The 4096-byte
repeat in capture_contracts requires the updated Gen 10 emitter.

The three selection suites add 27 declarations covering costs, admission
and page boundaries. The twelve entrypoint applications in the project
manifest require Language 623682f or later and explicit grants.
They check status, launcher behavior, compatibility, structured commands and
Gen 10 execution receipts across the integration fixtures and all 22 suites.
Two entries check family selectors against the current inventory and a fixture.
The coherence suite covers reuse, conflicts, external admissions, selection
and queue limits in twelve native tests.

Five identity window tests cover last-row selection, prefix and suffix mismatches, full pages and empty inventories. The self-suite includes one intentional skip. The new capture application preserved
67,202 stdout bytes from self_suite in 17 pages. This exercises a single
child process. The production runner still manages retained sessions in Python.

## Retained VM identity test

Language 72fbf60 supplies Profile 0.19 `structured_publish` and contextual
`module` record fields. The [session regression](../docs/CANONICAL_VM.md)
publishes a compiler artifact and validates a complete three-call VM transcript
in MNCS. It sends all requests before reading the results. A runner that
constructs the next request from the prior response still needs interactive
I/O for a live process. Language 649a768 accepts up to 131,072 nodes for captured JSON.
This covers the application-build/4 response including its VM artifact.
Typed file reads retain the 32,768-node limit.

## Inventory filtering and semantic recall

The inventory filter compares byte slices in MNCS, including matches
across UTF-8 segments. Larger inputs use a 2048-start window. MNCS checks
the fragment lengths, advances the window and carries possible starts
to the next fragment. The transport no longer scans text to estimate
work or falls back to Python substring matching. The structured entry
test follows a full window through the final surviving start.

The compiler must preserve lexical scope at the first conditional inside
and after a loop. Indexed elements and slices need the same view widening
as named values of the same element type, including in record fields.
The inventory suite exercises both paths. The recall suite checks each
semantic input, closure trust and newest-first history selection. The
remaining verifier integration tests exercise receipt reuse through the
Store and reject changed semantics.

## Mixed compiler cache verification

For P-012, set `MNCS_NATIVE_CACHE_TRACE=1` and point
`MNCS_NATIVE_APPLICATION_CACHE_DIR` at one fresh writable directory.
Run the selection example from the README three times, changing only
`MNCS` from release to debug and back to release. Expect distinct cold
keys for both applications (selection and its identity digest) across
builds and two hits for the last run. Compare all three result documents.
The native structured-entry check also consumes inline byte literals
as schema arguments. A 65-byte schema must fail elaboration.

## Historical Gen 9 results

Test baseline `a663e79`, Compiler `a543560`, VM `30c5c87`, Language
`122ac5f`, Stdlib `4308286`. The project manifest runs the six native
suites independently and retains the host integration checks.

| Native declarations | Language release | Gen 9 |
| --- | --- | --- |
| Self-suite and second module | 7 passed, 1 explicit skip | 7 passed, 1 explicit skip |
| Runner failure and exit policy | 24 passed | 24 passed |
| Selection pages, budgets and suite folds | 6 passed | 6 passed |
| Provider receipt matching | 4 passed | UNKNOWN at VM emission |
| Evidence reuse and missing identities | 3 passed | UNKNOWN at VM emission |

The default Gen 9 runner and the release compiler use different
inventories. Compare results within each lane. The runner refuses a
source with no declarations selected, even if other sources have tests.

## Compiler reproduction

The [small reproducer](nested_identity_views.mncs) needs only the core
Test modules. Run each command independently from the Test root.

```bash
../mncs-language/target/release/mncs test pressures/nested_identity_views.mncs --library native --library ../mncs-stdlib/library --format json
bin/mncs-test gen9 pressures/nested_identity_views.mncs
bin/mncs-test gen9 --dependency ../mncs-stdlib/library/core/sequences.mncs --dependency native/mncs/test/provider_protocol/v1.mncs --dependency native/mncs/test/provider.mncs tests/provider_receipts.mncs
bin/mncs-test gen9 --dependency ../MNCS-Commons/src/mncs_commons/mesh/mncs/commons/family/obligations.mncs --dependency native/mncs/test/obligation_selection.mncs tests/selection_contracts.mncs
```

Language passes the small case. Gen 9 exits 3 before returning a verdict
on all three invocations. The refusal is `vm_emit error_code=4` at
(function, block, instruction) (0,0,2), (3,0,14) and (0,0,6) respectively.
The single-record case isolates nested views. Confirm the larger cases
again after fixing it because that diagnostic can cover multiple causes.
See [P-018](MNCS-TEST-P-018.json). The related Commons record describes
a different backend.

## Gen 9 host dependencies

* Compiler discovery and sealing are exposed through Compiler's
  `tools/gen9_discovery.py` and `tools/gen9.py`. Test uses an independent
  sealed MNCS planner, then transports the original declarations into the
  compiler and verifies each invoked VM reference. Removing this bridge
  requires a typed compiler service for snapshot, build and admission,
  or equivalent native artifact access. Keep the original source hashes,
  declaration offsets, signatures and VM artifact identities.
* The existing Gen 9 runner uses a VM session and publishes full receipts.
  The legacy Stdlib process observation carries at most 1024 bytes per stream.
  Even a single native result exceeds that limit. An artifact or streaming
  interface must retain the complete response, including budget exhaustion.
  See [P-001](MNCS-TEST-P-001.json) and [P-006](MNCS-TEST-P-006.json).
* The Python compatibility runner still handles manifest discovery,
  process isolation, artifact I/O and legacy evidence. The family verifier
  also uses Python for checkout measurement and Store access. Shell
  launchers bind fixed capability grants. Preserve integration checks
  for those interfaces until their replacements run end to end.

The family verifier runs four declaration suites and the native
application-build integration. The latter supplies fresh external evidence
to the MNCS coherence policy. A dry run, insufficient execution budget,
missing sibling tool or failed integration supplies no new evidence.
The verifier still uses Python to launch the fixed command and transport
the evidence. The compiler request, VM calls and verdict checks run in MNCS.

## Digest transport

The report and verifier entries use profile 0.19 structured projection for
wire aliases and optional locations. Paged application output and typed
JSON encoding carry reports past the flat 1024-byte limit. The digest
integration check exercises both formats, omitted failures, malformed
vocabulary, old schemas and absent or null spans.

## Receipt selection

The verification consumer sends measured scan sizes to the native batch
planner. Its eight-scan cursor carries the open comparison batch forward.
The structured-entry regression checks all 520 assignments in a full window
under the existing 1048576-step ceiling.

The long-identity verifier case previously exhausted that ceiling during
comparison. Profile 0.19 compares equal-typed byte sequences directly using
unsigned lexical order. The selection admission suite exercises twelve
scans containing 800-byte and 930-byte identities with mixed receipt coverage.

## Argument and fold transport

The runner passes bounded byte prefixes and lengths to the selected
compiler's option parser. Gen 9 can receive these nested views from the VM
session. It rejects construction of the nested argument literals in
`tests/generation_options.mncs` at vm_emit with error code 4. Gen 10
executes all seven declarations, including slot 255. The original four
Gen 9 suites still run with 37 passes and one intentional skip.

The batch pin follows the two matching stage hashes in Compiler 535ce92.
The runner checks the artifact identity on both the execution record and
the session response. The VM supplies wire values for subsequent folds.
The integration test crosses a 16-case fold boundary and checks the
reported compiler and invocation identities without a Language fallback.


## Public result summaries

Language 623682f exposes optional objects and tagged JSON scalars to
`structured_project`. Test now decodes heterogeneous result rows and
checks numeric counts in `native/mncs/test/summary_rows.mncs`. The
compatibility runner no longer recovers a declined summary by interpreting
fields in Python. `tests/structured_entries.mncs` checks publication and
refusal at the same command boundary used by direct MNCS callers.

## Run and lineage identities

Language adf8b81 adds compact JSON page projection and streaming SHA-256
in both execution engines. Test now sends the source records directly.
The identity integration covers Unicode, escaping, missing fields, nulls,
legacy object statuses, long fields, ordered batches and failure atomicity.
Runner transport remains open.

## Artifact and library identities

Language 3e9777a adds ordered digest grants for file and stdin streams.
The native artifact integration checks padding boundaries, binary data,
a file larger than 2 MiB, duplicate grants, nested Unicode paths, the
512-entry tree bound and refusal of a 513th entry. The adapter still
enumerates library paths and launches the native applications.
