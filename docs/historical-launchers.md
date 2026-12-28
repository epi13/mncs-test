# Retired launcher interfaces

These examples document behavior before the Gen-10 conversion. They require retired adapters and are retained for comparison only.

The generation batch reads `tests/generation.json`. It checks each invocation, plan,
case and fold against the installed stage-three compiler digest and the
VM artifact identity. It also checks the expected pass and skip counts
for every group. After qualifying a new compiler, update the pinned digest
from the verified stage-three executable and rerun the batch.

## Gen 9 declaration runner

Run `bin/mncs-test gen9` for the self-suite, or supply one or more test
files. For example, run `bin/mncs-test gen9 tests/self_suite.mncs tests/provider_cross_module.mncs`.
Use repeated `--dependency FILE` arguments in dependency order for extra
modules. The compiler processes each suite root separately. The runner
includes the standard application and task modules and the Test core.

Bootstrap Gen 9 in the sibling compiler checkout first. Set
`MNCS_COMPILER_CHECKOUT`, `MNCS_STDLIB_ROOT` or `MNCS_VM` for a different
layout. The first run builds the discovery executable with GCC. Python
transports snapshots and build records and assembles the final report.
The MNCS generation VM application encodes argument prefixes, numeric
values, declaration pages and suite folds. It checks the VM option and plan
results against the native definitions before using their indices, verifies
the running total and verdict of every fold, and emits budget diagnostics.
The public report retains the VM's original build and execution records.
The internal generation-call/2 request carries plain observations. Its reply
pairs the raw VM response with checked control values.
Each call accepts up to 240 argument pages of 4096 bytes, a readiness
line within 1 MiB and a total stdout capture of 4 MiB. The selected compiler
builds the MNCS option parser separately from each test closure. The
`invocation` receipt records its build and execution. MNCS selects test
declarations, admits step budgets and sets the fold width. The
`plans` array records the planner build and VM execution for each
256-declaration page, including pages with no tests. Indices are
relative to the recorded offset in the original source inventory.
The planner is compiled separately so adding it consumes no dependency
slot in a test closure. The native suite folds up to 16 results at a time. Each case retains
its original source and declaration digests, byte offsets, callable,
build and execution record. Exit 0 means success, 1 a failed check and 3
an unsupported or incomplete run. A source without tests is an error.

The runner accepts up to 256 arguments. Use `--` before a source name that
starts with a dash. Both `--dependency=FILE` and `--step-budget=N` also work.
Option names must be spelled in full and budgets use unsigned ASCII decimal
digits. The VM inspects the first 64 bytes and byte length of each argument.
A decimal value must fit entirely in that prefix. File paths use their full
original bytes, even when an inline dependency exceeds the prefix.

This entry supports pure, zero-argument tests returning the native TestResult.
Use `--step-budget N` to select the VM step budget per test, from 1 through
1,000,000, with a default of 200,000. The upper bound matches the default
one-shot VM step envelope. If the admitted VM exhausts a resource, the runner
exits 3 without a suite verdict on stdout and writes a JSON diagnostic
(`mncs.test-gen9.execution-diagnostic/1`) to stderr. It preserves the sealed
artifact and test binding, requested step budget, VM outcome, resource limits
and usage. The same declaration can be rerun under an explicitly chosen
budget, with no change to its binding or assertions.
The original CLI remains available for manifest, effect and profile support.
The Gen 9 declaration digests are local to this evidence format.

## Family plans

The compatibility runner transports verification plans, obligation plans
and repository inventories to the MNCS validators. Use the Gen 10 compiler
with the `object_pages` projection. The verification digest omits only the
top-level plan ID, presentation extension, diagnostic annotations and
underscore-prefixed fields. The obligation digest omits only its own ID.
Both include nested keys and other extensions.

Relative verification source paths resolve beside the plan. Single-source
runs bind the declared path to the manifest source. Paired plans must agree
on the source and verification plan ID. The runner checks the bundled schema
pins unless a configured Commons schema is selected.

The validators accept up to 1,024 rows per list, including evidence and
obligations, and up to 4,096 UTF-8 bytes per identity. The structured input,
projection and execution limits also apply. Executor argument vectors are
limited to 16 entries and grant payloads to 4,096 bytes. An invalid plan
cannot widen selection to the full suite.

The VM integration obligation uses 15 arguments. It reuses the sibling
compiler and VM paths named by the process grants. Standalone callers can
still pass both paths explicitly after `--`. Both forms require the same
grants and step budget.

## Family verification

`bin/mncs-test-verify` evaluates one repository's verification obligations
the native way and reports one compact digest:

```bash
./bin/mncs-test-verify --repo . --format text
```

```text
mncs-test verify: mncs-test @ 157903ab14d7 (3 obligations, 7 tests considered) -> INCOMPLETE
  reused: 1 · executed: 0 · pass: 1 · fail: 0 · unknown: 2 ...
  [reused] mncs-test.identity-bound-provider-execution: PASS (reused)
  ...
```

The adapter measures Git state, file content and compiler inventory.
For each batch of up to 32 obligations, MNCS assembles the current and
recorded bindings separately. It expands an empty declaration list to
the wildcard and checks whether the executor has a single native source.
Legacy receipts without closure fields cannot establish cross-revision
reuse. The same checks apply to recalled evidence. Native coherence and
selection checks supply evidence and identities to the action policy. That policy chooses reuse, recall, execution or deferral, and lists
changed fields for dry runs. The adapter launches only a bound single-source
suite. The outcome application checks its exit code, declared verdict and
selected count against the folded test results before authorizing a receipt.
Truncated inventory produces UNKNOWN and no receipt. The adapter admits
authorized evidence to Store and atomically writes its local projection.

The Gen 10 evidence codec derives receipt filenames and Store prefixes,
hashes obligation, executor, inventory and execution documents, and seals
the timeless receipt core. Compact ASCII JSON keeps existing evidence IDs
stable across Unicode keys and values. The codec checks file receipts and
vault objects in batches of up to eight. It rejects mismatched obligations,
unsupported verdicts, malformed links and changed evidence. Run timestamps,
artifact paths and producer labels stay outside the evidence ID.

The history application checks exact test selection and closure trust in
one call for up to three scans of 64 candidates each. Each candidate carries
its own bound and test identities. Split requests preserve the original
offset. Position 64 means no candidate qualified. Combined runs count
once under selection. The recall counter covers standalone calls only.

The report application accumulates inventory pages of up to 32 rows. Pass
the preceding response's `totals` as the only element of `prior` for a
continuation. Concatenate the last heading, all bodies in order and the
last footer. Join each line's parts and append one newline. Exit codes are
0 for pass, 1 for failure, 3 for incomplete and 2 for a harness error.
A failure takes precedence over incomplete entries.

```bash
bin/mncs-test-verification-actions tests/fixtures/verification-report/actions.json .mncs/actions.json
bin/mncs-test-verification-outcome tests/fixtures/verification-report/regression.json .mncs/outcome.json
bin/mncs-test-verification-report tests/fixtures/verification-report/mixed.json .mncs/report.json
../mncs-language/target/release/mncs run-app native-applications/test-verification-report-integration.json --grant-structured test_artifact --step-budget 128000000
../mncs-language/target/release/mncs run-app native-applications/test-measured-coherence-integration.json --grant-structured test_artifact --step-budget 8000000
../mncs-language/target/release/mncs run-app native-applications/test-history-selection-integration.json --grant-structured test_artifact --step-budget 128000000
../mncs-language/target/release/mncs run-app native-applications/test-inventory-cases-integration.json --grant-structured test_artifact --step-budget 8000000
../mncs-language/target/release/mncs run-app native-applications/test-suite-requests-integration.json --grant-structured test_artifact --step-budget 8000000
../mncs-language/target/release/mncs run-app native-applications/test-verification-plan-integration.json --grant-structured test_artifact --step-budget 128000000
../mncs-language/target/release/mncs run-app native-applications/test-obligation-plan-integration.json --grant-structured test_artifact --step-budget 128000000
../mncs-language/target/release/mncs run-app native-applications/test-plan-command.json --grant-process runner=bin/mncs-test-compat --grant-structured results --step-budget 8000000 -- bin/mncs-test-compat ../mncs-language/target/release/mncs
```

From an entered MNCS session the same operation is one command:

```bash
mncs-env test <session> --checkout mncs-test
```

The invocation is routed through the session's bound
`mncs.test-verify/1` capability and recorded in the session store.

bin/mncs-test-compat discover|validate-manifest|run|run-check|replay ...
```

The native command does not silently discover manifests, launch subprocesses,
or fall back to Python. A legacy manifest or subcommand passed to
`bin/mncs-test` fails closed and points to the explicit compatibility adapter.
The compatibility adapter calls the native manifest discovery application.
The application requires Language 0378206 or a later build with
`fs_list_files`. To list manifests without the compatibility adapter,
use a relative request and output path from the repository root.

```bash
"$MNCS" run-app native-applications/test-manifest-discovery.json \
  --grant-fs manifests=. --grant-structured test_artifact --step-budget 8000000 \
  -- tests/fixtures/manifest-tree/request.json .mncs/manifest-paths.json
```

Set `recursive` to false in a request to restrict the search to the root
manifest and immediate TOML files in `tests/`. The result contains sorted
relative paths. See [the limits](docs/architecture.md#manifest-and-discovery).

The compiler exposes the same provider input directly:

```text
mncs test-inventory path/to/module.mncs
mncs compile path/to/module.mncs --exclude-tests
mncs compile path/to/module.mncs --include-tests --target research-bytecode
```

Production compilation excludes test declarations by default. `--include-tests`
is the explicit test-artifact policy used by `mncs-test`; `--exclude-tests`
states the production policy explicitly and is useful in build scripts.

`replay` is intentionally non-executing. It prints the recorded reproduction
command and run identity so a developer can choose to run it deliberately.

## Trust and bootstrap status

This campaign reaches `native_canonical` for the mncs-test application path:

```text
Stage 0  existing Rust/Python/bootstrap witnesses
Stage 1  host harness exercises the MNCS compiler/runtime
Stage 2  mncs-test launches MNCS-native tests
Stage 3  mncs-test executes its own native suite
Stage 4  native canonical path; host implementation retained only as oracle
Stage 5  future: remove compatibility implementation after corpus parity
```

The normal first-class runtime path uses one compiler invocation, one backend
artifact, one retained `mncs-embed` session, one test batch, and native suite
fold calls over that same session. If the native compiler/runtime is missing,
the command fails closed. Python remains a file/process/ctypes
compatibility boundary and independent oracle; it is not a canonical runner,
assertion engine, or verdict engine.
Independent Rust/Python tests remain valid where they are differential
witnesses or platform-specific action checks.
