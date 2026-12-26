# Family verification checks

The repository owns the check identities, contract identities and selected
tests in `family-verification-checks-v1.json`. The native generator asks the
compiler for a declaration inventory and updates only the selector bindings.
It excludes helpers, ranks tests by declaration identity and hashes the
compact UTF-8 JSON array of subject identity, subject fingerprint and ordered
test identities using the standard MNCS SHA-256 implementation.

## Check the repository

Run from the Test root. The command prints the digest on success. A stale
binding exits 1. Invalid selectors and unavailable inventory fail closed.

```bash
../mncs-language/target/release/mncs run-app native-applications/test-family-generation.json \
  --grant-process compiler=../mncs-language/target/release/mncs \
  --grant-read-page manifest=mncs-test.toml \
  --grant-structured artifacts \
  --step-budget 8000000 \
  -- ../mncs-language/target/release/mncs native:../mncs-stdlib/library family-verification-checks-v1.json \
  --check
```

## Refresh the selectors

Replace the final `--check` argument with `family-verification-checks-v1.json`
to refresh in place, or give a distinct relative path to preview the output.
The structured writer publishes compact JSON. Checking compares the decoded
bindings, so whitespace and object key order do not affect the verdict.

The positional arguments after `--` are the granted compiler path, its
colon-separated library path, the input checks, and the output or `--check`.
For a manifest outside the working directory, supply its directory as a
fifth argument and update the manifest read grant. The generator reads a
single top-level quoted `source` path from the repository's manifest format.
Escaped paths are unsupported. Its bounds are a 4096-byte manifest, 256
callables, 64 checks and 64 selected identities per check. The generator
accepts the mncs-test behavioral check shape and refuses unsupported
fields or runners before writing.

The native fixture in `tests/family_generation.mncs` exercises the same
entry function with a helper and two tests in reverse declaration order.
It checks initial generation, current and stale bindings, rejection of a
missing test and preservation of the previous output after refusal.
