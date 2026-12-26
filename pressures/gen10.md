# Gen 10 runner handoff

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

## Remaining host work

* Compiler discovery and sealing are exposed through Compiler's
  `tools/gen9_discovery.py` and `tools/gen9.py`. Test uses an independent
  sealed MNCS planner, then transports the original declarations into the
  compiler and verifies each invoked VM reference. Removing this bridge
  requires a typed compiler service for snapshot, build and admission,
  or equivalent native artifact access. Keep the original source hashes,
  declaration offsets, signatures and VM artifact identities.
* The existing Gen 9 runner uses a VM session and publishes full receipts.
  The Stdlib process observation carries at most 1024 bytes per stream.
  Even a single native result exceeds that limit. An artifact or streaming
  interface must retain the complete response, including budget exhaustion.
  See [P-001](MNCS-TEST-P-001.json) and [P-006](MNCS-TEST-P-006.json).
* The Python compatibility runner still handles manifest discovery,
  process isolation, artifact I/O and legacy evidence. The family verifier
  also uses Python for checkout measurement and Store access. Shell
  launchers bind fixed capability grants. Preserve integration checks
  for those interfaces until their replacements run end to end.

The family verifier runs four native obligations. Its remaining external
application-build obligation uses `python3 tools/test_application_build_vm.py`
and must be checked separately. A pass there does not change the verifier's
INCOMPLETE summary.
