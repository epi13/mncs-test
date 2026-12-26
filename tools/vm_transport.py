"""Canonical VM transport for the existing native TestResult/suite authority.

Selection is explicit; an unavailable, stale or unsupported VM lane never
falls back to another compiler/runtime. Stage-0 stays an independent lane.
"""
from __future__ import annotations
import importlib.util
import json
import time
from pathlib import Path


def compiler_provider(checkout):
    path = Path(checkout).resolve() / 'tools/vm_provider.py'
    spec = importlib.util.spec_from_file_location('mncs_selected_compiler_provider', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(*, checkout, executable, source, libraries, cache, timeout):
    provider_module = compiler_provider(checkout)
    provider = provider_module.CompilerProvider(Path(checkout), executable=Path(executable) if executable else None, timeout=timeout)
    request = {'schema_version':'mncs.compiler-vm-request/1', 'source':str(Path(source).resolve()),
               'logical_name':Path(source).name, 'libraries':[str(Path(p).resolve()) for p in libraries], 'include_tests':True}
    product = provider.emit(request, Path(cache))
    evidence = json.loads((Path(product['cache']) / product['evidence']['address']).read_text())
    inventory = evidence['test_inventory']
    if not isinstance(inventory, dict):
        raise RuntimeError('canonical compiler omitted first-class test inventory')
    return product, evidence, inventory


class VmTestSession:
    def __init__(self, *, vm_checkout, vm_executable, product, timeout, adapter_error):
        path = Path(vm_checkout).resolve() / 'python/mncs_vm_client/__init__.py'
        spec = importlib.util.spec_from_file_location('test_selected_vm_transport', path)
        client = importlib.util.module_from_spec(spec); spec.loader.exec_module(client)
        Session = client.Session
        self.runtime = Session(Path(vm_executable), Path(product['cache']) / product['artifact']['address'], timeout=timeout, build_receipt=product['build_receipt'])
        self.product = product
        self.adapter_error = adapter_error
        self.timings = []

    def info(self):
        return {'artifact_identity':self.runtime.info['artifact_id'], 'artifact_sha256':self.runtime.artifact_sha256,
                'runtime':self.runtime.runtime, 'producer':self.product['producer']}

    def call_batch(self, requests, *, documents, suite=False):
        started = time.perf_counter()
        results = []
        try:
            for index, raw in enumerate(requests):
                if raw.get("grants"):
                    raise RuntimeError("canonical Test VM lane has no host-grant bindings")
                # MNCS emits both requests together. The VM independently checks
                # first-class references. Suite folds use a named target.
                request = documents[index]
                ref = None if suite else raw["callable_reference"]
                result = self.runtime.call(request, callable_reference=ref)
                result['execution']['vm_record'] = result['record']
                result['execution']['execution_provenance'] = result['execution_provenance']
                result['execution']['reused_session'] = self.runtime.count > 1
                results.append(result['execution'])
        except (OSError, KeyError, ValueError, RuntimeError) as error:
            raise self.adapter_error(str(error)) from error
        self.timings.append({'phase':'canonical_vm_batch', 'calls':len(requests), 'wall_time_ms':round((time.perf_counter()-started)*1000,3)})
        return results

    def close(self):
        self.runtime.close()
