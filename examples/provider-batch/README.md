# Provider batch receipts

Provider requests need compiler-issued test, declaration, callable, and
signature identities plus the artifact identity returned by the retained MNCS
session. Those values are produced by the compiler and runtime for each
execution, so static request JSON cannot establish a valid batch.

The maintained end-to-end construction is in
`tests/provider_projection.mncs`: it reads artifact-bound callable
metadata from the admitted backend table in Gen 10 test artifacts, executes selected identities
from separate modules, and passes the metadata and runtime receipts through
the bounded provider request contract. A later-added TestCase is visible
without regenerating provider source. The provider rejects missing, stale,
or foreign artifact receipts.

Run the native check from the repository root with Gen 10.

```bash
../mncs-language/target/release/mncs run-app native-applications/test-provider-projection.json --grant-process compiler=../mncs-language/target/release/mncs --grant-structured results --grant-fs samples=tests/fixtures/provider-work --step-budget 8000000 -- ../mncs-language/target/release/mncs
```

The controller obtains exact test identities from live inventories. It checks
the provider's result and check receipts, then changes one artifact identity
and requires the provider's unsupported verdict. An independently stale
descriptor must also fail interface admission. The filesystem grant is
limited to the directory used for the late test declaration.
