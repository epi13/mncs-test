# mncs-test execution contract (Gen-10 Pure MNCS)

`mncs-test` is an independent pure-MNCS family consumer. All maintained implementation,
launcher routing, verification, and test suites live in pure MNCS under `native/mncs/test/`,
`tests/`, `native-applications/`, and `bin/mncs-test*` (`mncs.launcher/1` and `run-structured`
descriptors). Zero maintained host-language source files remain.

## Local validation

From this repository, with a built `mncs-gen10` compiler/runtime:

```bash
export MNCS_LIBRARY_PATH="$(pwd)/native:/home/epi13/Documents/Projects/mncs-stdlib/library"

# Run a native suite directly:
mncs-gen10 test tests/self_suite.mncs --format text

# Or via the native launcher:
./bin/mncs-test tests/self_suite.mncs --format text
```

See `docs/native-bootstrap.md` and `evidence/gen10-native-test-convergence-20261227.json`
for full Gen-10 standalone bootstrap, 4-surface heterogeneous qualification receipts
(Fedora, Alpine musl, FreeBSD, Raspberry Pi Zero 2 W ARM64), historical functionality
coverage, and tracked external blockers.
