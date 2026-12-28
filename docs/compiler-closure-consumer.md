# Compiler resolution in measured coherence

The native measured-coherence application accepts an optional
`compiler_pair` array on each single-source native Test measurement.
Omit it or send an empty array for the legacy measurement. For a pair,
supply one record with these fields.

* `current` and `prior` are projections of the respective verified
  inventory's `resolution_closure`. Copy only `schema_version`, `complete`,
  `closure_digest` and `compile_configuration`. Omit the pair when a
  producer cannot supply those fields.
* `evidence_id` must identify the prior receipt. Never copy the current
  inventory into the prior slot to backfill an old receipt.
* `verified` is the measuring authority's assertion that both inventories
  were verified, belong to this obligation and were obtained from trusted
  producers for the corresponding snapshots. It is not inferred from JSON.
* `non_source_inputs_bound` asserts that the other semantic identity
  fields independently cover manifests, selection, runtime settings,
  verifier and non-source inputs. Leave it false if the only coverage
  for those inputs is in the host superset.

Both closures must be complete and use `mncs.compiler.resolution-closure/1`
with two lowercase SHA-256 digests each. The adapter preserves all 128
hex digits in source-then-configuration order. A mismatch withholds the
receipt before the repository-identity check. Equal keys still require
the normal coherence checks. Unsupported, incomplete, untrusted and
misbound pairs use the original host measurement. Missing required fields
and out-of-bounds wire values can reject the request during decoding.

This adapter consumes measured evidence. It cannot authenticate a caller,
fetch an inventory, or establish provenance by itself. Continue producing
the host measurement until the Environment transport supplies verified
pairs for the corresponding receipts.

## Replay the nine decision cases

From the Test root with sibling Stdlib and Commons checkouts, run

```sh
mncs-gen10 run-app native-applications/test-measured-coherence.json \
  --grant-structured test_artifact --step-budget 16000000 -- \
  tests/fixtures/compiler-closure-pairs.json closure-report.json
```

Only `unchanged` should be current. The settings and transitive-source
mutations withhold stale receipts. The other six cases fall back to
different host measurements and queue for execution. The fixture contains
a captured self-suite digest and controlled mutations for decision tests.
Its trust fields are synthetic inputs, never production evidence.
