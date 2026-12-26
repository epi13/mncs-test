# Explicit canonical VM lane

`bin/mncs-test vm` / `canonical-vm-tests/1` composes an exact selected compiler
producer and VM runtime. The existing `mncs test` entry remains the independent
Stage-0 reference lane. The VM transport is an explicit packaging adapter; native
MNCS TestResult and suite-fold policy remain authoritative.

```sh
bin/mncs-test vm --manifest mncs-test.toml --library /selected/stdlib/library \
  --compiler-checkout /selected/mncs-compiler \
  --compiler-executable /selected/mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe \
  --vm-checkout /selected/mncs-vm --vm-executable /selected/mncs-vm/target/debug/mncs-vm \
  --vm-cache /explicit/shared/artifact/cache
```

Environment supplies those exact executable/checkouts through provider-owned
invocation descriptors. It binds `MNCS` to the selected Stage-0 executable for
reference provenance, while `MNCS_COMPILER_PROBE` and `MNCS_VM_BIN` identify the
artifact producer and executor independently. Canonical VM runs require that
Stage-0 reference binding (or an explicit `--mncs` path); they never discover a
replacement through ambient `PATH`. No unavailable or stale VM composition
falls back to Language/research bytecode. This lane supports compiler-owned first-class test
inventory and its existing selection/folding contracts; legacy explicit suites,
host grants and unsupported compilation refuse. Use an explicit reference or
target lane for those workloads.

The producer seals first-class callable/signature/declaration/test-case identities
in the artifact. VM validates Test references before dispatch. Structured results
retain compiler producer/build receipt, frozen artifact, exact runtime bytes,
request budget, measured record and execution provenance. Test transport does not
turn VM execution completion into an assertion PASS.

The real self-suite yields six passes and one declared skip on VM and the
independent selected Language reference. Native returned values and statuses
agree. The older compatibility envelope represents a skipped row as
`status: skipped, verdict: PASS`, with native `SKIP` retained; Language's direct
runner exposes row `SKIP`. This pre-existing envelope distinction is not a
semantic disagreement, and the skipped row is not counted as passed.

Research artifact generation remains only on explicitly selected reference,
compatibility or target-specific paths. `migrate.rs` is not used. See
`tests/vm_session.mncs` and the Environment family proof for identity
refusals, bounded calls and retained execution.

## Retained session regression

Run this Project entry from the root with the release VM and the independent
compiler probe built in the sibling checkouts.

```sh
../mncs-language/target/release/mncs run-app native-applications/test-vm-session.json --grant-process compiler=../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe --grant-process vm=../mncs-vm/target/release/mncs-vm --grant-structured artifacts --step-budget 8000000 -- ../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe ../mncs-vm/target/release/mncs-vm
```

The test compiles a single assertion fixture that fits the structured capture
limits. It checks the declaration against the callable binding, publishes the
compiler artifact and sends three requests to one VM process. A forged signature
must be rejected between two successful calls. Both replies must report the
original callable and agree byte for byte except for their single-digit request
IDs. The test checks the returned verdict separately from VM completion.
The published file is `.mncs/retained-artifact.json`. The application build
provider and the compatibility runner have separate integration coverage.

## Application build and retained execution

The application-build entry in [.mncs/project-state.json](../.mncs/project-state.json)
runs [application_build_vm.mncs](../tests/application_build_vm.mncs) from the Test
root with Language 649a768 or newer. It grants read access to the root source
and the native Test library, plus process access to the sibling Compiler
Stage-0 probe and release VM. It uses the compiler's application-build/4
protocol directly. This regression covers the provider protocol independently
of the compatibility runner.

The test checks the verified entry and interface, publishes the artifact,
then feeds two calls to a single VM session. Both replies must have the
expected request ID, artifact identity, return status, PASS variant and
suite counts. The test publishes the compiler response and a versioned
summary under `.mncs/` and emits an admission containing the summary
digest. The two files are `native-application-build.json` and
`native-application-build-vm-result.json`. The old Python test's environment
output directory and debug VM defaults no longer apply.

The verifier only launches this exact command for its own repository when
execution budget remains. Other repositories cannot supply commands to run.
The MNCS coherence policy must admit the new evidence before the verifier
reports an executed verdict. Previous files alone cannot satisfy the check.
