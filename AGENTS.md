# mncs-test execution contract

`mncs-test` is an independent MNCS family consumer. The semantic testing
surface belongs in `native/mncs/test`; the Python and shell files in this
repository are deliberately narrow transport adapters.

Establish the bounded family context and current compiler/capability identity
before broad search. Query Commons for an existing pressure before recording
another one. The callable identity-invocation pressure
`MNCS-LANG-4F28CEEA0AD8` is resolved in Commons; local record
`MNCS-TEST-P-007` is also resolved. Compiler-owned artifact metadata feeds
the generic bounded provider request projection. The generated inventory
source and its generator have been removed. `tests/provider_projection.mncs`
proves cross-module identity validation and visibility of newly added
declarations without source regeneration.

Before adding host code, check the current `mncs-language` profile and
standard library. If the missing capability is semantic rather than a
platform boundary, record a pressure under `pressures/` and route its Commons
counterpart instead of hiding the gap behind a helper.

The adapter may:

- parse the TOML manifest and perform controlled file discovery;
- launch the current `mncs` executable with an explicit request;
- enforce an operating-system timeout and capture stdout/stderr;
- carry JSON/TOML across the current external CLI boundary; and
- preserve reproducible raw artifacts and provenance.

It may not generate property cases, evaluate assertions, aggregate native
verdicts, or silently reinterpret a returned MNCS value.

## Local validation

From this repository, with a built compiler in the sibling checkout:

```bash
export MNCS=/home/epi13/Documents/Projects/mncs-language/target/debug/mncs
export MNCS_LIBRARY_PATH="$(pwd)/native:/home/epi13/Documents/Projects/mncs-stdlib/library"

# One suite, natively.
"$MNCS" test tests/self_suite.mncs --format text

# The repository's obligations, natively (measure, coherence selection,
# identity-bound execution, digest, receipts, Store vault).
./bin/mncs-test-verify --repo . --format text

../mncs-language/target/release/mncs run-app native-applications/test-repository-execution-integration.json --grant-structured test_artifact --step-budget 128000000
../mncs-language/target/release/mncs run-app native-applications/test-execution-requests-integration.json --grant-structured test_artifact --step-budget 128000000
../mncs-language/target/release/mncs run-app native-applications/test-evidence-codec-integration.json --grant-structured test_artifact --step-budget 128000000

# Host transport/oracle checks.
python3 -m unittest discover -s tests -p 'test_*.py'
python3 -m pytest tests/test_verify.py -q
```

The `mncs` and library paths are intentionally explicit: the repository must
remain usable as an external consumer rather than depending on privileged
compiler internals. Legacy `discover`/`run` subcommands are
compatibility-only (`bin/mncs-test-compat`); the canonical entrypoints are
`mncs test`, the `bin/mncs-test-*` native adapters, and
`bin/mncs-test-verify`.
