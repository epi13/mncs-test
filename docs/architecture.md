# mncs-test architecture

## Layering

```text
MNCS `test` declaration (current Profile 0.18; introduced in 0.17)
        ↓ AST/model identity + compiler test inventory
Rust toolchain selects compiler-inventoried TestCase identities
        ↓ one compiled artifact + retained Session batch
TestExecution → Observation → native OracleEvaluation
        ↓ mncs.test-result/1 + RFC 0034 projection
mncs-actions transports mncs.check-result/1
```

The native layer owns assertion meaning, failure categories, deterministic
aggregation, bounded generation, replay inputs, snapshot witnesses, and the
family-facing CheckResult policy projection. It is deliberately made from
ordinary MNCS enums, records, functions, sequences, bounded iteration, and
arithmetic. There is no hidden registration table in Python and no host-side
assertion callback.

The host command owns compiler/toolchain transport and the platform
responsibilities that remain outside test semantics:

1. source loading and explicit library resolution;
2. compiler admission, backend artifact verification, and the retained
   `mncs-embed` session;
3. projection of runtime values into bounded application records plus artifact
   paths; and
4. bounded artifact publication.

The adapter receives a native result, validates its shape, and carries it
forward. A first-class test's returned verdict is the native oracle evaluation;
the adapter carries those values through `mncs.test.suite::empty` and
`observe` in the retained session, so the native `SuiteSummary` remains the
summary authority. Legacy adapter projections remain only for compatibility
manifests and external failures.

## Generation runner

The selected compiler builds `mncs.test.generation_options` independently
of the test source closure. The VM receives the argument lengths and
bounded prefixes. MNCS returns ordered source and dependency positions,
byte offsets for inline paths, the admitted budget and diagnostics.
The transport resolves positions against the original operating-system
arguments. The invocation receipt and declaration plans remain separate.

Each compiler artifact runs through the VM session protocol. Test cases
supply all four callable binding identities and the artifact identity.
Every successful response includes the VM's typed return values. A fold
receives those values unchanged, including the previous summary when a
second fold is needed. This avoids reconstructing records and variants
from the diagnostic representation. Each artifact still opens a separate
VM process.

The bootstrap integration application checks the compatibility command
with a missing manifest and a missing compiler checkout. It verifies both
the process exit and the UNKNOWN result document. The structured policy
entry separately checks the assertion classification and exit code.

## Manifest and discovery

The native discovery application uses the Profile 0.19 `fs_list_files`
operation under an explicit root grant. It filters regular files by the
`.toml` suffix and selects `mncs-test.toml` plus immediate `tests/*.toml`
files. Recursive mode also selects nested `mncs-test.toml` files. A file
matching both rules appears once. The compatibility command transports
these names into its manifest reader. The `run` command still takes an
explicit manifest.

Names are relative, byte-sorted and limited to 4096 bytes each. Symlinks
are skipped. A listing admits at most 4096 TOML files, 1 MiB of matching
paths and 1,048,576 visited entries. A failed listing is an error. No
partial manifest set or Python traversal fallback is used.

Each normal runtime manifest names one MNCS source/module and policy. It does
not register individual first-class tests. The compiler's inventory is
authoritative for names, ordering, source spans, signatures, effects,
capabilities, and identities. A manifest may still name a suite or explicit
entries during the compatibility window, and external compile-pass,
compile-fail, diagnostic, profile-refusal, and malformed-source experiments
remain explicit because their input is not an executable first-class test.

The compiler inventory is module-scoped by policy: imported-module tests are
not silently included in the root module's inventory. A package tool can
enumerate its explicit module targets without asking Python to recursively
scan source text.

The adapter passes the manifest bytes to `mncs.test.manifest_toml`.
The Gen 10 `mncs.structured-toml/1` projection derives a typed view and
compact JSON pages from one read. Only a successful review releases the
pages for argument and extension transport. Both JSON and TOML use the
same field policy and `mncs.test.manifest_review` checks. MNCS checks the header, grant sets and test
declarations in that order. It checks each row against the preceding
identities, including identities before the old 16-row boundary. The first
error returns a diagnostic with the original indices and no partial results.
The adapter resolves filesystem paths and combines the normalized fields
with the original opaque arguments and extension fields.

Gen 10 structured inspection preserves the distinction between missing,
null, Boolean, integer and floating-point fields. It retains the original
keys of each grant and the position of malformed rows. MNCS validates
the numeric range of each byte. Arrays exceeding 4,096 values report
their original count and no partial byte sequence.

Review accepts up to 1,024 tests, 32 tags per test, 1,024 diagnostic
prefixes per test, 16 libraries, 1,024 grant sets, 32 grants per set and
16 keys per grant or set. The compiler's structured artifact limits apply
to the complete input and output. Projected text fields are bounded to
512 UTF-8 bytes. Requests beyond the typed bounds and TOML values without
a JSON representation fail explicitly. Manifest validation requires a
Gen 10 compiler. The separate header and declaration commands keep their
original schemas and 16-row limits.

The native review suite checks exact diagnostic text and a canonical digest
of each successful projection. A separate MNCS command test invokes the
compatibility runner with an invalid declaration and checks its exit status,
classification, diagnostic and zero executed tests.

## Execution sequence

For a first-class source, `mncs test` obtains the generic
`mncs.declaration-inventory/1` from the compiler front end and projects its
test callables into the retained `mncs.test-inventory/1` runner envelope. It
then compiles once with tests included, opens one verified
`mncs-embed` Session, resolves each selected compiler TestCase identity against
that artifact, and batches the resulting artifact-bound callable references
through the same retained session. Typed values, generic arguments, effects,
and capabilities use the canonical runtime checks; each result carries the
invoked callable, signature, and artifact receipt. The native provider checks
those receipts against compiler-owned inventory data, with no generated
per-test executable dispatch. The toolchain then calls native
`mncs.test.suite::empty`/`observe` through the same session to obtain the semantic
summary. If the native toolchain is not available, the command fails closed.
A legacy manifest retains its behavior only through `mncs-test-compat`.

Compile-only entries invoke `mncs validate`. The MNCS application
`mncs.test.compile_verdict_v1` owns the pass, expected-failure,
expectation-mismatch, diagnostic-mismatch, and compiler-failure decisions for
compile-pass, compile-fail, and diagnostic entries. Both readers use
`mncs.test.compile_outcome` for the public status, verdict, failure message
and evidence selection. The adapter attaches the selected raw evidence.

For results beyond the streaming reader’s limits, `mncs.test.compile_codes`
receives up to 1,024 expected prefixes and 2,048 actual codes in one request.
It enforces the prior work limit of 64 pairs of 16-by-32 windows and searches
the full collection directly. The Gen 10 text prefix projection preserves
complete characters within the first 512 bytes of actual codes. Expected
prefixes must fit exactly. The structured document limits apply before
projection, including the 1 MiB string limit and 4 MiB request limit.

P-062 moved the compile-verdict diagnostic-code projection into the native
`mncs.test.compile_diagnostic_verdict_v1` application. P-063 replaces its Test
JSON value-tree projection with a bounded stream over Stdlib
`json_cursor.v1` events, validated in parallel by `json.v1`. MNCS selects
root-array, `errors`, or `diagnostics` entries and retains up to 32 object
`code` strings before applying the shared compile-verdict policy. This verdict
scan does not construct a `JsonValueV1` tree. Gen 10 projects each input
string into measured chunks at UTF-8 boundaries. Documents are capped at
18,000 bytes with up to 16 expected prefixes of 512 UTF-8 bytes each.
Incomplete scans,
unsupported code shapes, and over-bound inputs return to the established
compatibility adapter. Python still decodes detailed diagnostics for the
public TestResult contract, while it no longer builds a second host list of
diagnostic codes for ordinary bounded verdicts.

P-064 adds a bounded typed projection for the standard compiler diagnostic
shape. P-065 extends it to preserve up to eight expected token-kind strings
(128 UTF-8 bytes each) and up to four related diagnostics per record. Related
children retain their standard fields and may preserve an explicitly empty
`related` array; deeper related trees and over-bound data decline to the
compatibility path. The native application projects up to 32 records with the
public diagnostic fields, a four-field span, and `found` as null, text,
boolean, or signed integer. `compile_entry` reconstructs the public diagnostic
dictionaries from those typed records, so supported compiler documents do not
pass through Python's JSON tree parser. The projection uses Test's bounded
`json_cursor.v1` events directly in a second bounded pass and decodes only
selected string spans from the original chunks; it no longer builds an
intermediate `JsonValueV1` tree. It validates the existing bounds and exact
diagnostic shape before publishing records. Unsupported shapes decline
atomically to the Python compatibility parser, and the public result contract
and diagnostic ordering stay unchanged.

P-067 removes the fixed 32-record value tree from the native result and the
matching Python reconstruction code. MNCS validates the standard diagnostic
shape and returns the byte span of the selected `errors`, `diagnostics`, or
root array in the original compiler document. Python decodes only that bounded
validated span for the existing public dictionary contract; it no longer
parses the complete compiler document on supported inputs or copies every field
through a second fixed record representation. Unsupported shapes and native
budget declines still use the compatibility parser. Differential checks cover
Unicode, related diagnostics, empty arrays, no-array objects, and preservation
of unsupported values through fallback.

P-068 removes the now-redundant per-field typed pass from the span projector.
The native scanner validates JSON syntax and root selection metadata, counts
at most 32 direct object entries across at most 32 selected-array items, and
returns the same bounded source span. Arbitrary valid JSON values inside a
diagnostic object now stay intact for the one public-value decode; mixed arrays
retain the previous behavior of returning object entries only. The native
scanner no longer stores decoded diagnostic strings, span fields, expected
tokens, or related-record arrays. Invalid documents, excessive nesting, and
over-bound arrays still decline atomically to the compatibility parser.

P-069 tokenizes the selected diagnostic span through the existing Test-owned
MNCS JSON token tape. The native scanner validates the document and emits
bounded source spans for structural and scalar tokens; Python checks token
coordinates and delimiters against the selected bytes, then builds the public
list and dictionaries from those events. Only individual scalar spans reach
Python's JSON scalar decoder, so supported arrays and objects are no longer
parsed into a host JSON tree. The path is capped at 512 tokens and the existing
65,536-byte input bound. Token-bound declines fall back atomically to the
compatibility parser, preserving arbitrary public diagnostic values. The
Stdlib cursor remains unchanged because this slice has one Test consumer and
uses Test's existing token ABI.

P-070 removes that diagnostic-token materialization step from `compile_entry`.
The native diagnostic verdict application now returns its bounded diagnostic
code values alongside the selected diagnostic-array source span. The Test
adapter decodes only those typed code bytes for compile policy and keeps the
selected array as an opaque raw JSON fragment in the result envelope. The
existing native public-result key-order and window formatter canonicalize and
serialize the composed document, preserving sorted keys, UTF-8 text, and the
established output digest without constructing a Python diagnostic list or
dictionary. If native span selection declines, the whole document still uses
the compatibility parser atomically. The `native_compile_diagnostic_records`
helper remains as a Python API-boundary materializer for callers that
explicitly request records; the ordinary compile consumer no longer calls it.
The Test JSON cursor remains shared by public-result formatting and related
consumers, so this migration did not add a Stdlib parser or remove that cursor.

P-071 removes the remaining diagnostic-code list projection from the normal
compile-result path. The native verdict application applies compile policy to
its decoded code values, then emits the observed string array as canonical JSON
in at most sixteen 1,024-byte chunks. Python validates the chunk bounds and
joins their bytes; on a diagnostic mismatch it carries that fragment opaquely
into `observed_codes`. It no longer decodes native code records into a Python
string list. Tests compare the fragment with independent JSON expectations,
including escaped values and a fragment that crosses a chunk boundary. The
explicit `native_compile_diagnostic_records` API remains the API-boundary path
for callers that request diagnostic dictionaries; unsupported compiler
documents still use the bounded compatibility parser atomically. No Stdlib
change was needed: this slice has one Test consumer, and the existing Stdlib
cursor does not own Test's public-result JSON fragment contract.

P-072 folds diagnostic-array span selection into that same native cursor scan.
The verdict path now validates the compiler document, selects the public
diagnostic fragment, and gathers policy codes in one pass; the standalone
second-pass projection module is retired. Before the change, a valid 16,384-byte
document exhausted the existing 8,000,000-step cap while the second cursor pass
ran. The same maximum-sized document now returns the expected verdict and exact
diagnostic span within that unchanged cap, verified against the independent
expected bytes. Inputs outside the existing structural bounds still use the
atomic compatibility path.

P-073 raises the native compiler-diagnostic input ceiling to 18,000 bytes while
keeping the `run-app` limit at 8,000,000 steps. An 18,000-byte document completes
with its native verdict and exact span. A 18,432-byte document, which fills the
next complete 1 KiB chunk, and 32,768-byte and 65,536-byte probes exhaust the
existing execution cap. The adapter therefore admits only the verified 18,000
byte bound and retains the compatibility parser for larger documents; the CLI
budget was not raised to conceal the measured cost.

P-074 adds `mncs.std.json_cursor.StrictCursor` and uses it in the Test
compile-diagnostic scanner. The shared cursor still validates string escapes,
surrogate pairs, control bytes, and UTF-8; the generic JSON grammar state now
sees only each string's opening and closing quote instead of rescanning its
contents. The strict-cursor corpus and Test diagnostic differentials pass. A
repeat of the former 18,432-byte boundary still exhausts the unchanged
8,000,000-step cap, so Test keeps the verified 18,000-byte admission bound and
the existing atomic compatibility path for larger documents.

The Gen 10 public JSON command takes a UTF-8 document, an operation and an
optional source SHA-256 in `mncs.test.public-json/1`. MNCS projects up to 64
1,024-byte pages, validates the source binding and returns live output pages,
byte length and SHA-256 in `mncs.test.public-json-output/1`. A 65th page
declines the request. The limit for either document is 65,536 bytes.

Use `canonical` for sorted, indented output, `order` for compact sorted JSON,
`format` to preserve existing key order, `stream` for tape serialization,
`ascii` for JSON string escaping and `digest` to hash the source without
returning pages. The formatter retains cursor and digest state across its
4,096-byte windows in one invocation. The Python adapter still handles
unsupported values, transport and compatibility fallback.

The public JSON integration groups check the live bytes and digests against
goldens from the previous differential suite. Window tests also bind the
complete continuation responses, including rejected changes to the input.

For CLI text, `mncs.test.result_text` reads the serialized report through
Gen 10 structured projection. MNCS produces the heading, case lines, failure
details, line endings and footer. It distinguishes a missing failure from
an empty object, and handles escaped or multibyte messages in decoded
UTF-8 pages. The normal path sends one report, with no parser state sent
back to the adapter. The prior versioned window applications remain
available for existing callers.

A request accepts up to 1 MiB of input text and 2,048 cases within the
structured artifact limits. When a report exceeds these limits, the
adapter transports display fields in batches of up to 512 cases, reducing
the size on a bound refusal. First and last flags keep the heading and
footer unique. A single display record must fit one request. Scalar fields
other than messages must fit 4,096 UTF-8 bytes.

`mncs.test.replay_view` checks the stored result schema and projects the
two recorded command strings in a single invocation. The application has
only structured I/O authority. Non-text commands and offline replay retain
the compatibility reader.

For decoded runtime outcomes, `mncs.test.execution_adjudication_v1` owns the
Test runner's execution-status, expected-failure, native-verdict, and suite
result policy. Retained-session batches are projected into bounded cases and
adjudicated in MNCS batches of at most 256. The subprocess fallback projects
bounded observations (start failure, timeout, structured-result presence,
exit status, and diagnostic presence) to
`mncs.test.process_transport_adjudication_v1`. That application classifies
the process outcome and, for structured results, delegates to
`execution_adjudication_v1` in the same native call. Each execution outcome
includes ordered diagnostic message parts and a list of public evidence keys.
The adapter joins those parts and supplies the selected values from the
original observation. Process creation, process-level errors and artifact
storage still use the host adapter.

The internal result projection and execution envelope applications accept
a UTF-8 string in each document field. Gen 10 structured projection splits
the string into measured chunks of at most 1,024 bytes. Native token readers
consume those chunks directly. A retained batch must fit 64 whole-character
chunks as well as the 65,536-byte limit.

If the native classifier itself cannot
launch after the host observed a process-start failure or timeout, the adapter
preserves that direct platform outcome so the unavailable classifier does not
erase the original failure. Native application calls, including the
obligation-selection
CLI, share `tools/mncs_test_native.py` for bounded request transport and
selected-workspace library resolution, so linked worktrees do not depend on
the original repository path depth.

`mncs.test.check_result_projection_v1` owns the family-facing CheckResult
policy: fallback claim/scope text, first failing identity selection, compact
summary text, unresolved evidence, and digest-bound references. The adapter forwards retained UTF-8 documents
or the TestResult object and preserves opaque selection data. The structured
reader splits long messages at complete UTF-8 scalars. The compatibility
adapter rejoins those chunks for public JSON. The
compact count text reuses `mncs.std.json_emit.v1::put_u64`.
`mncs.test.public_result_json_token_tape_v1` receives the compact JSON transport
chunks and token spans produced by its MNCS cursor application. The Python
boundary compact-encodes each supported value once into JSON transport bytes;
it no longer builds a Python preorder typed-value tape or transfers a native
token list back through Python. Built-in string-key objects first use
`mncs.test.public_result_json_key_order_v1` to validate and sort the compact
document in MNCS. When that bounded operation declines, the compatibility JSON
serializer produces the same sorted source bytes. Both routes feed the
document directly to `mncs.test.public_result_json_token_v1` and its window
continuation. Non-string keys, custom containers, and cycles retain Python's
established compatibility semantics.

The Test-owned `json_token_cursor_v1` combines the shared `json.v1` validator
with `json_cursor.v1` token spans and scalar spans. The first native request
carries only the bounded document and its digest; continuation windows carry
state returned by MNCS. Python does not initialize native parser state,
project token records, or estimate native value bounds. MNCS scans the bounded
source, carries cursor and JSON validation state between calls, validates
scalar spellings, and writes the public indented JSON with a trailing newline.
The formatter admits 1,024 values, depth 63, 65,536 source and output bytes,
and the runner's 8,000,000-step budget. Native output windows include the
SHA-256 continuation; the adapter validates continuation metadata and checks
the returned digest against the exact output bytes. Differential tests compare
bytes and SHA-256 with independent Python goldens, including numeric forms,
Unicode, escaping, nested containers, large arrays, and bounded object sorting.

Values outside native byte, depth, value, member, key, scalar, or step bounds
retain exact compatibility serialization. Native transport or runtime errors
remain errors rather than being hidden by compatibility output.

The shared `mncs.std.json.v1` scanner validates scalar JSON spellings. The
existing `mncs.std.json_emit.v1` writer is a compact, caller-ordered 64-byte
primitive, so it does not meet this consumer's sorted, indented 65,536-byte
contract. The new value construction and writer therefore remain Test-specific
until another consumer demonstrates the need for a reusable Stdlib abstraction.

The family-check response records `execution.check_result_sha256` from the
serialized `mncs.check-result/1` document produced by this same public-result
path. The digest matches the public JSON bytes, including ordering,
indentation, and the final newline. Values outside the native bounds or runs
that exhaust the native step budget retain the compatibility serializer.

The `mncs.test.public_envelope` module builds successful
`mncs.family-check-response/1` documents. It scans the TestResult and
CheckResult independently before inserting either in the response. The
adapter transports the two sources and execution metadata in one request.
The same module attaches an opaque selection to a CheckResult and wraps
canonical replay records after checking their schema, length and digest.
Replay has no process capability. The shared public JSON renderer returns
pages and a digest. The transport verifies both length and digest.
Raw returned values use the renderer’s canonical operation in one call.
Over-bound inputs and exhausted native step budgets retain the host formatter. The
infrastructure-failure envelope remains host-formatted so it can still be
emitted when native setup or execution fails.

The family CheckResult projection receives the original TestResult and
optional CheckResult as JSON strings. `mncs.test.check_documents` measures
UTF-8 pages and hashes them in MNCS. It calls the same scanner and policy
as the packed entry in `mncs.test.check_result_json_native_v1`. An optional
`input_sha256` binds a previously recorded digest to the token scan.
List and digest expectations are mutually exclusive. A missing digest
requests no digest comparison. The ordinary `--check-result`
path passes the same serialized result document when one is available. The
family-check path uses the same cursor scan to validate the TestResult schema
and verdict, extract selected test identities and inventory/run identities,
and retain the opaque `selection` source span. It no longer builds a Python
value tree for the surrounding TestResult. The family CheckResult public-result
serializer inserts that span as raw JSON and MNCS validates and formats it, so
native-supported checks do not decode the opaque selection into a Python value
tree. Python materializes it only for compatibility when native extraction or
bounded response serialization cannot accept the retained document.

The transport routes documents above 16,896 bytes to the object reader.
For smaller documents the token reader has an 8,000,000-step budget.
When the cursor declines a document, `mncs.test.check_input` projects
the TestResult object through the compiler's structured reader. The
`if_missing` rule supplies empty scope and summary objects and zero counts
without converting explicit null to zero. The `object_items` rule keeps
only object rows in source order. MNCS prepares up to 256 rows and up to
256 failure message chunks of 1,024 bytes. The complete envelope must fit
the compiler's structured limits. Test identities must be scalar values.

Within the token reader's execution bound,
the extractor supports 512 JSON
values, depth 12, 64 object members, 256-byte decoded keys, 1,024 decoded
bytes for ordinary text fields, and 256 test rows. Failure messages decode
raw spans up to 10,240 bytes in at most twelve UTF-8-safe windows and return
chunks of up to 1,024 bytes. The decoder carries JSON escape and surrogate-pair
state between windows and avoids splitting raw UTF-8 characters. Larger
documents or message spans use the established compatibility projection.
Differential tests cover the exact 16,896-byte execution bound, a 10,240-byte
native message, fallback at 10,241 bytes, UTF-8-safe 65th-chunk preflight, a
surrogate-pair escape across a raw-window boundary, and the compatibility path
for larger documents. Existing Test JSON and CheckResult capabilities remain
sufficient; this slice adds no duplicate Stdlib parser. The P-011 follow-up
replaces the CheckResult extractor's `JsonValueV1` tree traversal with a
bounded cursor event stream and source spans. It retains the independent
`json.v1` syntax pass, rejects duplicate keys even when they are unknown to
CheckResult, and stores only decoded key histories needed for that check.
Unescaped failure messages reuse packed UTF-8-safe source chunks directly;
escaped strings continue through the native decoder. The exact 10,240-byte
message and 16,384-byte document cases pass through the native application at
the existing 8,000,000-step ceiling. P-013 extends that same token stream with
family-check metadata for the TestResult schema, verdict, selected identities,
inventory identity, and experiment run identity. The selected identities are
decoded natively; the opaque selection is copied from a bounded source span.
The family consumer uses native metadata for its exact-selection and
inventory-freshness policy, and keeps its previous Python tree path for native
fallback cases. Differential projection tests cover escaped selected
identities, nested unknown selection values, inventory/run identities, and
selection-span preservation; the family-check integration test verifies that
the complete retained TestResult and opaque selection span are not passed to
Python `json.loads` on the native-supported path, while the CheckResult bytes
and digest still match the independent public-result golden. P-015 extends the
same bounded application request with the produced CheckResult document. Its
independent syntax pass and cursor scan extract only the root schema and verdict
needed by the family consumer; Python no longer materializes either artifact as
a value tree on the native-supported path. Oversized or structurally ambiguous
documents retain the Python compatibility path, and invalid schema or verdict
agreement still produces the existing family-check error. P-016 also moves the
selected-identity multiset comparison, compiler-inventory freshness check, and
TestResult/CheckResult verdict agreement into that native scan. Python retains
the previous comparisons only when the native request or artifact falls
outside the scanner's published bounds.
P-017 extends the same application to emit the public CheckResult document as
native bytes. When family metadata is supported and the bounded unresolved
field fits one native chunk, the app returns an empty projection record
alongside the complete public document; Python skips `check_result()` and does
not rebuild the public CheckResult tree. The family adapter carries those bytes
and the retained TestResult `selection` span (or `null` when selection is absent)
to MNCS key ordering and public JSON formatting, where MNCS sorts the selection
member and computes the digest over the final emitted bytes. Unsupported family
metadata or multiple unresolved chunks retain the full projection and use the
established compatibility path. The independent public-document golden,
multichunk bound, field-text key-order case, projection regressions, family
consumer integration, and live declared family check pass with matching
CheckResult bytes and digest.
P-018 removes the native-supported family path's synthetic Python TestResult
mapping as well. Verdict, selected identities, inventory identity, run identity,
and runner exit status stay in scalar locals; the full TestResult tree is
materialized only for native or response-serialization fallback. The two live
family consumer regressions pass with the integrated Stdlib JSON cursor provider.

P-020 moves supported family-check manifest selection into
`mncs.test.family_check_manifest_native_v1`. MNCS parses the bounded source
tokens, selects the unique requested definition, validates its supported
selector fields, and hashes the compact key-ordered definition. Python receives
only the manifest path, inventory identity, sorted test identities, and
definition digest needed by the runner; it no longer builds the manifest's
typed-value tree on this path. At initial delivery, escaped text and unsorted
identities stayed on `load_family_check`'s compatibility path. Differential
tests compare native projection and identity against that independent loader,
and the family consumer test proves the supported path does not call it. These
checks pass when the integrated Stdlib JSON cursor provider is selected. The
Environment's default local Stdlib binding remains two commits behind
`origin/main`; its existing read-only Test scope cannot reconcile that provider
checkout, so provider selection remains an open Environment pressure.

P-021 introduced the original packed request reader. The current
`mncs.test.family_request` entry uses a structured projection on the raw
request file. It enforces the external schema, string kinds, required
values and lowercase digests before publishing the binding. Extension
metadata is ignored and duplicate keys use the last value. A consumed
string can occupy up to 4,096 UTF-8 bytes after decoding. Invalid and
oversized requests fail without calling a Python request loader.

`mncs.test.family_manifest` accepts manifest text with the three selection
fields. Its structured projection creates the token chunks in MNCS. The
original packed manifest entry remains available. Both use the same
selector rules and canonical definition digest. A declined projection,
unreadable input or exhausted budget terminates the check before dispatch.
The Python runner consumes the native identity set digest and definition
digest directly. The native integration covers 22 requests and 31 manifests
with independent golden hashes, including preservation of the last successful
output when a request fails.

The definition writer walks the parsed check in key order, replacing the
selector with its sorted representation and canonically quoting decoded
metadata. The six executable field names are checked after decoding keys.
The selected check fits 16 fields. Metadata supports strings, booleans,
nulls, integers, arrays and objects. Decimal and exponent forms are refused
to avoid hashing a noncanonical number. Metadata strings use the 512-byte
decoder. Manifest paths use a separate 4,096-byte
buffer and retain escape state across pages. This is a UTF-8 byte limit,
so some paths within the Commons character limit can exceed it. The same
applies to 512-byte test identities. These bounds and the 64-chunk document
limit apply even to the compatibility runner.

P-022 extends the native family-check manifest projection to valid escaped
selector text and unsorted test-identity lists of up to 32 entries. MNCS decodes
escaped UTF-8 text through the existing token parser, sorts bounded identity
lists natively, rejects duplicates, and hashes the loader-normalized definition
with canonical JSON string escaping. Already sorted lists retain the existing
256-identity bound; larger unsorted lists and representations outside the
native text or execution bounds originally went through the retired Python loader. Golden
comparisons cover the normalized definition digest, escaped top-level and
selector identities, quote/backslash/control escaping, a Unicode surrogate
pair, two-item and 32-item unsorted lists, and native fallback behavior. The
manifest suite passes with the integrated Stdlib JSON cursor provider and
release MNCS toolchain.

P-023 extends `mncs.test.family_check_request_native_v1` to decode valid escaped
JSON string values through the Test token module, preserving the runner's
consumed scalar values and lowercase digest checks. At that point, escaped
values had a 256-byte raw bound and plain values retained 512 bytes.
Differential tests include escaped identity, revision, slash, digest-prefix,
and Unicode scalar forms, and prove supported escaped requests bypass
`load_family_check_request`. Duplicate keys, extension fields, malformed
values, and over-bound requests retain the existing Python validation path.
The complete compiler-backed family-check command passes with the updated
request app and integrated Stdlib JSON cursor provider.

P-024 extracts the Test-owned JSON string decoding path into the shared
`json_order.decode_string` capability. Both the family-check manifest and
request projectors now use the same bounded escape, surrogate-pair, and UTF-8
decoder, removing their duplicated projector-local value-copy and decode paths.
The decoder admits raw string content up to 512 bytes; JSON object keys retain
their existing 256-byte ordering limit. Independent comparisons cover a
510-byte and 516-byte escaped request strings and a 330-byte
escaped manifest identity with its loader-normalized digest. The related
request, manifest, and public-result suites pass against the release MNCS
toolchain and integrated Stdlib JSON cursor provider; the compiler-backed live
family-check command also passes with the shared decoder in both projectors.

P-025 initially extended the native family-check manifest projection's
unsorted selector identity sort from 32 to 64 entries. At that milestone,
65-item lists retained the validated Python loader fallback; already sorted
lists kept their existing 256-item native bound. Differential coverage
verified the 64-item reverse-order result and canonical definition digest
against the independent loader.

P-026 replaces that bounded quadratic sort with an iterative bottom-up MNCS
merge sort and admits unsorted selector identity lists through the existing
256-item contract. Differential coverage verifies native sorting at 65 and
256 entries against the independent loader and canonical digest. A 257-item
list remains outside the existing contract: the native projector declines it
and the loader preserves its `ManifestError`. The full manifest suite passes
with the release MNCS toolchain and integrated Stdlib JSON cursor provider, and
the compiler-backed live family-check consumer passes with the updated app.

P-027 extracts the bounded lexicographic merge sort into the shared Test
module `mncs.test.identity_sort_v1`. The family-manifest projector uses the
shared sorter through 256 identities, and the CheckResult projector replaces
its separate quadratic selection sort with the same implementation. CheckResult
compares already ordered identities directly, preserving native budget for the
common case. Differential tests cover reversed 64-item CheckResult identities
and reversed 256-item manifest identities. CheckResult retains its Python
compatibility route when a 256-item comparison exceeds the existing 8M-step
application budget; the native app does not claim support after budget
exhaustion. The combined manifest and CheckResult suites pass 29 tests, and the
compiler-backed live family-check consumer passes with both shared-sort users.

P-028 adds canonical JSON string writing and seeded writer hashing to the
shared Test JSON module, removing the duplicate escaping and chunk-hash loops
from the manifest projector. The family manifest returns a domain-separated
digest of its sorted identity array; `run_family_check` passes that digest to
CheckResult instead of transporting a second copy of up to 256 identities.
CheckResult hashes decoded identity tokens as it scans them, retaining only the
previous identity for strict-order validation and a SHA-256 state. This avoids
both a Python typed-value tree and the native 256-element identity array on the
supported digest path. Independent tests cover compact canonical digests,
quote, backslash, newline, and Unicode escaping, plus the 128-item native
CheckResult bound. A 256-item digest comparison still exceeds the existing
8,000,000-step budget and retains its compatibility fallback. The focused
manifest and CheckResult suites pass, as do the affected public-result binding
regressions and the compiler-backed live family-check consumer.

P-029 reduces the state and per-identity work on that digest path without
changing its 8,000,000-step ceiling. The shared Test JSON writer hashes
canonical strings directly in 64-byte windows and streams ordinary UTF-8 bytes
without creating an escape record. CheckResult stores identities in a bounded
list only when the list projection is needed; digest mode leaves that
accumulator empty and validates strict ordering against decoded byte windows,
without widening each identity to a 512-byte row. Differential tests cover
control-character escaping, Unicode, quotes, backslashes, unsorted identity
rejection, and the existing 128-item digest result. The 256-item CheckResult
case still takes its compatibility fallback at the enforced 8,000,000-step
limit; no limit was raised. The 256-item manifest sort and canonical digest
remain native and pass their independent loader comparison.

P-031 specializes the native CheckResult text decoder into compile-time
iteration windows of 16, 64, 256, 512, or 1,024 bytes. Previously every short
identity paid for a 1,024-step decode loop, even when only a few bytes were
present. The 256-item digest case now completes below the existing 8,000,000
step ceiling, including identities with quotes, backslashes, line breaks,
Unicode, and control characters. Its digest matches an independent canonical
JSON and SHA-256 expectation, and the family metadata adapter consumes the
native comparison and source span without materializing the TestResult tree.
Both digest comparison and explicit identity-list comparison now complete at
the 256-item bound. The list path returns native identity metadata, while the
family runner's digest path carries comparison fields and the opaque selection
source span. No additional Stdlib parser or higher execution ceiling was
needed. P-032 routes the canonically ordered family envelope directly through
the MNCS cursor document formatter instead of the legacy 512-token tape. The
cursor formatter admits 1,024 values and emits 4,096-byte continuation windows
so each application call stays within its 8,000,000-step ceiling. The 256-ID
family envelope now matches independent JSON bytes and SHA-256 expectations
through native execution.

P-033 raises the Test key-order parser's value ceiling to 1,024 and keeps
compact scalar-only arrays as source spans in its MNCS value representation.
That avoids reversing and recursively emitting one linked node per array
element. A public object containing a 1,021-item array reaches exactly 1,024
native values; after the 512-token tape declines, MNCS orders the object keys
and the existing cursor formatter emits the document. A 520-element array
with a nested unsorted object keeps its structure and also sorts natively. Both
results match the independent Python byte and SHA-256 goldens, and the adapter
calls compact JSON transport once with `sort_keys=False`. A direct whitespace
case verifies that the source-span optimization keeps canonical compact
output. The 65,536-byte source, depth-12, 64-member, 256-byte key, and
8,000,000-step bounds remain in force. Arrays whose descendants exceed the
value or execution bounds retain the established compatibility path.

P-034 uses a bounded MNCS task stack for large retained array and object
member lists; smaller value graphs keep the existing recursive writer. Large
arrays containing object values no longer consume one native call frame per
element. The task tier follows retained writer work, so scalar-only arrays
collapsed into compact source spans stay in the small tier. An object with an
array containing one unsorted object and 1,019 integer elements reaches
exactly 1,024 values, sorts natively, and matches independent output bytes and
SHA-256. The parser's value, depth, member, key, input-size, and execution
bounds remain unchanged.

P-035 moves the CLI's `ensure_ascii=True` Unicode handling into
`mncs.test.public_result_json_ascii_v1`. The adapter first obtains the
formatted UTF-8 document, then sends non-ASCII documents to MNCS, which
validates JSON with the shared cursor, decodes scalars with the Stdlib UTF-8
stepper, and emits lowercase `\uXXXX` escapes or UTF-16 surrogate pairs.
Existing ASCII escapes and document formatting remain byte-for-byte intact.
Python no longer traverses the value graph to choose the ASCII path; it checks
the serialized byte string and keeps the exact `json.dumps` compatibility
fallback when input or expanded output exceeds 65,536 bytes or native execution
is unavailable. Differential coverage includes Unicode keys and values,
control and literal escapes, supplementary characters, a scalar at the
UTF-8-safe 1 KiB chunk boundary, and expansion-limit fallback. MNCS uses the
existing Stdlib cursor and UTF-8 decoder; this slice adds no duplicate shared
parser.

P-036 fixes the large Unicode continuation path exposed by P-035. MNCS
serializes the fixed SHA-256 block buffer as a 64-byte integer array, while
the Test adapter had accepted only a string representation. The adapter now
validates and forwards both wire forms and seeds native digest continuation
with the canonical byte-array form. An independent 22,017-byte Unicode
document passes through two native digest windows and matches `hashlib`; the
11,000-character CLI case completes native tokenization and digesting before
retaining the exact compatibility output when ASCII expansion exceeds the
65,536-byte native bound. Verification passed all 40 public-result JSON tests
and the `validate-manifest` CLI regression. It selected the integrated Stdlib
provider at `3d9e077`; the local Stdlib root at `c606f8` predates the JSON
cursor API used by these applications.

`mncs.test.identity_pages` builds the run ID from the original provenance,
profile, plans, inventory, execution and ordered test IDs. Profile 0.19
projects selected values as compact, sorted JSON in UTF-8 pages. MNCS
assembles the fields in canonical order and hashes the stream with
`sha256_pages`. A run accepts up to 256 test IDs and 1024 pages including
punctuation. Structured document and execution limits still apply.
A failed request does not publish a partial digest or retry in Python.

ArtifactStore sends payloads as binary stdin and supplies explicit file
grants for existing artifacts. Language streams SHA-256 into a read-only
digest page. `mncs.test.artifact_identity` checks alignment and returns
ordered digest slots. Each invocation accepts up to 128 inputs, including
at most one stdin stream. Each input can be up to 1 GiB. File, manifest,
compiler, runner and source hashes use the same path from the first call.
Missing or oversized grants fail before an identity is returned.

The adapter enumerates library leaves and batches their grants. The
original library-tree entry accepts up to 512 files. The wide entry accepts
up to 1,024 files, with the same limit of 1,024 UTF-8 bytes per relative
path. The artifact collector accepts up to 512 paths per request. Both
tree entries use the same merge sort, visiting files before subdirectories.
Each file contributes one live page containing the path, a NUL, 64
lowercase digest characters and a newline. The v2 request still carries
four little-endian words per leaf and accepts packed UTF-8 path strings.
Empty trees use SHA-256 of the empty stream. Larger trees and unreadable
entries fail explicitly. The adapter no longer selects a different digest
implementation based on warmup, file size or an exhausted native budget.

The original result-identity applications remain available to callers of
their versioned contracts. The current runner has no retained hash session
or Python SHA state conversion. Public JSON serialization and other host
identity helpers are separate migration work.

The lineage entry in `mncs.test.identity_pages` computes execution and
observation hashes in order for batches of up to 256 rows. It uses the
lowercase execution digest in the observation JSON. Nulls, escaped strings
and object-valued statuses retain their JSON types. The integration test
checks both digests against independent compact JSON reference vectors.
The original versioned applications remain available to existing callers.

`mncs.test.inventory_filter_v2` owns substring filtering over the Test
inventory. The adapter prepares the runner's existing searchable fields and
projects native-selected indices back to their records. Candidate and filter
batches are bounded at 16. Each MNCS request scans a complete search text up to
65536 UTF-8 bytes in at most 17 UTF-8-safe segments and filters up to 1024 bytes.
The kernel uses live byte slices for internal and cross-segment matches.
The adapter limits dense requests by length and count. It does not inspect
potential match positions. Longer inputs use the inventory page entry.
Each page compares up to 2048 possible starts against a fragment of up
to 2048 bytes and returns a mask. The next page advances both inputs by
the fragment length, retaining only starts that still match. Adjacent
windows overlap so a match can span a window or split a UTF-8 scalar.
All comparisons run in MNCS, including selections beyond 64 calls.
Transport errors propagate to the caller.

`mncs.test.exact_identity_selection_v2` owns matching family-check compiler
test identities against the current inventory. The adapter retains sorted
request order and transports up to sixteen UTF-8 parts per page. The
MNCS window keeps a boolean for each candidate and request pair. Each
page can eliminate candidates. The last surviving inventory row wins.
The adapter passes the returned rows to the next page, then projects the
final indices back to inventory records. A new window starts for each
16-by-16 block. Longer inputs and inventories spanning more than 64
calls use the same native comparison.

Verification coherence also uses the shared native-application transport, so
its descriptor resolves libraries from the selected Environment closure.
Repository verification resolves declared sibling-library paths from the
checkout's bounded ancestor roots, keeping the same obligations usable in
linked worktrees.

When a result has no native suite fold, the MNCS application
`mncs.test.result_summary_v1` owns its aggregate counters. The adapter sends whole public rows to
`mncs.test.summary_rows`. The application folds core totals through `mncs.test.suite` and applies the
result-envelope failure-class projection, including expected failures. The
Python runner validates the returned counters and records
`mncs.test.result_summary` as their authority.

The result has two layers:

- `mncs.test-result/1` carries detailed test outcomes, native results,
  classifications, diagnostics, declaration/test-case/subject/execution/
  observation identities, artifacts, and reproduction;
- `mncs.check-result/1` is a small action/Forge-facing envelope with the
  top-level verdict, claim, digest, unresolved list, `selection` field, and a
  digest-bound reference to the detailed result. Detailed test
  records are not nested into the check, so Actions and Forge can reason from
  a small machine-readable witness and retrieve the raw result only when
  needed. The native check-result projection application assembles this policy
  envelope; the host adapter passes it through the bounded native public-result
  serializer and publishes its artifact.

## Minimum-sufficient verification

`mncs.verification-plan/1` is the selective provider boundary. Ravel supplies a
plan from the compiler's `mncs.semantic-impact/1` projection and inventory;
the runner verifies the current source and subject binding, then selects exact
test-case identities. The plan records its level, impact counts, risks,
escalation reasons, graph identity, and proof stop condition. Plan selection is
identity-based rather than substring-based. A stale or incomplete plan is an
explicit UNKNOWN/invalid invocation condition, never a reason to broaden to a
full suite without a new plan.

The transport authority is MNCS-Commons, not this runner: the family validator
owns schema revision, identity, vocabularies, proof boundaries, and
cross-repository bindings. mncs-test contributes only role-specific inventory
membership and executable-test checks. The shared mutation corpus is exercised
by family contract tests so malformed identities, stale source bindings,
unknown levels/reasons, incomplete impact, and inventory mismatches have one
disposition across consumers.

## Ambient verification coherence

`mncs.test.verification_coherence` is the native reuse/selection policy
for ambient verification. The host (mncs-environment) measures the
current world — declaration, subject-content, executor, toolchain,
inventory, repository revision, and dirty-content identities — and
transports records; the module owns every decision: strict bound-identity
admission, lifecycle/executor/provider gating, exact pattern resolution
against recorded inventory, a bounded run queue with deferral, and
fail-closed contradictory/unresolved statuses. Fresh obligations queue
for discovery execution; recorded FAIL stays current knowledge.

The module is invocable as the `test-verification-coherence` native
application (`bin/mncs-test-coherence`, contract
`mncs.test-verification-coherence/1`). The structured entry suite checks
schema rejection through the same command. `bin/mncs-test-provider` likewise
exposes the native batch provider. The provider, selection, digest and both
coherence commands are executable descriptors. The compiler checks arity,
relative paths and distinct outputs before dispatching the corresponding
MNCS application with its declared structured grants.

## Family verification

`bin/mncs-test-verify` (`tools/mncs_test_verify.py`) evaluates one
repository's verification obligations end to end:

```text
obligation inventory
        ↓ host measures (git, content digests, compiler test-inventory; no execution)
native coherence policy → current / queued / deferred / excluded
        ↓ queued native suites, identity-bound
`mncs test` → file-captured mncs.test-result/1 (stdout is never parsed)
        ↓ native digest policy
compact digest + content-addressed receipt → repo-local Store vault
        ↓
one agent-facing report (considered / reused / executed / failed)
```

Soundness rules, never violated to look fast:

- the native coherence module owns every reuse decision; the host only
  measures and transports;
- unmeasurable is UNKNOWN, never queued blindly and never green;
- only `native_first_class_test` obligations with an explicit
  single-source binding execute; everything else is reported with its
  status/reason and left unexecuted;
- a recorded FAIL stays a FAIL (current knowledge);
- a changed test selection always re-executes, even when the bound world
  matches: `mncs.test.verification_selection_v1` resolves exact and
  wildcard declarations against the compiler inventory and decides
  receipt coverage; the host canonicalizes inventory/receipt identity
  order for transport and validates the native result;
- verifier upgrades invalidate (the verifier implementation is digested
  into the repository fingerprint);
- corrupt or missing receipt files heal from vault authority (the
  Store head is re-projected; re-execution happens only when no
  authoritative evidence matches); deterministic execution makes
  concurrent races converge (the Store reports DUPLICATE, receipts stay
  valid);
- PASS→FAIL transitions report `REGRESSION`, FAIL→PASS report `FIXED`;
  history recall across an intervening different verdict reports a
  `recalled` transition and never pretends it executed now.

The repository fingerprint binds the revision, MNCS-source status,
verification manifests, the verifier implementation, outside
library-root content, and the ambient stdlib-root authority
(measured since the v2 campaign closed that hole), so
documentation/script changes preserve reuse while any suite edit
re-executes. Per-obligation file precision needs the compiler to
report a resolved module closure (pressure MNCS-TEST-P-014; contract
requested in `docs/compiler-closure-contract.md`). Exit codes are
`0` pass, `1` fail, `3` incomplete, `2` harness error.

Coherence policy v2 (`mncs.test.verification_coherence_v2`,
request `/2`) adds semantic closure reuse: evidence stays admissible
across revisions with reason `closure_current` when both sides carry
a trusted, equal source closure under the same fileset rule, even
when the revisions differ. The host closure covers every `.mncs`
file under the obligation's library roots plus the repo manifests,
the verifier, and the ambient stdlib authorities; the MNCS-only
fileset is grounded in toolchain behavior (resolution reads
`.mncs` candidates only; test bodies run with zero grants). Policy
v1 stays frozen for the environment ambient flow. `verify --changed`
is the affected-test dry run: same measurement and native
coherence, no execution or writes, reporting `would-reuse` /
`would-execute` with the moved identities named per obligation.

Evidence authority lives in the Store vault, not the receipt files
(pressures MNCS-TEST-P-015/P-016, both closed). Each admission is an
immutable vault object under an obligation-scoped identity carrying
core + lineage + producer; the head is the lineage-chain tip, with a
deterministic smallest-id rule for concurrent forks. Receipt files
are projections repaired Store→file when divergent; unreadable
authority fails closed (fresh execution, never silent reuse); only
`--no-store` accepts file authority, explicitly degraded.

The verifier sends up to eight independent snapshots to
`bin/mncs-test-evidence-lineage REQUEST.json RESULT.json`. Each contains
at most 64 links. MNCS resolves the head, the immediate parent used for
projection repair, and the producer-eligible chain for recall. The application
returns one-based positions in each input snapshot. Zero means no reference.
A gap or repeated link ends the walk while preserving the eligible prefix.
A nonempty history without a tip and a snapshot with duplicate identities
both fail closed. Ineligible producers are skipped without losing access to
older eligible receipts.

The native selection application resolves the
current requirement and admits only historical receipts with exact
coverage. A separate native recall application batches semantic
comparisons through the v2 `closure_admits` predicate, including its
trusted, non-empty closure checks. Candidates arrive in newest-first order.
The verifier passes the selection mask alongside the original bounds.
MNCS returns the first eligible index in that same order.
The sentinel 64 lies beyond every valid index. The verifier checks the
index against the live candidate count and projects the chosen receipt.
Native coherence policy then verifies
each selected receipt on a second pass; recalled reuse is reported
distinctly (`recalled-closure`, recall note, head context).

Policy generations, steady state: v1 (`/1`) serves the environment's
ambient verification flow and the frozen oracle's compatibility
baseline (both live); v2 (`/2`) is canonical for provider
verification (`mncs-test-verify` direct and via `mncs-env test`).
Result envelopes are identical (`/1`); converging ambient to v2
needs environment-owned closure measurement and stays future work.
Re-audited 2026-10-03: `mncs-environment/mncs_env/verification.py`
still consumes request `/1`, so the split stays deliberate.

Run cost model (measured 2026-10-03 on this repo, 4 obligations):

- one verify run holds at most one read-only and one read-write
  Store handle (`RunStores` in `tools/mncs_test_verify.py`), opened
  lazily and closed explicitly even on failure; open failures are
  cached so an unreadable vault reports `unavailable` per obligation
  without repaying the failing open. Sharing is sound because
  `current_generation` re-reads the head file on every access and
  `find_bound_objects` rebuilds its projection when the head moves.
- each distinct source closure is measured once per run (pure
  function of libraries/repo/manifest/toolchain); `closure_files`
  counts actual hashing work, not obligations times files.
- warm verify (0 suites): ~2.5s, 6 subprocesses
  (2 inventory, 1 coherence, toolchain, 2 git), 1 store open:
  ~1.5s Store session open (Store-owned artifact verification),
  ~0.4s native coherence, ~0.36s compiler inventory, the rest
  measurement. Previously ~7s with 4 store opens.
- cold verify (2 suites, existing vault): ~6.2s, 10 subprocesses,
  2 store opens (1 shared reader, 1 shared writer). A first-ever run
  with no vault opens nothing for reads (`empty` without opening)
  and opens the writer once for admission.
- coherence is one native batch per pass (initial plus, when selected
  recall candidates exist, one recall pass). Semantic recall batches
  at most four scans (256 candidate comparisons) per process and splits larger
  workloads into bounded calls; one malformed obligation cannot
  contaminate the other coherence rows.
- selection admission handles up to three scans per process and 64
  candidates per scan, with a 131072-unit comparison budget per candidate
  and a 1 MiB request ceiling. See Verification comparison-work admission.
- the remaining warm floor is owned elsewhere: Store session init
  (pressure MNCS-TEST-P-017) and `mncs` process startup per
  inventory, coherence, and recall call. No test-owned resident daemon exists:
  it would amortize only the Store open while adding lifecycle and
  staleness risk, so the fix belongs in the Store layer.

Per-test selection stays out: per-test `semantic_fingerprint` is the
canonical form of the test function itself
(`mncs-model/src/identity.rs`), so a callee edit does not move the
caller's fingerprint. Fingerprints are not transitive; obligation
granularity stands until a compiler contract states otherwise
(P-014 notes).

## Native digest

`mncs.test.digest` owns the relevance decision and typed projection for
agents: `structured_read` validates the bounded `mncs.test-result/1` view,
including verdict and failure-kind vocabulary; counts fold through
`mncs.test.suite` (never recomputed); failure rows echo the oracle's
expected/actual/code triple plus source location in test order under a
`max_failures` bound; omissions are counted; verdicts are never invented.
The MNCS digest transport projects the public `scope.module` key into
`module_name` and supplies zeroes for missing or null source locations.
`bin/mncs-test-digest` accepts a request and output path. The report entry
accepts a raw result and writes paged text or JSON to stdout. Select the
compiler with the executable path and apply any timeout in the caller.
When saving a digest, use distinct normalized paths relative to the grant root.

```bash
"$MNCS" run-app native-applications/test-digest-report.json \
  --grant-structured test_artifact --step-budget 8000000 -- \
  tests/fixtures/digest/result.json --format text --max-failures 8 \
  --digest-out .mncs/digest.json
```

## Capability surface and environment routing

The provider seam is routable through the environment without secret
knowledge:

- `mncs.test-result/1` → `bin/mncs-test` (one native suite);
- `mncs.test-verification-coherence/1` → `bin/mncs-test-coherence`;
- `mncs.test-obligation-selection/1` → `bin/mncs-test-selection`;
- `mncs.test-digest/1` → `bin/mncs-test-digest`;
- `mncs.test-verify/1` → `bin/mncs-test-verify` (effects `verify`).

From an entered session, `mncs-env test <session> --checkout <repo>`
resolves the checkout, invokes the bound verify capability with that
checkout as its working directory, and streams the provider report; the
invocation is recorded in the session store. Capability selection and
reuse policy live in the native modules; the environment only routes.

## Doctor and Forge posture

Doctor composes through `mncs-doctor verify
--verify-cmd="mncs-test-verify ..."`; provider exit codes propagate
honestly (INCOMPLETE fails verification with the compact reason
attached). Doctor repairs infrastructure, never verdicts: corrupt
receipts heal by re-execution inside the verifier, and Doctor's own
inventory cache refreshes through normal runs. mncs-test deliberately
publishes no competing `:repository-remediation` capability; that
contract belongs to mncs-doctor's provider.

The native `mncs.test-result/1` and `mncs.check-result/1` envelopes
satisfy Forge's provider validators (schema, provider, verdict
vocabulary, per-test id/verdict, run identity). Actions
selective-family-proof already invokes direct-executable runners
natively (legacy `run --manifest` only for `.py` runners); the
remaining legacy bit is Forge's own `mncs_development._test_command`
in the single-repo invoke path, which is Forge-owned work (pressure
MNCS-TEST-P-013).

## Failure taxonomy

`PASS`, `FAIL`, and `UNKNOWN` are intentionally not collapsed. `FAIL` covers
native assertion/expectation failures; `compile_failure`, `runtime_failure`,
`timeout`, `infrastructure_failure`, and `invalid_invocation` remain explicit
classifications. Unsupported capability is `UNKNOWN` and has a dedicated
exit code. Expected compile rejection and expected runtime failure are
passing test outcomes, with their evidence preserved. Finite passing evidence
is never promoted to universal proof.

## RFC 0034 identity mapping

The first-class path keeps the RFC 0034 epistemic layers visible:

```text
compiler `test` declaration → TestCase definition
                         → retained-session TestExecution
                         → Observation
                         → native OracleEvaluation
                         → bounded empirical result projection
```

The declaration identity names the source slot, while the body-sensitive
test-case identity names the executable case. The production subject identity
and fingerprint are carried separately. A test edit therefore changes test
and experiment evidence without silently changing the production subject.

## Reproducibility

Each process request and stdout/stderr stream is persisted under the artifact
root with a SHA-256 digest. The result binds source, manifest, compiler, and
library roots to a deterministic `run_id`, records the profile and budgets,
and supplies a safe non-executing replay record. Host environment details are
limited to facts needed to distinguish the runner and are not used to alter a
native verdict.

## Boundary review

The repository does not modify Forge. The public seam is a provider command
that accepts a manifest and emits `mncs.check-result/1`; future Forge can
orchestrate this seam exactly like other independent providers. It should not
reimplement manifest semantics or inspect individual assertion fields to
decide family health.

## Verification comparison-work admission

`mncs.test.verification_selection_v1::work_estimate` owns the
conservative comparison-work model used before receipt selection. The model
counts pattern resolution, duplicate checks, required-set sorting, inventory
ordering, and recorded-set comparisons. Its cumulative arithmetic uses
`mncs.std.budget.v1`; limits remain Test policy. Rejection is absorbing and
never authorizes receipt reuse.

The verifier submits raw patterns, inventory and receipt identities to
`bin/mncs-test-receipt-selection REQUEST.json RESULT.json`. The MNCS application
checks typed observations and UTF-8 overflow, preserves execution order and
sorts a separate view for exact comparison. A scan admits at most 64 identities
of 1024 bytes each and 64 historical candidates. Each candidate shares the
resolution and receives its own 131072-unit work check. Invalid candidates
retain their positions with a false decision.

Transport groups up to three scans and splits requests at the 1 MiB or node
limit. Chunks must agree on the resolution and head. The older page and batch
planning commands remain available to callers of their original schemas.
Verification counts each direct invocation in `selection_runs`.

P-037 raises the Test public-result key-order parser and cursor formatter object
member bound together from 64 to 128. The 128-member fixture uses one-element
arrays, which makes the input exceed the legacy 512-token tape while keeping
native sorting and formatting within their execution budget. The output bytes
and SHA-256 match an independent Python golden through the native key-order and
cursor-formatting applications. At 129 members, both applications decline and
the established compatibility path preserves the exact bytes and digest.
Larger or more expensive objects, including 256-member objects and long-key
shapes that exceed the 8,000,000-step budget, continue to use that fallback.
Verification passed all 42 public-result JSON tests and the validate-manifest
regression using the integrated Stdlib JSON cursor provider at 3d9e077.

P-038 adds a bottom-up native merge-sort tier for objects above 128 members and
raises the Test key-order and cursor formatter bounds together to 256. The
129-member transition, ascending and descending 256-member objects, and
duplicate-key rejection after the transition are covered directly. Both
256-member input orders match independently generated JSON bytes and
SHA-256; at 257 members the native applications decline and the existing
compatibility route preserves exact output. The native token-document bound
change also required refreshing the dependent CheckResult app binding; its
medium-result consumer regression and all 46 public-result JSON tests pass
with the integrated Stdlib JSON cursor provider at 3d9e077. Existing value,
depth, key-length, input-byte, and execution limits remain in force.

P-039 raises the native key-order and cursor formatter object-member bounds to
512 without increasing the 8,000,000-step execution ceiling. The key-order
parser tracks strict ascending and descending source order: it switches to the
merge-sort representation at 32 members, reverses an ascending prefix when
that transition occurs, and avoids merge passes when the remaining input is
monotonic. Short unescaped keys use a 16-iteration decode/copy path. Independent
JSON-byte and SHA-256 goldens pass through the consumer at 257 and 512 scalar
members in both ascending and descending input order; tests confirm Python
compacts once with `sort_keys=False`. A shuffled 256-member object exercises
the merge-sort path directly. At 513 members native key ordering declines and
the compatibility serializer preserves exact bytes and digest. The complete
public-result JSON suite passes all 50 tests with the integrated Stdlib JSON
cursor provider; the fixed value, depth, key-length, input-byte, and execution
limits remain in force.

P-040 extends the native key-order and cursor formatter member bound from 512
to 640. Ascending and descending 640-member scalar objects now pass through the
full public-result path, with Python compacting once using `sort_keys=False` and
the final bytes and SHA-256 matching independent goldens. The 513-member case
also moves from the P-039 compatibility path to native ordering. At 641
members the key-order application declines and the exact sorted compatibility
output remains. Experiments against the unchanged 8,000,000-step ceiling
showed 672-, 768-, and 1,023-member monotonic inputs exhaust the native budget;
the implementation therefore bounds its merge/reverse work at 640 instead of
raising the execution limit. The existing 1,024-value ceiling remains
independent of this object-member bound. All 53 public-result JSON regressions
pass with the release MNCS binary and integrated Stdlib JSON cursor provider.

P-044 removes the Python typed-value preorder tape from public-result
serialization. Python now compact-encodes a supported value once as JSON
transport bytes, then MNCS validates and tokenizes the document through the
Test-owned `json_token_cursor_v1` path and uses the existing native token and
document formatters for ordering, pretty output, and digesting. The native
token tape remains bounded at 512 tokens; larger token shapes can continue
through the bounded document formatter when its value, depth, byte, and step
limits admit them. Python retains a compatibility preflight for non-string
mapping keys, custom containers, and cycles, plus exact sorted fallback when
native bounds or execution budgets decline an input. Independent output-byte
and SHA-256 comparisons cover large integers, finite floats, Unicode and
control text, large objects and arrays, and expanded output. The complete
public-result JSON suite passes all 56 tests with the release MNCS binary and
integrated Stdlib JSON cursor provider.

P-059 removes the Python token-array round trip from ordinary public-result
formatting: documents accepted by native key ordering flow directly into the
MNCS cursor formatter. P-060 keeps large objects on a native route when key
ordering declines its step budget. The tokenizer returns each bounded token as
one packed 53-bit-safe integer; Python forwards those words unchanged, and the
native formatter validates and decodes them while deriving payload offsets from
the original UTF-8 chunks. The 33,361-byte, 40-field differential case now
sorts and formats through this native token path with bytes and SHA-256 matching
independent expectations. Inputs that exceed the 512-token tape or its step
budget retain sorted compatibility encoding and the bounded native document
formatter. The 65,536-byte input/output bounds and 8,000,000-step ceiling are
unchanged. All 57 public-result cases pass across the full run and targeted
reruns of the two updated route assertions; the related projection and
family-check suites pass 40 tests. No shared Stdlib API was needed for this
Test-specific wire format.

P-061 extends Test-native public-result key ordering from 640 to 641 members
without raising the 8,000,000-step ceiling. Ascending and descending 641-member
objects now stay on the native key-order and cursor-formatting route; independent
JSON-byte and SHA-256 expectations match, and Python compacts each value once
with `sort_keys=False`. A 642-member object still declines key ordering and uses
the exact sorted compatibility serializer. The bounds remain explicit in the
native parser, merge/reverse passes, and packed-token value validation.
All 59 public-result JSON regressions pass with the release MNCS binary and
integrated Stdlib cursor provider.

P-075 extends the native monotonic key-order path to 642 object members under
the same 8,000,000-step ceiling. Ascending and descending 642-member public
results match independent JSON bytes and SHA-256 through native key ordering and
the public formatter, with one unsorted compact transport. A shuffled 642-member
object still exceeds the key-order app's step budget; the adapter preserves the
exact sorted compatibility output in that case. Parser, merge/reverse-pass, and
packed-value bounds stay aligned at 642, and no execution limit is raised.

P-076 caches the first eight decoded key bytes as a zero-padded big-endian
prefix in the Test key-order value. MNCS compares that prefix before scanning a
remaining key suffix, preserving UTF-8 byte order for Unicode and zero-byte keys.
For shuffled `field-NNN` objects, the exact native merge-sort boundary moved
from 522 to 596 members under the unchanged 8,000,000-step cap. The 596-member
output matches an independent sorted JSON golden; 597 members still exhaust
the budget and keep exact sorted compatibility serialization. The 642-member
shuffled case continues to decline safely.

P-077 removes a repeated object-variant match from each active merge step by
using the key, value, and tail already bound for the comparison. With the
8,000,000-step ceiling unchanged, the sampled shuffled `field-NNN` permutation
now completes the full public-result path natively through 599 members; its
pretty JSON bytes and SHA-256 match independent expectations, and Python sends
one unsorted compact transport. A sweep of each size from 600 through 642 for
that permutation still declines at the native key-order budget, including 642;
the exact sorted compatibility path remains in place. UTF-8 and embedded-zero
key ordering regressions continue to cover the comparator.

P-078 adds a bounded indexed merge tier above 599 members. MNCS copies the
object's key/value fields into a fixed 642-entry array, merge-sorts a compact
index array, then rebuilds the linked object list once. This removes the
full-list reversal after every merge pass without changing the 8,000,000-step
ceiling or 642-member bound. The shuffled `field-NNN` cases at 600, 610, and
613 members complete the full public-result route natively with independent
JSON bytes and SHA-256; a 611-member permutation and the 642-member case still
decline safely and retain exact sorted compatibility output. Direct native
key-order checks also match the compact sorted golden at 601, 608, and 609.
The boundary remains shape-dependent because native merge cost depends on the
input permutation. No shared Stdlib API was needed: Test owns this policy and
continues to use the shared JSON scanner.

P-079 separates key and value storage in the bounded indexed merge state.
Merge passes now carry only the key array they compare, then use the sorted
indices to rebuild key/value pairs once. This keeps the 8,000,000-step and
642-member bounds unchanged and moves the sampled shuffled 611-member case
from Python's sorted compatibility encoding to the full native serializer.
Output bytes and SHA-256 match the independent golden, and Python compacts the
input once without sorting. The sampled 642-member shuffled case remains on
the exact compatibility path. No shared Stdlib API was needed because the
representation serves Test's public-result policy and uses the shared JSON
scanner.

P-045 moves the Test runner's compiler-returned `TestResult` and `SuiteSummary`
record projection into `mncs.test.native_result_projection_v1`. Python packs each
bounded ABI document as UTF-8 text chunks; MNCS parses the JSON with the existing
Test JSON cursor, resolves fields by name, and validates finite variant and
integer representations before returning bounded scalar slots. The native
projection now feeds single-test and batch execution adjudication and the final
native suite fold. The native projection integration test checks signed values,
failure variants, all suite counters and rejection of an unrelated verdict
type. It reuses the same input records in combined execution adjudication.
When the projection is unavailable the adapter passes an absent result to
adjudication or reports an unavailable suite fold. Only a native projection
may supply the verdict and counters.
The 16-record batch and 16,384-byte per-document bounds keep transport and native
work finite. The parser already serves this Test consumer, so P-045 did not add a
Stdlib API.

The original P-046 chunked summary projection remains available to callers
of its versioned API. The runner now uses `bin/mncs-test-summary`'s underlying
application, `test-summary-rows.json`, for every non-suite summary. The input
is a `mncs.test.summary-rows/1` document with a `rows` array. Each row needs
a verdict. The native application reads optional status, failure class,
assertions and failures with `structured_project`. It checks the verdict and
converts counts before calling `mncs.test.result_summary_v1::observe_entry`.
Missing or null counts are zero. Boolean counts are zero or one. JSON
numbers truncate toward zero. Decimal strings must contain an integer.
Invalid counts and unknown verdicts fail before publication.

The request must fit the structured artifact bounds of 4 MiB and 32,768
values, including intermediate projections. It accepts at most 256 rows.
The earlier 65,536-byte limit and compatibility fallback no longer apply
to this path. The Python compatibility consumer still transports the
request and validates the counters it receives. The structured entry suite
checks the native command directly.

P-047 adds `mncs.test.execution_result_adjudication_v1` to join the bounded
returned-result projection with the existing ProcessTransport and execution
adjudication policies. Python sends process observations and one compact UTF-8
ABI document per eligible returned result; MNCS projects each TestResult or
SuiteSummary, constructs the bounded execution case, and returns the public
native-result fields and policy decisions in one application call. Batches are
limited to 16 records and each document to 16,384 bytes. Python no longer
converts projected typed slots into an execution-case request on this path; it
still normalizes scalar fields for the public result envelope. Non-returned
executions continue through the lower-cost process-adjudication path.
When combined adjudication declines a returned value, the adapter can try
the separate native projection and adjudication entries. If neither
projection succeeds, the execution case has no native result. The Python
adapter cannot promote the original record to a successful result.

P-048 moves the single-entry returned-result stdout envelope parse into
`mncs.test.execution_envelope_adjudication_v1`. Python transports the original
stdout bytes in UTF-8-safe chunks (at most 32,768 bytes and 32 chunks); MNCS
parses the bounded JSON envelope, projects the returned TestResult or
SuiteSummary, applies the existing process and execution policies, and emits
only the bounded public result fields plus selected execution metadata. Python
no longer builds and re-encodes the typed returned-value tree on this path; it
decodes only the small metadata document returned by MNCS. The native app
reuses the P-047 adjudicator through a projected-value entry point, keeping
policy in one implementation. A cheap status-token prefilter avoids invoking
the parser for ordinary non-returned stdout. Escaped or otherwise unsupported
envelopes, diagnostics, malformed data, nonzero exits, native declines, and
inputs outside the transport bounds retain the prior compatibility path.
Differential tests verify that the exact original stdout reaches MNCS and that
the supported returned result succeeds while Python's full-tree decoder is
disabled; the transport, projection, and live runner regressions verify the
consumer boundary.

P-049 moves retained `mncs-embed` batch response parsing and returned
TestResult/SuiteSummary projection into
`mncs.test.execution_batch_envelope_adjudication_v1`. The adapter copies the
UTF-8 C ABI response as bytes; MNCS validates the bounded array, adjudicates
each call output, projects the typed result, retains the complete execution
metadata used by the public TestResult, and returns the original returned
values as bounded JSON fragments. The batch admits at most 16 calls and a
65,536-byte document carried in at most 64 UTF-8-safe 1,024-byte chunks.
Python no longer materializes successful returned values between embed
execution, suite observation, and public-result serialization. Suite
observation receives the returned value as a raw JSON argument, and the final
public serializer splices the returned array without a host JSON tree.
Unsupported result shapes, native declines, and over-bound documents retain
the existing compatibility path. Independent nested-value expectations,
transport and projection regressions, the live self-suite, and the expected
runtime-failure runner case verify the new path and its fallback-facing
semantics.

P-050 batches retained `TestResult` values through the Test-owned
`mncs.test.suite::observe_many` function. Python groups at most 16 values and
keeps each group within the 65,536-byte input bound, then splices the original
native JSON value fragments inside the MNCS typed sequence representation.
The native suite reducer folds the group without rebuilding the TestResult
trees in Python, reducing the seven-result self-suite from eight aggregation
calls to two (the empty summary initializer and one `observe_many` call).
The first live attempt exposed that a plain JSON list is not an
`ExecutionValue` sequence; the adapter now uses the same `sequence.values`
shape as the MNCS ABI. A transport test checks the typed shape and exact raw
fragment preservation, while live self-suite and first-class assertion-failure
regressions verify native counters and summary authority. The changed suite
interface identity is reflected in the dependent result-summary application
descriptor.

P-051 adds the Test-owned `mncs.test.suite::fold_many` entry point. It builds
the canonical empty `SuiteSummary` and observes the first group of at most 16
`TestResult` values in one MNCS call. Python continues later groups with
`observe_many`, preserving the existing 65,536-byte request bound and raw JSON
fragment transport. The seven-result self-suite now uses one aggregation call
instead of an empty-summary call followed by an observation call. A separate
17-result adapter regression verifies that the first group uses `fold_many`
and the remaining value uses `observe_many`; a direct release-toolchain call
with an empty sequence returns the zero-count PASS summary. Live self-suite,
first-class failure, and result-summary application regressions pass after
refreshing both dependent result-summary application interface identities.
The sequence ABI and reducer remain Test-owned, so this slice required no
Stdlib change.


## Plan and grant selection

The family adapter validates provenance, plan identities and vocabulary.
`mncs.test.plan_selection` classifies the original obligation rows using
the Commons status type. It sorts inventory offsets with the inventory
search kernel, looks up test identities by binary search and emits positions
in compiler order. Summary mode sorts obligations before discovery. Execution
mode retains repository order and reports unresolved native obligations
separately from absent test identities. Verification requests additionally
require distinct inventory identities, an exact count and a nonempty match.

`mncs.test.grant_selection` checks selectors against the complete inventory
during repository binding and resolves grants against the selected subset
before execution. It compares each requested grant with the corresponding
manifest entry. The adapter checks returned positions against the original
identities and forwards only the original manifest payload.
