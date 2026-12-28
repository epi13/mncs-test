# mncs-test

## Run a native suite

Install Gen-10 as `mncs-gen10` on PATH. Place `mncs-stdlib` and `MNCS-Commons` beside this checkout. In a linked worktree, the sibling paths are relative to the worktree root. The ecosystem suite also needs the VM, Platform, Fabric, Doctor, Debug and Environment source trees. See [CI](.github/workflows/ci.yml) for the pinned layout.

```bash
export MNCS="$(realpath "$(command -v mncs-gen10)")"
export MNCS_COMPILER_GRANT="compiler=$MNCS"
bin/mncs-test tests/self_suite.mncs --format text
bin/mncs-test-integration structured-entries
```

The suite launchers supply Test and Stdlib explicitly so Windows drive letters remain intact. Use a separate `--library ROOT` for each additional import root.

The self-suite has six passes and one deliberate skip. The 26 suites in [.mncs/project.json](.mncs/project.json) cover 172 declarations. Linux also runs seven native integration applications, including invalid compiler rejection and structured output checks. Integration routes use fixed capabilities. Run them from the repository root.

The `gen9` and `vm` selectors and the compatibility and verification launchers forward one suite to Gen-10. They do not implement the old multi-file runner, independent VM transport or repository discovery. The [historical checks](docs/historical-launchers.md) for generation receipts require the retired runner. The forwarding checks exercise the current interface only.

## Compiler cache

Use the Gen 10 compiler with `run-app --workspace-cache ROOT` support.
The adapter passes the Test checkout as ROOT even for temporary descriptors.
The compiler shares a bounded cache across linked worktrees, with separate
toolchain namespaces. Set `MNCS_NATIVE_APPLICATION_CACHE_DIR` to override
placement. Exported trees fall back to `.mncs/cache/toolchains`.

## Structured commands

The provider, selection, inventory page, digest, public JSON, summary, adjudication and both coherence executables are
`mncs.structured-entry/1` data files. Each selects one MNCS application,
its positional artifact paths, structured grants and step budget. Set
`MNCS` to the rebuilt Language compiler for direct execution on GNU env.
For other environments pass the entry file directly to the compiler.
Run these examples from the repository root.

```bash
export MNCS="$(realpath "$(command -v mncs-gen10)")"
bin/mncs-test-selection tests/fixtures/structured/selection.json .mncs/selection.json
bin/mncs-test-evidence-recall tests/fixtures/evidence-recall/selection.json .mncs/recall.json
bin/mncs-test-evidence-lineage tests/fixtures/evidence-lineage/fork.json .mncs/lineage.json
bin/mncs-test-receipt-selection tests/fixtures/receipt-selection/strict-subset.json .mncs/receipt.json
bin/mncs-test-summary tests/fixtures/structured/summary.json .mncs/summary.json
bin/mncs-test-public-json tests/fixtures/public-json/json-chunks-preserve-utf8-across-boundaries.json .mncs/public.json
"$MNCS" run-structured bin/mncs-test-digest tests/fixtures/structured/digest.json .mncs/digest.json
```

## Manifest review

Use the Gen 10 release compiler with 4,096-byte structured projection
policies and scalar text inspection. Supply a `mncs.test.manifest-review/1`
request containing one `manifest` object with its original fields.

```bash
bin/mncs-test-manifest-review tests/fixtures/manifest-review/wide.json .mncs/review.json
"$MNCS" run-app native-applications/test-manifest-review-integration.json --grant-structured test_artifact --step-budget 128000000
```

Check `valid` in the `mncs.test.manifest-review-result/1` response. Join
`error` in order for the first diagnostic. A successful review supplies
header defaults, normalized grants, test kinds, tags, diagnostic prefixes
and the flag indicating when to supply empty arguments. Preserve explicit
argument values from the source row at the same index.

For TOML input, run the Gen 10 reader directly. The response contains
the same review under `review`. On success, concatenate `pages` to recover
the original manifest values as JSON, including opaque arguments and
extensions. A rejected manifest returns no pages. Invalid syntax, dates,
times and non-finite numbers fail at the input boundary.

```text
bin/mncs-test-manifest-toml mncs-test.toml .mncs/manifest.json
"$MNCS" run-app native-applications/test-manifest-toml-integration.json --grant-structured test_artifact --grant-process compiler="$MNCS" --step-budget 128000000 -- "$MNCS"
```

The separate header and declaration commands remain available for callers
using the earlier formats. Use a `manifest` object
with schema `mncs.test.manifest-input/1` for header and grant validation
and a `tests` array with schema `mncs.test.declarations/1` for declaration
validation. Check `valid` and `issue_code` in the output, since an invalid
manifest can still produce a successful validation report.

```bash
bin/mncs-test-manifest-header tests/fixtures/manifest-input/grant-4096.json .mncs/header.json
bin/mncs-test-manifest-declarations tests/fixtures/manifest-input/declarations.json .mncs/declarations.json
"$MNCS" run-app native-applications/test-manifest-input-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

Use distinct relative input and output paths. Choose a shared disposable
cache with `MNCS_NATIVE_APPLICATION_CACHE_DIR`. The compiler separates builds
using its embedded build receipt. Structured entries otherwise use the
descriptor cache. The compatibility adapter selects the compiler's shared workspace cache.

## Repository executors

The Cargo selector reads workspace packages, resolution nodes and filesystem
observations in package order. It resolves the package flag, walks only
workspace dependencies, and emits sorted test targets with their argument
vectors. Package fingerprints use the dependency directories. Target
fingerprints use the manifests, source trees and build scripts in
`target_paths` plus the individual target's source file. An empty resolved
source path excludes a target outside the workspace.

```bash
bin/mncs-test-cargo-targets tests/fixtures/cargo-targets/workspace.json .mncs/cargo.json
"$MNCS" run-app native-applications/test-cargo-targets-integration.json --grant-structured test_artifact --step-budget 128000000
```

The repository executor reviews the plan twice. It first selects reusable
evidence and pending commands, then checks observations against obligation,
executor and compiler test identities. A missing exit status, missing evidence
or an empty required test set yields UNKNOWN. The environment rule keeps
unrelated inherited keys and sets MNCS_LIBRARY_PATH only from declared
libraries. The process adapter resolves paths and supplies environment values.

The Gen 10 request builder produces the canonical debugger request and the
retained session call together. Optional JSON pages preserve the distinction
between an absent argument field and an explicit null. The integration test
checks the manifest grant against both request formats and verifies complete
request digests, including the ungranted case.

```bash
bin/mncs-test-repository-execution tests/fixtures/repository-execution/exit.json .mncs/execution.json
bin/mncs-test-executor-environment tests/fixtures/repository-execution/environment.json .mncs/environment.json
bin/mncs-test-execution-requests tests/fixtures/execution-requests/grants.json .mncs/requests.json
"$MNCS" run-app native-applications/test-repository-execution-integration.json --grant-structured test_artifact --step-budget 128000000
"$MNCS" run-app native-applications/test-execution-requests-integration.json --grant-structured test_artifact --step-budget 128000000
"$MNCS" run-app native-applications/test-evidence-codec-integration.json --grant-structured test_artifact --step-budget 128000000
```

## Plan selection

These Gen 10 commands bind validated plans to compiler inventory positions.
Use the original inventory order in the request. The response contains
zero-based indices into that inventory.

```bash
bin/mncs-test-plan-selection tests/fixtures/plan-selection/mixed.json .mncs/selected.json
bin/mncs-test-verify-inventory tests/fixtures/plan-selection/verify.json .mncs/verified.json
"$MNCS" run-app native-applications/test-plan-selection-integration.json --grant-structured test_artifact --step-budget 128000000
```

For obligation plans, `summary_only` requests sorted evidence lists before
discovery. During execution, repository order governs the obligation list
and compiler order governs the tests. Current obligations reuse evidence.
External executors contribute to the summary only. Reject a result with
any missing test identities. The original `mncs-test-selection` interface
remains available for preclassified 16-row requests.

For verification plans, require an empty `error` before consuming indices.
Stale counts, duplicate inventory entries, missing identities and empty
selections fail closed. Both commands accept up to 4,096 inventory entries
of up to 1,024 UTF-8 bytes each. Obligation requests support 1,024 rows and
1,024 test references per row. The compiler's document and step limits
also apply.

Use the grant selector with a reviewed manifest and validated plan.
Each binding pairs a test position with an assignment in that manifest.
For repository-canonical execution only pending native executors with
matching grants can authorize an assignment. Grant order, capabilities,
locators and byte payloads must match exactly. With `complete` enabled,
the inventory must include every manifest selector. Check `error` before
applying bindings.

```bash
bin/mncs-test-grant-selection tests/fixtures/grant-selection/canonical.json .mncs/grants.json
"$MNCS" run-app native-applications/test-grant-selection-integration.json --grant-structured test_artifact --step-budget 128000000
```

## Family checks

Run the native readers directly with `MNCS` pointing to the release compiler.

```sh
bin/mncs-test-family-request tests/fixtures/family-input/ordinary.json .mncs/binding.json
bin/mncs-test-family-manifest tests/fixtures/family-input/repository.json .mncs/check.json
```

The request reader accepts the original `mncs.family-check-request/1`
document. It validates three nonempty strings and four lowercase SHA-256
identifiers and writes the seven consumed fields as `mncs.test.family-binding/1`.
The structured reader decodes escapes and uses the last value of a repeated
key. It ignores extension metadata. Each consumed string must fit 4,096
UTF-8 bytes. Invalid requests fail before publication.

The manifest reader takes a `mncs.test.family-manifest-input/1` object
containing `repository_id`, `check_identity`, `contract_identity`, and the
original manifest text in `document`. It forms up to 64 UTF-8 chunks of
1,024 bytes and applies the existing family manifest parser. Only use a
`mncs.test.family-check-manifest/2` response when `supported` is true.
The runner stops before dispatch when the native reader declines a check.
There is no secondary selector or definition digest implementation in Python.
A manifest path can use 4,096 decoded UTF-8 bytes. Each selected check can
have up to 16 fields, including metadata. Nested metadata participates in
the digest. Executable fields and unknown selector fields are rejected.

The native integration verifies canonical output bytes, sorted identity
sets through 256 entries, selector rejection and preserved output after
invalid requests. The missing-file case deliberately names an absent path.

```sh
"$MNCS" run-app native-applications/test-family-input-integration.json \
  --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

## CheckResult inputs

Use Language 6f95f97 or newer. The document reader accepts retained JSON
text in `mncs.test.check-documents/1`. Its result includes the projection,
selection spans and comparison metadata. The object reader accepts a
TestResult under `result` in `mncs.test.check-input/1`. It produces the
same typed policy projection when retained bytes are unavailable or the
cursor cannot handle the source document.

```sh
bin/mncs-test-check-documents tests/fixtures/check-documents/disagreeing-verdict.json .mncs/check-metadata.json
bin/mncs-test-check-input tests/fixtures/check-documents/object-mixed-rows.json .mncs/check-projection.json
"$MNCS" run-app native-applications/test-check-documents-integration.json \
  --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

The integration runs 44 cases. It compares serialized results and public
artifacts against hashes captured from the previous verified interfaces.
Invalid requests must preserve the previous successful output. The packed
entry remains available for existing callers.

## Inventory search

With Language 95465e1 or newer, run the selector directly from this checkout.

```bash
bin/mncs-test-inventory-search tests/fixtures/structured/search-substring.json .mncs/hits.json
bin/mncs-test-inventory-selection tests/fixtures/inventory/exact.json .mncs/selected.json
```

The `mncs.test.inventory-search/1` input contains two arrays of records
with a `text` field. In substring mode, rows are inventory search texts and
choices are filters. An empty filter list selects every row. In exact mode,
rows are requested identities and choices are candidate identities. The last
matching candidate wins. Each output decision corresponds to one input row.
Read the zero-based candidate index only for a successful exact lookup.

Start with `base` zero and an empty `previous` array. To continue the same
rows with more choices, advance the base by the number of choices already
processed and pass the previous decisions in row order. Each array admits
4096 records subject to the structured document limits of 4 MiB, 32768
values and 1 MiB per string. The compiler projects strings to UTF-8 pages.
The MNCS kernel compares their live bytes without normalization.

The selection command accepts the same input and publishes
`mncs.test.inventory-selection/1`. It keeps the decisions in input order
for continuation. For substring searches, `selected_indices` lists matching
rows in inventory order. For exact searches, it lists candidate indices in
UTF-8 identity order. The `missing` array gives the original request indices
of absent identities in that same order. Reject an exact request if
`unique` is false (empty or repeated identities) or `missing` is nonempty.

Run the 36 native checks from the repository root with the compiler path
set in `MNCS`.

```bash
"$MNCS" run-app native-applications/test-inventory-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

The fixture index records the expected indices and counts independently
of the selector. Each continuation fixture must match the preceding
application's decisions and offset. The compatibility adapter still groups
large requests and merges results when request rows span multiple groups.

## Public JSON

Gen 10 can render these public documents directly. Set `MNCS` to the
compiler executable and run from the repository root.

```bash
bin/mncs-test-family-response tests/fixtures/public-envelope/unicode.json .mncs/family.json
bin/mncs-test-check-selection tests/fixtures/public-envelope/future.json .mncs/selected.json
bin/mncs-test-replay-json tests/fixtures/public-envelope/replay.json .mncs/replayed.json
```

The requests use `mncs.test.family-response/1`, `mncs.test.check-selection/1`
and `mncs.test.replay-json/1` respectively. Supply the rendered TestResult
and CheckResult separately for a successful family response. For selection,
supply a CheckResult without a selection field and a JSON object or null
encoded as text. Replay takes a canonical stored TestResult and produces a
display envelope with `execute` set to false. It cannot start a process.

Each command returns `mncs.test.public-json-output/1`. Check `supported`
before joining the UTF-8 pages in order and checking the byte length and
SHA-256. The native integration suite checks the complete output against
the fixture index, including invalid requests that must return no pages.

The lower-level formatter and digest commands also accept structured inputs.

```bash
bin/mncs-test-public-document INPUT.json RESULT.json
bin/mncs-test-public-document-digest DIGEST-INPUT.json DIGEST.json
```

The formatter takes a `mncs.test.public-json-token-start/3` request with
`output_window_bytes` set to 4096. Supply a compact JSON document in the
desired key order, its byte length and its lowercase `input_sha256`.
The document holds up to 64 chunks with `bytes` and `length` fields, each
at most 1024 bytes. The `mncs.test.public-document/1` result includes the
SHA-256 of the formatted bytes. Concatenate only the live bytes of each
output chunk. A UTF-8 character can span chunks. Rejected documents emit
no prefix. The maximum output including the final newline is 65536 bytes.

The digest command takes `mncs.test.public-json-source-digest-request/3`
with the same document. Set `verify_input_sha256` to true to check
`input_sha256`, or false with an empty digest to calculate it. Check
`supported` before using either result.

The native order tests regenerate 24 input documents from the counts and
permutations in `tests/fixtures/public-order/`. The fixtures pin SHA-256
digests of the input, sorted compact form and two-space indented output.
Mode 0 uses increasing indices, mode 1 decreasing indices and mode 2
multiplies each index by 73 modulo the member count.

The MNCS declaration filter and case builder accept up to 1024 declarations
and 1024 callable bindings per structured input. Identity fields are bounded
to 1024 UTF-8 bytes. The VM independently verifies the selected callable
reference. The suite request builder preserves returned JSON fragments and
uses the previous summary for each subsequent batch of up to 16 values.

## Native verification

With `MNCS` set to the release Language binary at adf8b81 or later,
`bin/mncs-test-run-identity INPUT.json IDENTITY.json` and
`bin/mncs-test-lineage-identity INPUT.json IDENTITY.json` accept the
run and lineage inputs in `tests/fixtures/identity/`. The integration
test checks four run digests and 21 execution and observation pairs.

Language 3e9777a or newer supplies digest grants. From the Test root,
run the artifact identity application with one grant per input. The
result contains one lowercase SHA-256 digest per input in the same order.

```sh
"$MNCS" run-app native-applications/test-artifact-identity.json \
  --grant-structured output --grant-sha256 inputs=README.md \
  --grant-sha256 inputs=tests/self_suite.mncs --step-budget 1000000
```

For an ordered list of up to 512 files use the native batch application.
The request has schema `mncs.test.artifact-files/1` and a `paths` array.
Each path can contain up to 1,017 UTF-8 bytes, leaving seven bytes for
the grant prefix. Use trusted file lists with the compiler process grant.
The collector sends at most 125 files per child, preserves duplicates,
and emits no digest list if any child fails. Use the direct command for
stdin or longer platform paths.

```sh
"$MNCS" run-app native-applications/test-artifact-batch.json \
  --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 \
  -- "$MNCS" native-applications/test-artifact-identity.json tests/fixtures/result-identity/boundary.json
```

For library provenance, the wide tree application sorts up to 2,048
paths of at most 1,024 UTF-8 bytes each. It packs two consecutive records
per SHA-256 page. Odd counts leave the last record on its own, preserving
the digest stream used by the 512-entry application.

The native result identity integration checks binary files against fixed
answers and matches seven of them to independently generated stdin streams.
It creates 257 small samples in the dedicated `tests/fixtures/digest-work`
directory, checks ordering through the 512-file limit and a missing file
in the second group, then removes its samples. Run one copy per checkout.
The test refuses to start with unexpected files in that directory.

```sh
"$MNCS" run-app native-applications/test-result-identity-integration.json \
  --grant-process compiler="$MNCS" --grant-structured results \
  --grant-fs samples=tests/fixtures/digest-work --step-budget 8000000 -- "$MNCS"
```

The structured command tests send empty, single-case and full 256-case
adjudication requests. They check that an inconsistent count fails and that
a 257-case request leaves the last valid output intact.

The summary entry reads up to 256 public rows from a `mncs.test.summary-rows/1`
document. It projects tagged scalar fields in MNCS, validates verdicts and
counts, and publishes `mncs.test-result-summary/1`. It requires Language
623682f or later. The structured command tests cover fractional counts,
overflow, missing fields, a 256-row batch larger than 64 KiB and rejection
without changing the last successful summary.

The [family selector generator](docs/FAMILY_VERIFICATION_CHECKS.md) validates
the checked-in inventory binding and exercises a separate fixture.

## Running the suite batch

The batch fixture in `tests/suites.json` is a subset. The project manifest lists the full CI suite.
The integration applications run separately with their own grants.

```bash
mncs=$(realpath "$(command -v mncs-gen10)")
"$mncs" run-app native-applications/test-batch.json \
  --grant-process compiler="$mncs" --grant-structured artifacts \
  --step-budget 8000000 -- "$mncs" tests/suites.json
```

Each suite writes its own capture under `.mncs/` and replaces its previous
capture. The runner validates all output names before launching a child.
Read the current invocation's exit code before using captures. A provider
failure may interrupt the batch and leave older reports in place. The
runner returns the highest observed code across completed captures.
Zero means success, 1 means a test failed, 2 indicates an invalid request
and 3 indicates an incomplete or unsupported result.

## Capturing a native test run

The capture application runs a single suite with the explicitly granted
compiler. Supply a fresh relative path for the result. This route requires
the paged process ABI in Language and Stdlib and a working process provider.

```bash
mncs=$(realpath "$(command -v mncs-gen10)")
"$mncs" run-app native-applications/test-capture.json \
  --grant-process test_process="$mncs" --grant-structured test_artifact \
  -- "$mncs" tests/self_suite.mncs native ../mncs-stdlib/library self-report.json
```

The report preserves the child exit status, both streams in 4096-byte
pages, byte counts, timeout and truncation. The child has a 60-second
deadline and a 4 MiB budget per stream. The application returns 3 for
missing status, timeout, truncation, failed publication, or an unconfirmed
or empty success. A complete capture may contain a failing result.
Read the child report for the verdict.

<!-- MNCS:generated:begin -->
## Project entry

Native testing, verification, and conformance framework for MNCS and the broader project family: language-owned test declarations executed through the compiler-owned mncs test entrypoint, with native mncs.test.* modules owning assertion, suite, runner-policy, property, and snapshot semantics.

```bash
bin/mncs-test tests/batch_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/capture_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/closure_suite.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/coherence_contracts.mncs --format json --step-budget 20000000 --library native --library ../mncs-stdlib/library --library ../MNCS-Commons/src/mncs_commons/mesh/mncs
```

```bash
bin/mncs-test tests/compile_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/digest_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/ecosystem_orchestrator_tests.mncs --format json --step-budget 20000000 --library ../mncs-vm/src --library ../mncs-platform/src --library ../mncs-fabric/src --library ../mncs-doctor/src --library ../mncs-debug/src --library ../mncs-environment/src --library native --library ../mncs-stdlib/library --library ../MNCS-Commons/src/mncs_commons/mesh/mncs
```

```bash
bin/mncs-test tests/execution_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/gen9_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/generation_options.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/identity_windows.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/inventory_filter.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/inventory_search.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/launcher_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/manifest_paths.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/process_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/provider_cross_module.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/provider_receipts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/recall_contracts.mncs --format json --step-budget 20000000 --library native --library ../mncs-stdlib/library --library ../MNCS-Commons/src/mncs_commons/mesh/mncs
```

```bash
bin/mncs-test tests/runner_policy.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/selection_admission.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/selection_contracts.mncs --format json --step-budget 20000000 --library native --library ../mncs-stdlib/library --library ../MNCS-Commons/src/mncs_commons/mesh/mncs
```

```bash
bin/mncs-test tests/selection_pages.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/selection_work.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/self_suite.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test tests/summary_contracts.mncs --format json --step-budget 20000000
```

```bash
bin/mncs-test-integration entrypoint-status
```

```bash
bin/mncs-test-integration entrypoint-launcher
```

```bash
bin/mncs-test-integration entrypoint-compat
```

```bash
bin/mncs-test-integration structured-entries
```

```bash
bin/mncs-test gen9 tests/generation_options.mncs --format json
```

```bash
bin/mncs-test gen9 tests/batch_contracts.mncs --format json
```

```bash
bin/mncs-test-integration family-generation
```

```bash
bin/mncs-test-integration family-generation-check
```

```bash
bin/mncs-test-integration digest-integration
```

```bash
"$MNCS" run-app native-applications/test-projection-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-inventory-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-family-input-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-public-windows-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-public-envelope-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-manifest-review-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-plan-selection-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-cargo-targets-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-repository-execution-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-verification-report-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-measured-coherence-integration.json --grant-structured test_artifact --step-budget 8000000
```

```bash
"$MNCS" run-app native-applications/test-history-selection-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-inventory-cases-integration.json --grant-structured test_artifact --step-budget 8000000
```

```bash
"$MNCS" run-app native-applications/test-suite-requests-integration.json --grant-structured test_artifact --step-budget 8000000
```

```bash
"$MNCS" run-app native-applications/test-verification-plan-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-obligation-plan-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-execution-requests-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-grant-selection-integration.json --grant-structured test_artifact --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-manifest-toml-integration.json --grant-structured test_artifact --grant-process compiler="$MNCS" --step-budget 128000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-manifest-command.json --grant-process runner=bin/mncs-test-compat --grant-structured results --step-budget 8000000 -- bin/mncs-test-compat "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-plan-command.json --grant-process runner=bin/mncs-test-compat --grant-structured results --step-budget 8000000 -- bin/mncs-test-compat "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-compile-command.json --grant-process runner=bin/mncs-test-compat --grant-structured results --step-budget 8000000 -- bin/mncs-test-compat "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-outcome-command.json --grant-process runner=bin/mncs-test-compat --grant-structured results --step-budget 8000000 -- bin/mncs-test-compat "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-manifest-input-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-receipt-selection-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-check-documents-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-result-text-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
MNCS_LIBRARY_PATH="$PWD/native:$PWD:$PWD/../mncs-stdlib/library:$PWD/../MNCS-Commons/src/mncs_commons/mesh" "$MNCS" run-app native-applications/test-native-modules.json --grant-fs sources=native/mncs/test --grant-process compiler="$MNCS" --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-compile-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-00.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-01.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-02.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-03.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-04.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-05.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-06.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-07.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-08.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-09.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-10.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-11.json
```

```bash
"$MNCS" run-app native-applications/test-public-json-integration.json --grant-structured test_artifact --step-budget 128000000 -- tests/fixtures/public-json/group-12.json
```

```bash
"$MNCS" run-app native-applications/test-public-order.json --grant-structured results --step-budget 128000000 -- tests/fixtures/public-order/arrays.json
```

```bash
"$MNCS" run-app native-applications/test-public-order.json --grant-structured results --step-budget 128000000 -- tests/fixtures/public-order/ascending.json
```

```bash
"$MNCS" run-app native-applications/test-public-order.json --grant-structured results --step-budget 128000000 -- tests/fixtures/public-order/descending.json
```

```bash
"$MNCS" run-app native-applications/test-public-order.json --grant-structured results --step-budget 128000000 -- tests/fixtures/public-order/merge.json
```

```bash
"$MNCS" run-app native-applications/test-public-order.json --grant-structured results --step-budget 128000000 -- tests/fixtures/public-order/indexed.json
```

```bash
"$MNCS" run-app native-applications/test-public-document-integration.json --grant-structured results --step-budget 128000000
```

```bash
"$MNCS" run-app native-applications/test-public-document-integration.json --grant-structured results --step-budget 128000000 -- overflow
```

```bash
"$MNCS" run-app native-applications/test-identity-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-artifact-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-result-identity-integration.json --grant-process compiler="$MNCS" --grant-structured results --grant-fs samples=tests/fixtures/digest-work --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-provider-projection.json --grant-process compiler="$MNCS" --grant-structured results --grant-fs samples=tests/fixtures/provider-work --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-bootstrap-policy.json --grant-process compat=bin/mncs-test-compat --grant-structured receipts --step-budget 8000000 -- "$MNCS"
```

```bash
"$MNCS" run-app native-applications/test-vm-session.json --grant-process compiler=../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe --grant-process vm=../mncs-vm/target/release/mncs-vm --grant-structured artifacts --step-budget 8000000 -- ../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe ../mncs-vm/target/release/mncs-vm
```

```bash
"$MNCS" run-app native-applications/test-application-build-vm.json --grant-process compiler=../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe --grant-process vm=../mncs-vm/target/release/mncs-vm --grant-fs libraries=native/mncs/test --grant-read-page application=tests/native_application_build_readiness.mncs --grant-structured artifacts --step-budget 8000000 -- ../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe ../mncs-vm/target/release/mncs-vm
```

```bash
"$MNCS" run-app native-applications/test-manifest-integration.json --grant-process compiler="$MNCS" --grant-structured results --step-budget 8000000 -- "$MNCS"
```

Declared capabilities (declarations do not establish execution health):

- `canonical-vm-tests/1` — selected-compiler-runtime-consumer (experimental)
- `test-provider/1` — native-test-provider (experimental)

Semantic sources and ownership: `.mncs/projections.json`.
<!-- MNCS:generated:end -->

## Native test surface

Runtime tests use the first-class declaration directly:

```mncs
mncs 0.18;
module examples.addition_tests;

use mncs.test.assertions;
use mncs.test.suite;

test addition_is_stable() -> (result: TestResult) {
    return from_assertion(equals_i64(42, 19 +% 23, 1001));
}
```

No `[[tests]]` entry or handwritten suite is needed for ordinary runtime
tests. `mncs test` consumes the compiler-owned declaration inventory directly,
then selects and executes those declarations through one retained native
session. The native command intentionally accepts a source and typed selection
options. The compatibility adapter uses the native TOML reader for legacy
manifests.

The native modules are:

- `mncs.test.assertions`: typed assertions, verdicts, failure kinds, and
  structured expected/actual values;
- `mncs.test.suite`: deterministic bounded aggregation with category
  counters;
- `mncs.test.generative`: pure deterministic bounded generation, replay,
  and a shrink direction;
- `mncs.test.snapshot`: native bounded witness/checksum comparison.

## Commands

```text
mncs test SOURCE [--library ROOT ...] [--filter SELECTOR ...]
          [--test-identity ID ...] [--step-budget N]
          [--result FILE] [--check-result FILE] [--artifacts DIR]
          [--format json|text]
```

## Result semantics

The semantic protocol is `mncs.test-result/1`; the action-facing adapter is a
versioned `mncs.check-result/1` wrapper. The top-level verdicts are:

| Verdict | Meaning | Default exit |
| --- | --- | ---: |
| `PASS` | all declared native/compile expectations passed | `0` |
| `FAIL` | a native assertion or expected behavior failed | `1` |
| `UNKNOWN` | a declared capability is unsupported | `6` |

The result also carries a `classification` (`test_failure`,
`infrastructure_failure`, `compile_failure`, `runtime_failure`, `timeout`,
`unsupported`, or `invalid_invocation`) and a nested `failure_class` where
needed. A runtime trap expected by a `runtime-failure` entry is a passing
expected-failure test; an unexpected trap is a runtime failure. A compile-fail
entry passes only when the compiler rejects the source and its structured
diagnostic codes match the manifest.

The result's `selection` object is the compact reasoning interface. It records
the selected level, exact selected/available counts, affected-surface count,
structural risks, escalation reasons, plan identity, and graph identity. The
action-facing check preserves a digest-bound result reference and this summary;
detailed per-test output remains in the retained result artifact instead of
being nested into every check or receipt.

For the first-class path, each returned `TestResult` is the native oracle
evaluation for one compiler-inventoried test. The adapter carries those typed
values through `mncs.test.suite::empty` and `observe` in the same retained
session; it does not fold assertions or recompute a native verdict. The
result's `summary.authority` is `native_suite` for this path. Legacy adapter
projections remain only for compatibility manifests and external failures.

Every first-class test preserves declaration, test-case, function, subject,
execution, observation, and oracle-evaluation identities, plus the compiler
source span, raw request, compiler execution status, and artifact digests. The
run records source, manifest, compiler, library-root, host, and runner
provenance. `run_id` is content-derived from the inputs and test selection; it
is not a wall-clock identifier.

## RFC 0034 mapping

The result's `experiment` projection keeps the RFC 0034 distinctions visible:

```text
compiler `test` declaration → TestCase definition
                         → retained-session TestExecution
                         → Observation
                         → native OracleEvaluation
                         → bounded EmpiricalClaim/result projection
```

The production subject identity is separate from the test declaration and
body-sensitive test-case identity. Editing a test creates a new case and run
identity while the verification-only production subject fingerprint stays
stable. A finite PASS is bounded evidence, never a universal proof.

## Actions and Forge boundary

`mncs-actions` provides a composite `actions/mncs-test` action. It invokes this
CLI, packages the `mncs.check-result/1`, execution receipt, evidence manifest,
and raw artifacts, and exposes the verdict, failure class, result path, and
manifest digest. For selected cross-repository proof, Actions invokes
`run-check`; that command resolves a repository-owned `mncs-test` check to its
bounded compiler inventory identities and returns the exact TestResult,
CheckResult, execution identity, inventory identity, and family bindings.
Forge orchestrates this provider boundary without learning test semantics.

The intended future shape is conceptually:

```text
Forge plan → Actions selected proof → mncs-test run-check
      → exact TestResult/CheckResult → reusable receipt → Forge
```

## Limitations and pressures

Current limitations are recorded in [`pressures/`](pressures/README.md) and
linked to existing Commons records. The important remaining boundaries are
compatibility CLI and file transport, platform process supervision for
tests that themselves need child processes, and compiler-owned typed inventory
consumption by future MNCS modules. Compiler-owned inventory removes source
regex discovery, and retained embed sessions remove subprocess-per-test from
the native path. Each compatibility workaround is explicit, narrow, named,
and reproducible.
The survey and disposition of pre-existing host-language tests is in
[`docs/external-tests.md`](docs/external-tests.md).

Keep native semantics in MNCS and update the local/Commons pressure record
when a missing capability is encountered. Generated result and artifact
directories under `.mncs/` are run products and should not be committed.
