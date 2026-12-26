#!/usr/bin/env python3
"""Provider-owned family verification: `mncs-test-verify`.

One repository's verification obligations, evaluated the native way::

    obligation inventory
            |
    host measures the world (git, digests, compiler inventory; no execution)
            |
    native coherence policy decides current / queued / deferred / excluded
            |
    queued native suites execute through `mncs test` (identity-bound)
            |
    native digest renders each outcome; receipts bind world -> verdict
            |
    Store admits the receipts; the agent gets one compact report

Soundness rules (never violated to look fast):

* The native coherence module owns every reuse decision; this file only
  measures and transports. It never reuses a result the native policy did
  not call current.
* Evidence may be reused across repository revisions only when a
  trusted semantic closure proves every relevant input unchanged;
  untrusted or differing closures fall back to revision binding.
* Anything unmeasurable (missing toolchain, missing git, invalid suite,
  oversized dependency closure, unknown vocabulary) is UNKNOWN, never
  queued blindly and never green.
* Only ``native_first_class_test`` obligations with an explicit runnable
  binding (exactly one source) execute. Every other queued obligation is
  reported with its reason and left unexecuted.
* A reused FAIL stays a FAIL (current knowledge), and a changed test
  selection always re-executes even when the bound world matches.
* Receipts are content-addressed and written atomically; concurrent runs
  can duplicate work but can never corrupt a receipt or the Store.

This module imports nothing from ``mncs_test`` (the frozen
explicit-compatibility oracle). The native-first transports it needs live
in ``mncs_test_native``.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mncs_test_native import NativeTransportError, run_native_app  # noqa: E402

VERIFY_VERSION = "mncs-test-verify/0.3.0"

OBLIGATION_INVENTORY_SCHEMA = "mncs-family.verification-obligation-inventory/v1"
COHERENCE_REQUEST_SCHEMA = "mncs.test-verification-coherence-request/1"
COHERENCE_RESULT_SCHEMA = "mncs.test-verification-coherence/1"
COHERENCE_DESCRIPTOR_V2 = "test-verification-coherence-v2.json"
COHERENCE_REQUEST_SCHEMA_V2 = "mncs.test-verification-coherence-request/2"
RECALL_DESCRIPTOR = "test-verification-recall.json"
RECALL_REQUEST_SCHEMA = "mncs.test-verification-recall-request/1"
RECALL_RESULT_SCHEMA = "mncs.test-verification-recall/1"
SELECTION_DESCRIPTOR = "test-verification-selection.json"
SELECTION_REQUEST_SCHEMA = "mncs.test-verification-selection-request/1"
SELECTION_RESULT_SCHEMA = "mncs.test-verification-selection/1"
RECEIPT_SCHEMA = "mncs.test-receipt/1"
REPORT_SCHEMA = "mncs.test-verify-report/1"
STORE_RECEIPT_SCHEMA = b"mncs.test-receipt/1"
EVIDENCE_ENVELOPE_SCHEMA = "mncs.test-evidence/1"
MAX_HISTORY_SCAN = 64
MAX_RECALL_BATCH_CANDIDATES = 256
MAX_SELECTION_BATCH_SCANS = 32
MAX_SELECTION_BATCH_IDENTITY_WORK = 128 * 1024

MAX_OBLIGATIONS = 32
MAX_IDENTITIES = 64
MAX_IDENTITY_BYTES = 1024
MAX_FINGERPRINT_BYTES = 128
MAX_PATTERNS = 8
MAX_DEP_FILES = 512
MAX_DEP_BYTES = 8 * 1024 * 1024
MAX_CLOSURE_FILES = 8192
MAX_CLOSURE_BYTES = 64 * 1024 * 1024
# Closure fileset rule: only MNCS sources plus the repository's own
# verification manifests contribute. Grounded in toolchain behavior:
# module resolution reads `{dotted}.mncs` candidates only, and
# `mncs test` executes bodies with zero grants, so non-source files
# provably cannot influence compilation or execution. Non-source
# invalidation dependencies stay bound separately through
# invalidation_identity. Bump the tag if the rule ever changes; the
# tag travels as its own bound field so old closures never match new.
CLOSURE_FILESET = "mncs+manifests/1"
# Closure-pruned directory names (any depth): version-control metadata,
# derived bytecode, and verification's own volatile outputs. None of
# these are compilation inputs; hashing them would make the closure
# self-invalidating (receipts, caches) or revision-bound (.git).
CLOSURE_PRUNE_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".jj",
        "__pycache__",
        "test-receipts",
        "test-artifacts",
        "test-store",
    }
)
MAX_STATUS_BYTES = 65536
MAX_DIAGNOSTIC_TEXT = 2048
MAX_STDERR_TEXT = 4096
STORE_CAS_RETRIES = 3
ARTIFACT_KEEP = 20

NATIVE_KIND = "native_first_class_test"

LIFECYCLES = ("permanent", "transitional", "scheduled", "reference_only", "retired")
EXECUTOR_KINDS = (
    "native_first_class_test",
    "compile_experiment",
    "diagnostic_test",
    "backend_check",
    "differential_oracle",
    "migration_parity",
    "external_integration",
)
EVIDENCE_VERDICTS = ("PASS", "FAIL", "UNKNOWN")


class VerifyError(ValueError):
    """Raised for unusable verify inputs (fail closed)."""


def canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bound_text(value: object, label: str, limit: int, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not value and not allow_empty):
        raise VerifyError(f"verify requires a non-empty {label}")
    if len(value.encode("utf-8")) > limit:
        raise VerifyError(f"verify bound exceeded: {label} over {limit} bytes")
    return value


# ---------------------------------------------------------------------------
# Toolchain and repository measurement.
# ---------------------------------------------------------------------------


def find_mncs(explicit: str | None, repo: Path) -> str:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    for variable in ("MNCS", "MNCS_BINARY"):
        value = os.environ.get(variable)
        if value:
            candidates.append(value)
    sibling = repo.parent / "mncs-language"
    candidates.append(str(sibling / "target" / "debug" / "mncs"))
    candidates.append(str(sibling / "target" / "release" / "mncs"))
    located = shutil.which("mncs")
    if located:
        candidates.append(located)
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    raise VerifyError(
        "no executable mncs toolchain found (set MNCS or pass --mncs)"
    )


def toolchain_identity(mncs: str) -> tuple[str, str]:
    """Identify the toolchain binary as version + content digest.

    The digest is recomputed on every run (~0.5s for a 231MB binary):
    a cached identity would be an unprotected trust assumption, and a
    poisoned or stale cache entry would silently reuse evidence across
    a toolchain change. No state, no trust.
    """
    binary = Path(mncs)
    try:
        binary.stat()
    except OSError as error:
        raise VerifyError(f"toolchain is unavailable: {error}") from error
    try:
        completed = subprocess.run(
            [str(binary), "--version"], capture_output=True, text=True, check=False, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise VerifyError(f"toolchain version probe failed: {error}") from error
    version = (completed.stdout.strip() or completed.stderr.strip() or "mncs-unknown")[:128]
    digest = hashlib.sha256()
    try:
        with binary.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
    except OSError as error:
        raise VerifyError(f"toolchain digest failed: {error}") from error
    return sha256_hex(f"{version}\n{digest.hexdigest()}".encode()), version


def git_head(repo: Path) -> str:
    try:
        head = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True, text=True, check=False, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise VerifyError(f"git revision measurement failed: {error}") from error
    if head.returncode != 0 or not head.stdout.strip():
        raise VerifyError("repository is not a git checkout (revision unmeasurable)")
    return head.stdout.strip()


def git_status_lines(repo: Path) -> list[str]:
    try:
        status = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain=v1", "--untracked-files=normal"],
            capture_output=True, text=True, check=False, timeout=60,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise VerifyError(f"git status measurement failed: {error}") from error
    if status.returncode != 0:
        raise VerifyError("git status measurement failed")
    return status.stdout.splitlines()


def verifier_key() -> str:
    """Digest the verifier's own implementation (tools + native + descriptors).

    The verifier is trust base: any change to the measurement, transport,
    policy-invocation, or digest implementation must invalidate prior
    receipts, even when the target worktree is untouched.
    """
    root = Path(__file__).resolve().parents[1]
    members = [
        "tools/mncs_test_verify.py",
        "native/mncs/test/digest_transport.mncs",
        "native-applications/test-digest-project.json",
        "tools/mncs_test_native.py",
        "native/mncs/test/digest.mncs",
        "native/mncs/test/verification_coherence.mncs",
        "native/mncs/test/verification_coherence_v2.mncs",
        "native/mncs/test/verification_recall_v1.mncs",
        "native/mncs/test/verification_selection_v1.mncs",
        "native/mncs/test/selection_pages.mncs",
        "native-applications/test-digest.json",
        "native-applications/test-verification-coherence.json",
        "native-applications/test-verification-coherence-v2.json",
        "native-applications/test-verification-recall.json",
        "native-applications/test-verification-selection.json",
        "native-applications/test-selection-batches.json",
    ]
    digest = hashlib.sha256(VERIFY_VERSION.encode())
    for member in members:
        try:
            digest.update(f"\n{member}\n".encode())
            digest.update((root / member).read_bytes())
        except OSError as error:
            raise VerifyError(f"verifier implementation is unreadable: {member}") from error
    return digest.hexdigest()


def _status_paths(line: str) -> list[str]:
    body = line[3:] if len(line) > 3 else ""
    if " -> " in body:
        return [part.strip().strip('"') for part in body.split(" -> ")]
    return [body.strip().strip('"')]


def _collect_outside_files(root: Path, raw: str) -> list[tuple[str, Path, str]]:
    """Collect (logical path, physical file, kind) under an outside root.

    Symlinks are followed and attributed to their logical path, so a
    symlinked library root contributes its content instead of a silent
    gap. Directory identity is guarded by (device, inode): a symlink
    cycle revisits an identity and is skipped rather than looping.
    Dangling or exotic links fail closed.
    """
    found: list[tuple[str, Path, str]] = []
    seen: set[tuple[int, int]] = set()
    stack: list[tuple[Path, str]] = [(root, "")]
    while stack:
        current, rel = stack.pop()
        try:
            identity = current.stat()
        except OSError as error:
            raise VerifyError(f"outside library root is unreadable: {raw}") from error
        key = (identity.st_dev, identity.st_ino)
        if key in seen:
            continue
        seen.add(key)
        try:
            children = sorted(current.iterdir(), key=lambda p: p.name)
        except OSError as error:
            raise VerifyError(f"outside library root is unreadable: {raw}") from error
        for child in children:
            child_rel = f"{rel}/{child.name}" if rel else child.name
            if child.is_symlink():
                target = child.resolve()
                if target.is_dir():
                    stack.append((target, child_rel))
                elif target.is_file():
                    found.append((child_rel, target, "link"))
                else:
                    raise VerifyError(
                        f"outside library root has an unresolvable link: {raw}"
                    )
            elif child.is_dir():
                stack.append((child, child_rel))
            elif child.is_file():
                found.append((child_rel, child, "file"))
    return found


def repository_fingerprint(
    repo: Path,
    inventory_relpath: str,
    outside_roots: list[str],
    stats: dict,
    *,
    mncs: str,
) -> tuple[str, str]:
    """Measure (revision, fingerprint) with irrelevant-change tolerance.

    The fingerprint binds the revision, the status of every file that can
    influence a native run (MNCS sources anywhere in the repo plus the
    verification manifests), the verifier implementation, the content
    of library roots outside the repo, the ambient stdlib-root
    authority, and the ambient stdlib bundle. Documentation, scripts,
    and other non-source worktree changes provably cannot affect
    module resolution or suite semantics (resolution reads `.mncs`
    candidates only; test bodies run with zero grants), so they
    preserve reuse. Anything else fails closed to unmeasurable.
    """
    revision = git_head(repo)
    stats["subprocesses"] += 1
    lines = git_status_lines(repo)
    stats["subprocesses"] += 1
    watched = {".mncs/project.json", inventory_relpath}
    kept = sorted(
        line
        for line in lines
        if any(path.endswith(".mncs") or path in watched for path in _status_paths(line))
    )
    filtered = "\n".join(kept)
    if len(filtered.encode("utf-8")) > MAX_STATUS_BYTES:
        raise VerifyError("relevant git status exceeds the measurement bound")
    stdlib_marker, stdlib_extra = stdlib_root_authority(mncs)
    all_outside = sorted(set(outside_roots))
    if stdlib_extra is not None and str(stdlib_extra) not in all_outside:
        all_outside.append(str(stdlib_extra))
    outside_bits: list[str] = []
    byte_count = 0
    seen_roots: set[str] = set()
    for raw in all_outside:
        try:
            root = Path(raw).resolve()
        except OSError:
            outside_bits.append(f"missing:{raw}")
            continue
        if not root.is_dir():
            outside_bits.append(f"missing:{raw}")
            continue
        if str(root) in seen_roots:
            continue
        seen_roots.add(str(root))
        entries: list[str] = []
        for relpath, physical, kind in _collect_outside_files(root, raw):
            try:
                content = physical.read_bytes()
            except OSError as error:
                raise VerifyError(f"outside library root is unreadable: {raw}") from error
            byte_count += len(content)
            if byte_count > MAX_DEP_BYTES:
                raise VerifyError("outside library roots exceed the measurement bound")
            entries.append(f"{kind}:{relpath}={sha256_hex(content)}")
        outside_bits.append(f"root:{raw}\n" + "\n".join(sorted(entries)))
    fingerprint = sha256_hex(
        "\n".join(
            [
                revision,
                filtered,
                verifier_key(),
                stdlib_bundle_digest(),
                stdlib_marker,
                *outside_bits,
            ]
        ).encode()
    )
    return revision, fingerprint


def stdlib_root_authority(mncs: str) -> tuple[str, Path | None]:
    """Measure the ambient stdlib-root resolution authority.

    Beyond explicit library roots, the toolchain consults a default
    stdlib root: MNCS_STDLIB_ROOT names one explicitly, a set-but-empty
    value disables discovery, and an unset variable falls back to the
    mncs-stdlib sibling of the language checkout backing the binary
    (`<exe-dir>/../../mncs-stdlib/library`). Returns a head marker plus
    the extra root to measure, or None when discovery yields nothing.
    """
    override = os.environ.get("MNCS_STDLIB_ROOT")
    if override is not None:
        if not override.strip():
            return "stdlib-root:disabled", None
        return f"stdlib-root:pinned:{override}", Path(override) / "library"
    binary = Path(mncs)
    if not binary.is_absolute():
        located = shutil.which(mncs)
        binary = Path(located) if located else Path.cwd() / binary
    try:
        sibling = binary.resolve().parents[3] / "mncs-stdlib" / "library"
    except IndexError:
        return "stdlib-root:absent", None
    if sibling.is_dir():
        return f"stdlib-root:sibling:{sibling}", sibling
    return "stdlib-root:absent", None


def stdlib_bundle_digest() -> str:
    """Digest the ambient stdlib bundle (or record its absence).

    The toolchain admits MNCS_STDLIB_BUNDLE as an alternate stdlib source
    alongside explicit library roots. A set-then-unset (or changed) bundle
    must invalidate evidence exactly like a changed library file; an
    always-unset bundle digests to a stable constant.
    """
    raw = os.environ.get("MNCS_STDLIB_BUNDLE", "").strip()
    if not raw:
        return "stdlib-bundle:unset"
    try:
        content = Path(raw).read_bytes()
    except OSError as error:
        raise VerifyError(f"stdlib bundle is unreadable: {error}") from error
    if len(content) > MAX_DEP_BYTES:
        raise VerifyError("stdlib bundle exceeds the measurement bound")
    return f"stdlib-bundle:sha256:{sha256_hex(content)}"


# ---------------------------------------------------------------------------
# Obligation inventory and dependency measurement.
# ---------------------------------------------------------------------------


def load_obligations(repo: Path) -> tuple[str, list[dict]]:
    manifest_path = repo / ".mncs" / "project.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise VerifyError(f"repository manifest is unavailable: {error}") from error
    if not isinstance(manifest, dict):
        raise VerifyError("repository manifest must be an object")
    repository = manifest.get("repository")
    if not isinstance(repository, str) or not repository:
        raise VerifyError("repository manifest names no repository")
    verification = manifest.get("verification")
    inventory_name = verification.get("obligation_inventory") if isinstance(verification, dict) else None
    if not isinstance(inventory_name, str) or not inventory_name:
        raise VerifyError("repository manifest names no obligation inventory")
    relative = Path(inventory_name)
    if relative.is_absolute() or ".." in relative.parts:
        raise VerifyError("obligation inventory path escapes the repository")
    try:
        inventory = json.loads((repo / relative).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise VerifyError(f"obligation inventory is unavailable: {error}") from error
    if not isinstance(inventory, dict):
        raise VerifyError("obligation inventory must be an object")
    if inventory.get("schema_version") != OBLIGATION_INVENTORY_SCHEMA:
        raise VerifyError("obligation inventory has an invalid schema version")
    if inventory.get("repository") != repository:
        raise VerifyError("obligation inventory names a different repository")
    obligations = inventory.get("obligations")
    if not isinstance(obligations, list) or not obligations:
        raise VerifyError("obligation inventory lists no obligations")
    for obligation in obligations:
        if not isinstance(obligation, dict) or not isinstance(obligation.get("identity"), str):
            raise VerifyError("obligation inventory entry must carry a string identity")
    return repository, obligations, inventory_name


def measure_invalidation(repo: Path, obligation: dict) -> str:
    """Digest the obligation's invalidation closure (bounded, content-based)."""
    dependencies = obligation.get("invalidation_dependencies", [])
    if not isinstance(dependencies, list):
        raise VerifyError("invalidation dependencies must be a list")
    entries: list[str] = []
    file_count = 0
    byte_count = 0
    for raw in dependencies:
        if not isinstance(raw, str) or not raw:
            raise VerifyError("invalidation dependency must be a non-empty path")
        relative = Path(raw)
        if relative.is_absolute() or ".." in relative.parts:
            entries.append(f"escape:{raw}")
            continue
        target = repo / relative
        if target.is_file():
            digest = _file_digest(target)
            byte_count += target.stat().st_size
            file_count += 1
            entries.append(f"file:{raw}={digest}")
        elif target.is_dir():
            for path in sorted(target.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                name = path.relative_to(repo).as_posix()
                entries.append(f"file:{name}={_file_digest(path)}")
                byte_count += path.stat().st_size
                file_count += 1
                if file_count > MAX_DEP_FILES or byte_count > MAX_DEP_BYTES:
                    raise VerifyError("invalidation closure exceeds the measurement bound")
        else:
            entries.append(f"missing:{raw}")
        if file_count > MAX_DEP_FILES or byte_count > MAX_DEP_BYTES:
            raise VerifyError("invalidation closure exceeds the measurement bound")
    return sha256_hex("\n".join(entries).encode())


def measure_closure(
    libraries: list[str],
    stats: dict,
    *,
    mncs: str,
    repo: Path,
    inventory_relpath: str,
) -> tuple[str, bool]:
    """Measure the obligation's semantic source closure (superset, bounded).

    The closure digests every file a native execution of the obligation
    can read: every MNCS source under each library root (declared
    roots, the repository, the runner's native root, the ambient
    stdlib root), the repository's own verification manifests, the
    verifier implementation, and the ambient stdlib bundle. It is a
    deliberate superset, not a compiler-resolved dependency set:
    anything the compiler could consult is covered, so equal closures
    prove no relevant input changed. Toolchain, inventory, subject,
    definition, executor, and invalidation identities travel as
    separate fields and are compared separately by native policy.

    The MNCS-only fileset is grounded in toolchain behavior, not
    guessed: module resolution reads `{dotted}.mncs` candidates only,
    and `mncs test` executes bodies with zero grants, so non-source
    files cannot influence compilation or execution. The fileset tag
    travels as its own bound field so a future rule change can never
    match an old closure.

    Symlinks are followed (a symlinked library root still contributes
    its content); symlink cycles, dangling links, missing roots, and
    unreadable files yield an untrusted closure rather than a silent
    gap. Version-control metadata, nested native-app caches, and
    verification's own volatile outputs are pruned from the walk.

    Any anomaly yields ("", False): native policy treats an untrusted
    closure as absent and falls back to the legacy revision-bound rule.
    Closure measurement never fails an obligation by itself.
    """
    try:
        manifests = {
            (repo / ".mncs" / "project.json").resolve(),
            (repo / inventory_relpath).resolve(),
        }
    except OSError:
        return "", False
    entries: list[str] = []
    file_count = 0
    byte_count = 0

    def hash_file(logical: Path, physical: Path, tag: str, kind: str) -> bool:
        nonlocal file_count, byte_count
        try:
            resolved = physical.resolve()
            if resolved.suffix != ".mncs" and resolved not in manifests:
                return True
            digest = hashlib.sha256()
            with physical.open("rb") as stream:
                for chunk in iter(lambda: stream.read(65536), b""):
                    digest.update(chunk)
            size = physical.stat().st_size
        except OSError:
            return False
        file_count += 1
        byte_count += size
        if file_count > MAX_CLOSURE_FILES or byte_count > MAX_CLOSURE_BYTES:
            return False
        entries.append(f"{tag}:{kind}:{logical.as_posix()}={digest.hexdigest()}")
        return True

    def walk(root: Path, real_root: Path, tag: str) -> bool:
        # The stack carries logical paths (symlink targets are descended
        # through the link), so entries stay stable when a root's target
        # moves; identity and cycle checks use resolved paths.
        stack = [root]
        visited = {real_root}
        while stack:
            current = stack.pop()
            try:
                children = sorted(current.iterdir(), key=lambda p: p.name)
            except OSError:
                return False
            for child in children:
                try:
                    if child.is_symlink():
                        target = child.resolve()
                        if target.is_dir():
                            if target in visited:
                                return False
                            visited.add(target)
                            stack.append(child)
                        elif target.is_file():
                            if not hash_file(child, target, tag, "link"):
                                return False
                        else:
                            return False
                        continue
                    if child.is_dir():
                        if child.name in CLOSURE_PRUNE_DIRS:
                            continue
                        if child.name == ".mncs" and current != root:
                            continue
                        stack.append(child)
                    elif child.is_file():
                        if not hash_file(child, child, tag, "file"):
                            return False
                    # Sockets, fifos, devices: not compilable inputs; ignore.
                except OSError:
                    return False
        return True

    try:
        stdlib_marker, stdlib_extra = stdlib_root_authority(mncs)
        head = [CLOSURE_FILESET, verifier_key(), stdlib_bundle_digest(), stdlib_marker]
    except VerifyError:
        return "", False
    roots = list(libraries)
    if stdlib_extra is not None:
        roots.append(str(stdlib_extra))
    seen: set[str] = set()
    for index, raw in enumerate(roots):
        try:
            real = Path(raw).resolve()
        except OSError:
            return "", False
        if not real.is_dir():
            return "", False
        if str(real) in seen:
            continue
        seen.add(str(real))
        if not walk(Path(raw), real, f"root{index}"):
            return "", False
    stats["closure_files"] = stats.get("closure_files", 0) + file_count
    stats["closure_bytes"] = stats.get("closure_bytes", 0) + byte_count
    return sha256_hex("\n".join([*head, *sorted(entries)]).encode()), True


def _file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Compiler-owned inventory measurement (no execution).
# ---------------------------------------------------------------------------


def obligation_libraries(obligation: dict, repo: Path, adapter_native: Path) -> list[str]:
    """Resolve the obligation's library roots plus the runner's native root."""
    executor = obligation.get("executor", {})
    declared = executor.get("library_paths", []) if isinstance(executor, dict) else []
    if not isinstance(declared, list):
        raise VerifyError("obligation library paths must be a list")
    roots: list[str] = []
    for raw in declared:
        if not isinstance(raw, str) or not raw:
            raise VerifyError("obligation library path must be a non-empty string")
        candidate = Path(raw)
        if candidate.is_absolute():
            resolved = candidate
        else:
            resolved = (repo.resolve() / candidate).resolve()
            if not resolved.is_dir() and ".." in candidate.parts:
                # Linked checkouts live below .worktrees, so a declared sibling
                # repository path such as ../mncs-stdlib/library must resolve
                # from the nearest ancestor where that directory exists.
                for ancestor in repo.resolve().parents[:2]:
                    ancestor_candidate = ancestor / candidate
                    if ancestor_candidate.is_dir():
                        resolved = ancestor_candidate.resolve()
                        break
        roots.append(str(resolved))
    roots.append(str(repo))
    roots.append(str(adapter_native))
    return roots


def inventory_environment(base: dict[str, str], libraries: list[str]) -> dict[str, str]:
    environment = dict(base)
    environment["MNCS_LIBRARY_PATH"] = ":".join(libraries)
    return environment


def measure_inventory(
    mncs: str,
    repo: Path,
    source: str,
    libraries: list[str],
    base_environment: dict[str, str],
    timeout_seconds: float,
) -> dict:
    """Run `mncs test-inventory` and return the validated compiler report."""
    relative = Path(source)
    if relative.is_absolute() or ".." in relative.parts:
        raise VerifyError("obligation source path escapes the repository")
    if not (repo / relative).is_file():
        raise VerifyError(f"obligation source is missing: {source}")
    try:
        completed = subprocess.run(
            [mncs, "test-inventory", str(relative)],
            cwd=str(repo),
            env=inventory_environment(base_environment, libraries),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise VerifyError(f"compiler inventory failed: {error}") from error
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError:
        detail = (completed.stderr.strip() or completed.stdout.strip())[:MAX_STDERR_TEXT]
        raise VerifyError(f"compiler inventory returned no report: {detail}") from None
    if not isinstance(report, dict) or not report.get("valid", False):
        diagnostics = report.get("diagnostics", []) if isinstance(report, dict) else []
        notes: list[str] = []
        if isinstance(diagnostics, list):
            for diagnostic in diagnostics[:4]:
                if isinstance(diagnostic, dict):
                    notes.append(
                        f"{diagnostic.get('code')}:{diagnostic.get('stage')}:"
                        f"{str(diagnostic.get('message', ''))[:160]}"
                    )
        raise VerifyError(
            "compiler inventory is invalid for "
            f"{source} ({'; '.join(notes) if notes else 'no diagnostics'})"
        )
    inventory = report.get("inventory")
    if not isinstance(inventory, dict):
        raise VerifyError("compiler inventory report carries no inventory")
    return report


# ---------------------------------------------------------------------------
# Receipts: content-addressed, atomically written, self-verifying.
# ---------------------------------------------------------------------------


def receipt_path(receipts_dir: Path, identity: str) -> Path:
    return receipts_dir / f"{sha256_hex(identity.encode())[:32]}.json"


def receipt_core(receipt: dict) -> dict:
    """The timeless evidence core: everything the evidence_id covers.

    Run-anchored fields (timestamps, artifact directories, transitions,
    producer labels) live only in the file receipt. The Store vaults the
    core, so identical evidence re-admits as DUPLICATE instead of
    conflicting.
    """
    return {
        "schema": RECEIPT_SCHEMA,
        "obligation_identity": receipt.get("obligation_identity"),
        "verdict": receipt.get("verdict"),
        "bound": receipt.get("bound"),
        "verifier_identity": receipt.get("verifier_identity"),
        "selected_test_identities": receipt.get("selected_test_identities"),
        "digest": receipt.get("digest"),
        "result_sha256": receipt.get("result_sha256"),
    }


def evidence_id_for(core: dict) -> str:
    return sha256_hex(canonical_json(core))


def obligation_scope(identity: str) -> bytes:
    """Store identity prefix scoping one obligation's evidence history."""
    return f"{sha256_hex(identity.encode())[:16]}:".encode()


def evidence_envelope(receipt: dict, previous_evidence_id: str | None) -> bytes:
    """Pack the vault payload: timeless core plus authority lineage.

    The evidence_id still hashes the core alone, so file receipts and
    vault objects name evidence identically; lineage and producer ride
    alongside for head resolution and freshness checks.
    """
    return canonical_json(
        {
            "schema_version": EVIDENCE_ENVELOPE_SCHEMA,
            "core": receipt_core(receipt),
            "previous_evidence_id": previous_evidence_id,
            "producer": receipt.get("producer"),
        }
    )


def parse_evidence_envelope(
    payload: bytes, obligation_identity: str, evidence_id: str
) -> dict | None:
    """Validate one vault object into a receipt-shaped evidence dict.

    Returns None for anything malformed or mis-bound: callers treat
    that as unavailable authority, never as reusable evidence.
    """
    try:
        envelope = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(envelope, dict):
        return None
    if envelope.get("schema_version") != EVIDENCE_ENVELOPE_SCHEMA:
        return None
    core = envelope.get("core")
    if not isinstance(core, dict):
        return None
    if core.get("obligation_identity") != obligation_identity:
        return None
    if core.get("verdict") not in EVIDENCE_VERDICTS:
        return None
    if not isinstance(core.get("bound"), dict) or not isinstance(core.get("digest"), dict):
        return None
    if not isinstance(core.get("verifier_identity"), str):
        return None
    if not isinstance(core.get("selected_test_identities"), list):
        return None
    if not isinstance(core.get("result_sha256"), str):
        return None
    if evidence_id_for(core) != evidence_id:
        return None
    previous = envelope.get("previous_evidence_id")
    if previous is not None and not isinstance(previous, str):
        return None
    return {
        "schema_version": RECEIPT_SCHEMA,
        "obligation_identity": obligation_identity,
        "verdict": core["verdict"],
        "bound": core["bound"],
        "verifier_identity": core.get("verifier_identity"),
        "selected_test_identities": core.get("selected_test_identities"),
        "digest": core.get("digest"),
        "result_sha256": core.get("result_sha256"),
        "evidence_id": evidence_id,
        "previous_evidence_id": previous,
        "producer": envelope.get("producer"),
    }


def read_receipt(receipts_dir: Path, identity: str) -> dict | None:
    """Read one receipt; corrupt or foreign receipts are ignored (re-execute)."""
    path = receipt_path(receipts_dir, identity)
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(receipt, dict):
        return None
    if receipt.get("schema_version") != RECEIPT_SCHEMA:
        return None
    if receipt.get("obligation_identity") != identity:
        return None
    if receipt.get("verdict") not in EVIDENCE_VERDICTS:
        return None
    bound = receipt.get("bound")
    digest = receipt.get("digest")
    if not isinstance(bound, dict) or not isinstance(digest, dict):
        return None
    if receipt.get("evidence_id") != evidence_id_for(receipt_core(receipt)):
        return None
    return receipt


def write_receipt(receipts_dir: Path, receipt: dict) -> Path:
    identity = receipt.get("obligation_identity")
    if not isinstance(identity, str) or not identity:
        raise VerifyError("receipt names no obligation")
    path = receipt_path(receipts_dir, identity)
    atomic_write_text(path, json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return path


# ---------------------------------------------------------------------------
# Store admission (provider-owned EmbeddedStore; degraded file-only fallback).
# ---------------------------------------------------------------------------


def load_store_api() -> tuple[object | None, str | None]:
    """Import the Store-owned API the way the environment does, or explain."""
    override = os.environ.get("MNCS_STORE_PACKAGE_DIR")
    candidates: list[Path] = []
    if override:
        candidates.append(Path(override))
    here = Path(__file__).resolve()
    for parent in (here.parents[2], here.parents[3]):
        candidates.append(parent / "mncs-store" / "python")
    for candidate in candidates:
        if (candidate / "mncs_store" / "__init__.py").is_file():
            if str(candidate) not in sys.path:
                sys.path.insert(0, str(candidate))
            try:
                from mncs_store.embedded import EmbeddedStore  # noqa: E402
                from mncs_store.errors import StoreError, StoreResultCode  # noqa: E402
            except ImportError as error:
                return None, f"store package import failed: {error}"
            return (EmbeddedStore, StoreError, StoreResultCode), None
    return None, "mncs-store checkout is unavailable (set MNCS_STORE_PACKAGE_DIR)"


class RunStores:
    """Borrow one Store handle per verify run instead of one per obligation.

    Opening an EmbeddedStore costs ~1.5s (Store session start plus
    artifact verification), and a multi-obligation run paid that once
    per obligation for reads that all share one vault. This holder
    opens lazily -- a read-only handle only when a vault exists to
    read, a read-write handle only when an admission needs it -- and
    closes explicitly at run end, so a run holds at most two handles
    with a bounded descriptor lifetime.

    Sharing is sound: ``current_generation`` re-reads the head file on
    every access (CAS retries stay live), and ``find_bound_objects``
    rebuilds its projection whenever the head moved, so this run's own
    admits and concurrent publishers are observed, never hidden. Open
    failures are cached too: a vault that cannot be opened reports
    "unavailable" for every obligation without paying the failing open
    once per obligation. A missing vault is *not* cached -- it is
    re-statted on every borrow -- so a vault this run's own admission
    creates is visible to later borrows.
    """

    def __init__(self) -> None:
        self._read: object | None = None
        self._write: object | None = None
        self._read_error: str | None = None
        self._write_error: str | None = None
        self.read_opens = 0
        self.write_opens = 0

    def reader(self, store_dir: Path, loaded: object) -> tuple[object | None, str | None]:
        """Borrow the run's read-only handle, opening it on first use."""
        if self._read is not None:
            return self._read, None
        if self._read_error is not None:
            return None, self._read_error
        EmbeddedStore, _StoreError, _codes = loaded  # type: ignore[misc]
        try:
            self._read = EmbeddedStore(store_dir, read_only=True)
        except Exception as error:
            self._read_error = f"store open failed: {error}"
            return None, self._read_error
        self.read_opens += 1
        return self._read, None

    def writer(self, store_dir: Path, loaded: object) -> tuple[object | None, str | None]:
        """Borrow the run's read-write handle, opening it on first use."""
        if self._write is not None:
            return self._write, None
        if self._write_error is not None:
            return None, self._write_error
        EmbeddedStore, _StoreError, _codes = loaded  # type: ignore[misc]
        try:
            self._write = EmbeddedStore(store_dir)
        except Exception as error:
            self._write_error = f"store open failed: {error}"
            return None, self._write_error
        self.write_opens += 1
        return self._write, None

    def close(self) -> None:
        """Release both handles; safe to call more than once."""
        for handle in (self._read, self._write):
            if handle is None:
                continue
            try:
                handle.close()
            except Exception:
                pass
        self._read = None
        self._write = None


def admit_receipt_to_store(
    store_dir: Path,
    receipt: dict,
    relations: list[bytes],
    provenance: list[bytes],
    *,
    stores: RunStores | None = None,
) -> dict:
    """Admit one receipt to the repo-local Store with CAS retries.

    The domain identity scopes the immutable evidence object under its
    obligation, so each obligation's history is a bounded prefix scan
    and the newest generation among the matches is the authoritative
    head. Identical evidence re-admits as DUPLICATE.

    Pass the run's ``RunStores`` holder to reuse one read-write handle
    across admissions; without it each call opens and closes its own
    handle (the legacy direct-call behavior).
    """
    outcome: dict = {"status": "skipped", "detail": None, "generation": None}
    loaded, reason = load_store_api()
    if loaded is None:
        outcome["detail"] = reason
        return outcome
    EmbeddedStore, StoreError, StoreResultCode = loaded
    domain_identity = obligation_scope(receipt["obligation_identity"]) + receipt[
        "evidence_id"
    ].encode("ascii")
    payload = evidence_envelope(receipt, receipt.get("previous_evidence_id"))
    descriptor = canonical_json(receipt.get("digest", {}))
    owned = False
    if stores is not None:
        store, detail = stores.writer(store_dir, loaded)
        if store is None:
            outcome["detail"] = detail
            return outcome
    else:
        try:
            store = EmbeddedStore(store_dir)
        except Exception as error:  # Store-owned error taxonomy, transported as text.
            outcome["detail"] = f"store open failed: {error}"
            return outcome
        owned = True
    try:
        for _ in range(STORE_CAS_RETRIES + 1):
            try:
                expected = store.current_generation
                result = store.put_bound_object(
                    domain_schema=STORE_RECEIPT_SCHEMA,
                    domain_identity=domain_identity,
                    descriptor=descriptor,
                    payload=payload,
                    expected_generation=expected,
                    relations=relations,
                    provenance=provenance,
                )
            except StoreError as error:
                outcome["detail"] = f"store admit failed: {error}"
                return outcome
            code = result.code
            if code == StoreResultCode.COMMITTED:
                outcome["status"] = "admitted"
                outcome["generation"] = result.generation
                return outcome
            if code == StoreResultCode.DUPLICATE:
                outcome["status"] = "duplicate"
                outcome["generation"] = result.generation
                return outcome
            if code == StoreResultCode.STALE_GENERATION:
                continue
            outcome["detail"] = f"store admit returned {code}"
            return outcome
        outcome["detail"] = "store admit exhausted CAS retries"
        return outcome
    finally:
        if owned:
            try:
                store.close()
            except Exception:
                pass


def resolve_obligation_evidence(
    store_dir: Path, identity: str, *, stores: RunStores | None = None
) -> dict:
    """Resolve authoritative evidence for one obligation from the Store.

    Returns {"status", "detail", "head", "history", "generation"} where
    status is one of:
    - "ok": head (maybe None) and bounded history are authoritative;
    - "empty": no vault exists yet, so no evidence was ever admitted;
    - "unavailable": authority cannot be read (fail closed, never reuse);
    - "overflow": history exceeds the scan bound (fail closed on reuse).

    The head is the newest generation among the obligation's immutable
    evidence publications. Local receipt files are projections of this
    authority, never the authority itself.

    Pass the run's ``RunStores`` holder to reuse one read-only handle
    across obligations; without it each call opens and closes its own
    handle (the legacy direct-call behavior).
    """
    resolved: dict = {
        "status": "unavailable",
        "detail": None,
        "head": None,
        "history": [],
        "generation": None,
    }
    if not store_dir.is_dir():
        if store_dir.exists():
            resolved["detail"] = "store path is not a directory"
            return resolved
        resolved["status"] = "empty"
        resolved["detail"] = "no vault yet"
        return resolved
    loaded, reason = load_store_api()
    if loaded is None:
        resolved["detail"] = reason
        return resolved
    EmbeddedStore, _StoreError, _codes = loaded
    owned = False
    if stores is not None:
        store, detail = stores.reader(store_dir, loaded)
        if store is None:
            resolved["detail"] = detail
            return resolved
    else:
        try:
            store = EmbeddedStore(store_dir, read_only=True)
        except Exception as error:
            resolved["detail"] = f"store open failed: {error}"
            return resolved
        owned = True
    try:
        try:
            generation = store.current_generation
            found = store.find_bound_objects(STORE_RECEIPT_SCHEMA, obligation_scope(identity))
        except Exception as error:
            resolved["detail"] = f"store read failed: {error}"
            return resolved
        if len(found) > MAX_HISTORY_SCAN:
            resolved["status"] = "overflow"
            resolved["detail"] = (
                f"obligation history exceeds the scan bound of {MAX_HISTORY_SCAN}"
            )
            resolved["generation"] = generation
            return resolved
        history: list[dict] = []
        for stored in found:
            try:
                suffix = stored.domain_identity.decode("ascii")
            except UnicodeDecodeError:
                resolved["detail"] = "vault holds a malformed evidence identity"
                return resolved
            evidence_id = suffix[len(obligation_scope(identity).decode("ascii")):]
            parsed = parse_evidence_envelope(stored.payload, identity, evidence_id)
            if parsed is None:
                resolved["detail"] = "vault holds malformed evidence"
                return resolved
            history.append(parsed)
        # Head is the lineage-chain tip: the evidence no other admitted
        # evidence points to. (Store projections stamp every object with
        # the projection generation, so per-object commit order is not
        # available cheaply; the previous_evidence_id chain is the
        # ordering the test layer owns.) Concurrent divergent evidence
        # forks the chain; the deterministic smallest-id tip wins and
        # the fork is reported, so independent verifiers converge.
        pointed = {item.get("previous_evidence_id") for item in history}
        tips = sorted(
            (item for item in history if item["evidence_id"] not in pointed),
            key=lambda item: item["evidence_id"],
        )
        if not tips and history:
            resolved["detail"] = "evidence lineage is cyclic; refusing authority"
            return resolved
        head = tips[0] if tips else None
        resolved["status"] = "ok"
        if not history:
            resolved["detail"] = "no evidence admitted yet"
        elif len(tips) > 1:
            resolved["detail"] = (
                f"history fork: {len(tips)} chain tips; "
                f"using {head['evidence_id'][:12]} deterministically"
            )
        else:
            resolved["detail"] = "authority resolved"
        resolved["head"] = head
        resolved["history"] = history
        resolved["generation"] = generation
        return resolved
    finally:
        if owned:
            try:
                store.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Coherence rows: host-measured world plus recorded evidence.
# ---------------------------------------------------------------------------


def empty_evidence() -> dict:
    return {
        "definition_identity": "",
        "subject_identity": "",
        "subject_fingerprint": "",
        "executor_identity": "",
        "verifier_identity": "",
        "invalidation_identity": "",
        "toolchain_identity": "",
        "inventory_identity": "",
        "repository_revision": "",
        "repository_fingerprint": "",
        "closure_identity": "",
        "closure_trusted": False,
        "closure_fileset": "",
        "verdict": "UNKNOWN",
        "evidence_id": "",
    }


def empty_external_evidence() -> dict:
    return {"obligation": "", "subject_digest": "", "verdict": "UNKNOWN", "evidence_id": ""}


def build_coherence_row(
    obligation: dict,
    bound: dict[str, str],
    inventory_identities: list[str],
    inventory_truncated: bool,
    receipt: dict | None,
    provider_available: bool,
) -> dict:
    lifecycle = obligation.get("lifecycle")
    if lifecycle not in LIFECYCLES:
        raise VerifyError(f"obligation has an unknown lifecycle: {lifecycle!r}")
    executor = obligation.get("executor", {})
    kind = executor.get("kind") if isinstance(executor, dict) else None
    if kind not in EXECUTOR_KINDS:
        raise VerifyError(f"obligation has an unknown executor kind: {kind!r}")
    patterns = executor.get("declaration_identities", ["*"]) if isinstance(executor, dict) else ["*"]
    if not isinstance(patterns, list) or not patterns:
        patterns = ["*"]
    if len(patterns) > MAX_PATTERNS:
        raise VerifyError("obligation declares more patterns than the native bound")
    for pattern in patterns:
        bound_text(pattern, "declared pattern", MAX_IDENTITY_BYTES)
    if len(inventory_identities) > MAX_IDENTITIES:
        raise VerifyError("obligation inventory exceeds the native identity bound")
    for identity in inventory_identities:
        bound_text(identity, "inventory test identity", MAX_IDENTITY_BYTES)
    evidence = empty_evidence()
    evidence_present = False
    if receipt is not None:
        stored = receipt.get("bound", {})
        for key in (
            "definition_identity",
            "subject_identity",
            "subject_fingerprint",
            "executor_identity",
            "invalidation_identity",
            "toolchain_identity",
            "inventory_identity",
            "repository_revision",
            "repository_fingerprint",
            "closure_identity",
            "closure_fileset",
        ):
            evidence[key] = stored.get(key, "")
        evidence["closure_trusted"] = stored.get("closure_trusted", False) is True
        evidence["verifier_identity"] = receipt.get("verifier_identity", "")
        evidence["verdict"] = receipt.get("verdict", "UNKNOWN")
        evidence["evidence_id"] = receipt.get("evidence_id", "")
        evidence_present = True
    runnable_native = kind == NATIVE_KIND and len(
        (executor.get("source_paths", []) if isinstance(executor, dict) else [])
    ) == 1
    closure_identity = bound.get("closure_identity", "")
    if not isinstance(closure_identity, str):
        raise VerifyError("closure identity must be a string")
    bound_text(closure_identity, "closure identity", MAX_FINGERPRINT_BYTES, allow_empty=True)
    if not isinstance(bound.get("closure_trusted"), bool):
        raise VerifyError("closure trust must be a boolean")
    bound_text(bound.get("closure_fileset"), "closure fileset", MAX_FINGERPRINT_BYTES)
    return {
        "identity": obligation["identity"],
        "lifecycle": lifecycle,
        "executor_kind": kind,
        "runnable_native": runnable_native,
        "external_evidence_present": False,
        "external_evidence": empty_external_evidence(),
        "current": dict(bound),
        "declared_patterns": list(patterns),
        "inventory_test_identities": list(inventory_identities),
        "inventory_truncated": inventory_truncated,
        "evidence_present": evidence_present,
        "evidence": evidence,
        "evidence_conflict": False,
        "provider_available": provider_available,
    }


def evaluate_coherence(
    rows: list[dict],
    *,
    mncs: str,
    cwd: Path,
    environment: dict[str, str],
    max_executions: int,
    timeout_seconds: float,
) -> dict:
    try:
        return run_native_app(
            COHERENCE_DESCRIPTOR_V2,
            {
                "schema_version": COHERENCE_REQUEST_SCHEMA_V2,
                "max_executions": max_executions,
                "obligations": rows,
            },
            request_schema=COHERENCE_REQUEST_SCHEMA_V2,
            result_schema=COHERENCE_RESULT_SCHEMA,
            mncs=mncs,
            cwd=cwd,
            environment=environment,
            timeout_seconds=timeout_seconds,
        )
    except NativeTransportError as error:
        raise VerifyError(str(error)) from error


RECALL_BOUND_FIELDS = (
    "definition_identity",
    "subject_identity",
    "subject_fingerprint",
    "executor_identity",
    "invalidation_identity",
    "toolchain_identity",
    "inventory_identity",
    "closure_identity",
    "closure_trusted",
    "closure_fileset",
)


def _recall_bound_record(bound: dict, label: str) -> dict:
    if not isinstance(bound, dict):
        raise VerifyError(f"{label} semantic bound must be an object")
    record: dict = {}
    for field in RECALL_BOUND_FIELDS:
        value = bound.get(field)
        if field == "closure_trusted":
            if type(value) is not bool:
                raise VerifyError(f"{label} closure trust must be a boolean")
            record[field] = value
            continue
        if not isinstance(value, str):
            raise VerifyError(f"{label} {field} must be text")
        limit = MAX_IDENTITY_BYTES if field == "subject_identity" else MAX_FINGERPRINT_BYTES
        if len(value.encode("utf-8")) > limit:
            raise VerifyError(f"{label} {field} exceeds the native recall bound")
        record[field] = value
    return record


def evaluate_semantic_recall(
    searches: list[tuple[dict, list[dict]]],
    *,
    mncs: str,
    cwd: Path,
    environment: dict[str, str],
    stats: dict | None = None,
) -> list[int | None]:
    """Project each native newest-admitted history index, or None."""
    if not searches or len(searches) > MAX_OBLIGATIONS:
        raise VerifyError("semantic recall scan batch is outside its bound")
    normalized: list[dict] = []
    for scan_index, (current, candidates) in enumerate(searches):
        if not candidates or len(candidates) > MAX_HISTORY_SCAN:
            raise VerifyError("semantic recall candidate scan is outside its bound")
        normalized.append({
            "current": _recall_bound_record(current, f"scan {scan_index} current"),
            "candidates": [
                _recall_bound_record(candidate, f"scan {scan_index} candidate {index}")
                for index, candidate in enumerate(candidates)
            ],
        })

    batches: list[list[dict]] = []
    batch: list[dict] = []
    batch_candidates = 0
    for scan in normalized:
        count = len(scan["candidates"])
        if batch and batch_candidates + count > MAX_RECALL_BATCH_CANDIDATES:
            batches.append(batch)
            batch = []
            batch_candidates = 0
        batch.append(scan)
        batch_candidates += count
    if batch:
        batches.append(batch)

    decisions: list[int | None] = []
    for batch in batches:
        request = {"schema_version": RECALL_REQUEST_SCHEMA, "scans": batch}
        if stats is not None:
            stats["subprocesses"] += 1
            stats["recall_runs"] += 1
        try:
            result = run_native_app(
                RECALL_DESCRIPTOR,
                request,
                request_schema=RECALL_REQUEST_SCHEMA,
                result_schema=RECALL_RESULT_SCHEMA,
                mncs=mncs,
                cwd=cwd,
                environment=environment,
            )
        except NativeTransportError as error:
            raise VerifyError(f"native semantic recall failed: {error}") from error
        scans = result.get("scans")
        scan_count = result.get("scan_count")
        if (
            type(scan_count) is not int
            or scan_count != len(batch)
            or not isinstance(scans, list)
            or len(scans) != MAX_OBLIGATIONS
        ):
            raise VerifyError("native semantic recall returned a malformed scan list")
        for response, scan in zip(scans[:scan_count], batch, strict=True):
            matches = response.get("matches") if isinstance(response, dict) else None
            candidate_count = (
                response.get("candidate_count") if isinstance(response, dict) else None
            )
            newest = response.get("newest") if isinstance(response, dict) else None
            expected_count = len(scan["candidates"])
            if (
                type(candidate_count) is not int
                or candidate_count != expected_count
                or not isinstance(matches, list)
                or len(matches) != MAX_HISTORY_SCAN
                or any(type(match) is not bool for match in matches)
                or type(newest) is not int
                or (newest != MAX_HISTORY_SCAN and not (0 <= newest < expected_count and matches[newest]))
            ):
                raise VerifyError("native semantic recall returned malformed decisions")
            decisions.append(None if newest == MAX_HISTORY_SCAN else newest)
    return decisions


def _selection_identity_is_bounded(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        return len(value.encode("utf-8")) <= MAX_IDENTITY_BYTES
    except UnicodeEncodeError:
        return False


def _recorded_selection(receipt: object, *, present: bool) -> dict:
    if not present:
        return {"present": False, "valid": False, "count": 0, "identities": []}
    raw = receipt.get("selected_test_identities") if isinstance(receipt, dict) else None
    if (
        not isinstance(raw, list)
        or len(raw) > MAX_IDENTITIES
        or any(not _selection_identity_is_bounded(item) for item in raw)
    ):
        return {"present": True, "valid": False, "count": 0, "identities": []}
    # Canonical byte order is transport normalization only. MNCS still
    # resolves the required identities and performs the exact comparison.
    ordered = sorted(raw, key=lambda item: item.encode("utf-8"))
    return {"present": True, "valid": True, "count": len(ordered), "identities": ordered}


def _selection_scan(
    world: dict,
    *,
    include_head: bool,
) -> dict:
    obligation = world.get("obligation", {})
    executor = obligation.get("executor", {}) if isinstance(obligation, dict) else {}
    if not isinstance(executor, dict):
        executor = {}
    raw_patterns = executor.get("declaration_identities", ["*"])
    if not isinstance(raw_patterns, list) or not raw_patterns:
        raw_patterns = []
    patterns_bounded = len(raw_patterns) <= MAX_IDENTITIES
    patterns = []
    for pattern in raw_patterns[:MAX_IDENTITIES]:
        if not isinstance(pattern, str):
            patterns.append({"is_text": False, "identity": ""})
            continue
        if not _selection_identity_is_bounded(pattern):
            patterns_bounded = False
            patterns.append({"is_text": False, "identity": ""})
            continue
        patterns.append({"is_text": True, "identity": pattern})

    raw_inventory = world.get("inventory_identities")
    inventory_complete = (
        isinstance(raw_inventory, list)
        and world.get("inventory_truncated") is False
        and len(raw_inventory) <= MAX_IDENTITIES
    )
    inventory = []
    if isinstance(raw_inventory, list):
        for identity in raw_inventory[:MAX_IDENTITIES]:
            if not _selection_identity_is_bounded(identity):
                inventory_complete = False
                continue
            inventory.append(identity)

    head_receipt = world.get("presented")
    if head_receipt is None:
        head_receipt = world.get("receipt")
    head = _recorded_selection(head_receipt, present=include_head and head_receipt is not None)
    return {
        "patterns_bounded": patterns_bounded,
        "pattern_count": len(patterns),
        "patterns": patterns,
        "inventory_complete": inventory_complete,
        "inventory_count": len(inventory),
        "inventory": inventory,
        "inventory_sorted": sorted(inventory, key=lambda item: item.encode("utf-8")),
        "head": head,
        "candidate_count": 0,
        "candidates": [],
    }


def _selection_request_size(scans: list[dict]) -> int:
    request = {
        "schema_version": SELECTION_REQUEST_SCHEMA,
        "scan_count": len(scans),
        "scans": scans,
    }
    return len(json.dumps(request).encode("utf-8"))


def _selection_pages(pending, include_heads, *, mncs, cwd, environment, stats, cursor):
    """Measure JSON and UTF-8 lengths, then materialize the native page layout."""
    def measured(record):
        return {
            "present": record["present"], "valid": record["valid"],
            "byte_count": sum(len(value.encode("utf-8")) for value in record["identities"]),
        }

    empty = _recorded_selection(None, present=False)
    scans = [{
        "scan": {
            "limit": MAX_SELECTION_BATCH_IDENTITY_WORK,
            "patterns": scan["patterns"],
            "inventory_lengths": [len(value.encode("utf-8")) for value in scan["inventory"]],
            "head": measured(scan["head"]),
            "candidates": [measured(record) for record in records],
        },
        "with_head": include_heads[index],
        "initial_bytes": _selection_request_size([scan]),
        "empty_bytes": _selection_request_size([dict(scan, head=empty)]),
        "record_bytes": [len(json.dumps(record).encode("utf-8")) for record in records],
    } for index, scan, records in pending]
    schema = "mncs.test-selection-batches-request/1"
    if stats is not None:
        stats["subprocesses"] += 1
        stats["selection_work_runs"] = stats.get("selection_work_runs", 0) + 1
    try:
        result = run_native_app(
            "test-selection-batches.json",
            {"schema_version": schema, "scans": scans, "cursor": cursor,
             "envelope_bytes": _selection_request_size([])},
            request_schema=schema, result_schema="mncs.test-selection-batches/1",
            mncs=mncs, cwd=cwd, environment=environment,
        )
    except NativeTransportError as error:
        raise VerifyError(f"native selection work preflight failed: {error}") from error
    if (type(result.get("scan_count")) is not int or result["scan_count"] != len(scans)
            or not isinstance(result.get("scans"), list) or len(result["scans"]) != 8):
        raise VerifyError("native selection work preflight returned malformed scans")
    specs = []
    group = cursor["number"]
    for packed, (index, base, records) in zip(result["scans"][:len(scans)], pending, strict=True):
        if not isinstance(packed, dict):
            raise VerifyError("malformed native selection batch")
        plan, groups = packed.get("plan"), packed.get("groups")
        if not isinstance(groups, list) or len(groups) != MAX_HISTORY_SCAN + 1:
            raise VerifyError("malformed native batch assignments")
        if not isinstance(plan, dict) or type(plan.get("bounded")) is not bool:
            raise VerifyError("invalid native page admission")
        if not plan["bounded"]:
            continue
        count = plan.get("page_count")
        pages, work = plan.get("page"), plan.get("work")
        if (type(count) is not int or not int(include_heads[index]) <= count <= len(records) + int(include_heads[index])
                or type(plan.get("candidate_count")) is not int or plan["candidate_count"] != len(records)
                or not isinstance(pages, list) or len(pages) != MAX_HISTORY_SCAN
                or any(type(n) is not int or not 0 <= n <= count for n in pages)
                or not isinstance(work, list) or len(work) != MAX_HISTORY_SCAN + 1
                or any(type(n) is not int or not 0 <= n <= MAX_SELECTION_BATCH_IDENTITY_WORK for n in work)):
            raise VerifyError("invalid native selection page layout")
        for number in range(1, count + 1):
            head = number == 1 and include_heads[index]
            indexes = [i for i, page in enumerate(pages[:len(records)]) if page == number]
            if not head and not indexes:
                raise VerifyError("empty native selection page")
            assigned = groups[number - 1]
            if type(assigned) is not int or assigned <= 0 or assigned not in (group, group + 1):
                raise VerifyError("invalid native selection batch sequence")
            group = assigned
            specs.append({
                "world_index": index, "head_included": head, "candidate_indexes": indexes,
                "batch": group,
                "scan": dict(base, head=base["head"] if head else empty,
                             candidate_count=len(indexes), candidates=[records[i] for i in indexes]),
            })
    updated = result.get("cursor")
    if (not isinstance(updated, dict) or updated.keys() != cursor.keys()
            or any(type(value) is not int or value < 0 for value in updated.values())
            or updated["number"] != group):
        raise VerifyError("invalid native selection continuation")
    return specs, updated


def evaluate_selection_admissions(
    worlds: list[dict],
    *,
    include_heads: list[bool],
    include_candidates: list[bool],
    mncs: str,
    cwd: Path,
    environment: dict[str, str],
    stats: dict | None = None,
) -> list[dict]:
    """Resolve and compare receipt selections through the bounded MNCS app."""
    if (
        len(worlds) > MAX_OBLIGATIONS
        or len(include_heads) != len(worlds)
        or len(include_candidates) != len(worlds)
        or any(type(value) is not bool for value in (*include_heads, *include_candidates))
    ):
        raise VerifyError("native selection scan batch is outside its bound")

    admissions = []
    pending_scans: list[tuple[int, dict, list[dict]]] = []
    specs: list[dict] = []
    for index, world in enumerate(worlds):
        candidates = recall_candidates(world) if include_candidates[index] else []
        if len(candidates) > MAX_HISTORY_SCAN:
            raise VerifyError("native selection history exceeds its bound")
        admissions.append({
            "provable": False,
            "required_test_identities": None,
            "head_matches": False,
            "candidate_matches": [False] * len(candidates),
            "candidate_records": candidates,
            "_native_seen": False,
        })
        if not include_heads[index] and not candidates:
            continue
        base_scan = _selection_scan(
            world,
            include_head=include_heads[index],
        )
        candidate_records = [
            _recorded_selection(candidate, present=True) for candidate in candidates
        ]
        pending_scans.append((index, base_scan, candidate_records))

    cursor = dict(number=0, scans=0, comparisons=0, work=0, bytes=0)
    for offset in range(0, len(pending_scans), 8):
        pages, cursor = _selection_pages(
            pending_scans[offset:offset + 8], include_heads, mncs=mncs, cwd=cwd,
            environment=environment, stats=stats, cursor=cursor,
        )
        specs.extend(pages)

    for _, rows in itertools.groupby(specs, key=lambda item: item["batch"]):
        batch = list(rows)
        scans = [item["scan"] for item in batch]
        request = {
            "schema_version": SELECTION_REQUEST_SCHEMA,
            "scan_count": len(scans),
            "scans": scans,
        }
        if stats is not None:
            stats["subprocesses"] += 1
            stats["selection_runs"] += 1
        try:
            result = run_native_app(
                SELECTION_DESCRIPTOR,
                request,
                request_schema=SELECTION_REQUEST_SCHEMA,
                result_schema=SELECTION_RESULT_SCHEMA,
                mncs=mncs,
                cwd=cwd,
                environment=environment,
            )
        except NativeTransportError as error:
            raise VerifyError(f"native selection admission failed: {error}") from error
        responses = result.get("scans")
        scan_count = result.get("scan_count")
        if (
            type(scan_count) is not int
            or scan_count != len(batch)
            or not isinstance(responses, list)
            or len(responses) != MAX_SELECTION_BATCH_SCANS
        ):
            raise VerifyError("native selection admission returned a malformed scan list")

        for spec, response in zip(batch, responses[:scan_count], strict=True):
            candidate_count = spec["scan"]["candidate_count"]
            provable = response.get("provable") if isinstance(response, dict) else None
            required_count = response.get("required_count") if isinstance(response, dict) else None
            required = response.get("required") if isinstance(response, dict) else None
            head_matches = response.get("head_matches") if isinstance(response, dict) else None
            returned_candidate_count = response.get("candidate_count") if isinstance(response, dict) else None
            candidate_matches = response.get("candidate_matches") if isinstance(response, dict) else None
            if (
                type(provable) is not bool
                or type(required_count) is not int
                or not 0 <= required_count <= MAX_IDENTITIES
                or not isinstance(required, list)
                or len(required) != MAX_IDENTITIES
                or any(not isinstance(item, str) for item in required)
                or any(not _selection_identity_is_bounded(item) for item in required[:required_count])
                or type(head_matches) is not bool
                or type(returned_candidate_count) is not int
                or returned_candidate_count != candidate_count
                or not isinstance(candidate_matches, list)
                or len(candidate_matches) != MAX_IDENTITIES
                or any(type(item) is not bool for item in candidate_matches)
            ):
                raise VerifyError("native selection admission returned malformed decisions")
            world_index = spec["world_index"]
            admission = admissions[world_index]
            resolved = required[:required_count] if provable else None
            if admission["_native_seen"] and (
                admission["provable"] != provable
                or admission["required_test_identities"] != resolved
            ):
                raise VerifyError("native selection resolution changed across bounded chunks")
            admission["_native_seen"] = True
            admission["provable"] = provable
            admission["required_test_identities"] = resolved
            if spec["head_included"]:
                admission["head_matches"] = head_matches
            for candidate_position, matched in zip(
                spec["candidate_indexes"], candidate_matches[:candidate_count], strict=True
            ):
                admission["candidate_matches"][candidate_position] = matched

    for admission in admissions:
        admission.pop("_native_seen", None)
    return admissions


def find_recall_candidates(
    worlds: list[dict],
    *,
    mncs: str,
    cwd: Path,
    environment: dict[str, str],
    stats: dict | None = None,
) -> list[dict | None]:
    """Select newest candidates admitted by native selection and closure policy."""
    if len(worlds) > MAX_OBLIGATIONS:
        raise VerifyError("semantic recall world batch is outside its bound")
    result: list[dict | None] = [None] * len(worlds)
    candidates_by_index: dict[int, list[dict]] = {}
    for index, world in enumerate(worlds):
        admission = world.get("selection_admission", {})
        candidates = admission.get("candidate_records") if isinstance(admission, dict) else None
        matches = admission.get("candidate_matches") if isinstance(admission, dict) else None
        if (
            not isinstance(candidates, list)
            or not isinstance(matches, list)
            or len(candidates) != len(matches)
            or any(type(item) is not bool for item in matches)
        ):
            continue
        candidates_by_index[index] = [
            candidate for candidate, matched in zip(candidates, matches, strict=True) if matched
        ]
    active = [index for index, candidates in candidates_by_index.items() if candidates]
    if not active:
        return result
    searches = [
        (
            worlds[index]["bound"],
            [candidate["bound"] for candidate in candidates_by_index[index]],
        )
        for index in active
    ]
    decisions = evaluate_semantic_recall(
        searches,
        mncs=mncs,
        cwd=cwd,
        environment=environment,
        stats=stats,
    )
    for index, newest in zip(active, decisions, strict=True):
        if newest is not None:
            result[index] = candidates_by_index[index][newest]
    return result


# ---------------------------------------------------------------------------
# Suite execution through `mncs test` (identity-bound, file-captured).
# ---------------------------------------------------------------------------


def execute_suite(
    mncs: str,
    repo: Path,
    source: str,
    libraries: list[str],
    identities: list[str],
    artifacts_dir: Path,
    timeout_seconds: float,
) -> dict:
    """Execute one suite; return the execution record (never parse stdout)."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    result_path = artifacts_dir / "result.json"
    command = [mncs, "test", source]
    for root in libraries:
        command.extend(("--library", root))
    for identity in identities:
        command.extend(("--test-identity", identity))
    command.extend(("--result", str(result_path), "--format", "json"))
    try:
        completed = subprocess.run(
            command,
            cwd=str(repo),
            env=dict(os.environ),
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_seconds,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"outcome": "infrastructure", "detail": f"suite supervision failed: {error}"}
    record: dict = {
        "outcome": "unknown",
        "detail": None,
        "exit_code": completed.returncode,
        "result_path": str(result_path),
    }
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        result = None
    if result is None or not isinstance(result, dict):
        record["outcome"] = "infrastructure"
        record["detail"] = (
            completed.stderr.strip() or completed.stdout.strip() or "no result record"
        )[:MAX_STDERR_TEXT]
        return record
    if result.get("schema_version") != "mncs.test-result/1":
        record["outcome"] = "infrastructure"
        record["detail"] = "suite returned an invalid result schema"
        return record
    summary = result.get("summary", {})
    verdict = summary.get("verdict") if isinstance(summary, dict) else None
    if completed.returncode == 0 and verdict == "PASS":
        record["outcome"] = "pass"
    elif completed.returncode == 1 and verdict == "FAIL":
        record["outcome"] = "fail"
    elif verdict == "UNSUPPORTED":
        record["outcome"] = "unsupported"
        record["detail"] = "suite verdict is UNSUPPORTED"
    else:
        record["outcome"] = "infrastructure"
        record["detail"] = (
            f"exit {completed.returncode} disagrees with verdict {verdict!r}"
        )
    record["result"] = result
    return record


def collect_garbage(artifacts_root: Path, keep: int = ARTIFACT_KEEP) -> int:
    """Retain the newest artifact runs; return the number removed."""
    if not artifacts_root.is_dir():
        return 0
    runs = sorted(
        (path for path in artifacts_root.iterdir() if path.is_dir()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    removed = 0
    for stale in runs[keep:]:
        shutil.rmtree(stale, ignore_errors=True)
        removed += 1
    return removed


# ---------------------------------------------------------------------------
# Family verification orchestration.
# ---------------------------------------------------------------------------


APPLICATION_VM_COMMAND = (
    "../mncs-language/target/release/mncs run-app native-applications/test-application-build-vm.json "
    "--grant-process compiler=../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe "
    "--grant-process vm=../mncs-vm/target/release/mncs-vm "
    "--grant-fs libraries=native/mncs/test "
    "--grant-read-page application=tests/native_application_build_readiness.mncs "
    "--grant-structured artifacts --step-budget 8000000 -- "
    "../mncs-compiler/.bootstrap/target/release/mncs-compiler-stage0-probe "
    "../mncs-vm/target/release/mncs-vm"
).split()


def verify_repository(
    repo: Path,
    *,
    mncs: str,
    max_executions: int = 16,
    suite_timeout: float = 600.0,
    inventory_timeout: float = 120.0,
    coherence_timeout: float = 120.0,
    max_failures: int = 8,
    admit_store: bool = True,
    dry_run: bool = False,
) -> dict:
    """Verify one repository, sharing one Store session across obligations.

    The run holds at most one read-only and one read-write Store handle
    (opened lazily, closed explicitly even on failure), and measures
    each distinct source closure once. See RunStores.
    """
    stores = RunStores()
    try:
        return _verify_repository_inner(
            repo,
            mncs=mncs,
            max_executions=max_executions,
            suite_timeout=suite_timeout,
            inventory_timeout=inventory_timeout,
            coherence_timeout=coherence_timeout,
            max_failures=max_failures,
            admit_store=admit_store,
            dry_run=dry_run,
            stores=stores,
        )
    finally:
        stores.close()


def _verify_repository_inner(
    repo: Path,
    *,
    mncs: str,
    max_executions: int = 16,
    suite_timeout: float = 600.0,
    inventory_timeout: float = 120.0,
    coherence_timeout: float = 120.0,
    max_failures: int = 8,
    admit_store: bool = True,
    dry_run: bool = False,
    stores: RunStores | None = None,
) -> dict:
    repo = repo.resolve()
    receipts_dir = repo / ".mncs" / "test-receipts"
    artifacts_root = repo / ".mncs" / "test-artifacts"
    store_dir = repo / ".mncs" / "test-store"
    adapter_native = Path(__file__).resolve().parents[1] / "native"
    base_environment = dict(os.environ)
    stats = {
        "subprocesses": 0,
        "inventory_runs": 0,
        "suite_runs": 0,
        "coherence_runs": 0,
        "recall_runs": 0,
        "selection_runs": 0,
        "digest_runs": 0,
        "closure_files": 0,
        "closure_bytes": 0,
        "store_reads": 0,
        "store_writes": 0,
        "store_read_opens": 0,
        "store_write_opens": 0,
    }
    closure_cache: dict = {}

    repository, obligations, inventory_relpath = load_obligations(repo)
    entries: dict[str, dict] = {}
    measurable: list[dict] = []
    for obligation in obligations:
        identity = obligation["identity"]
        if len(measurable) >= MAX_OBLIGATIONS:
            entries[identity] = {
                "identity": identity,
                "status": "beyond_bound",
                "reason": f"inventory exceeds the native bound of {MAX_OBLIGATIONS}",
                "action": "unresolved",
                "verdict": None,
            }
        else:
            measurable.append(obligation)

    stale_cache = receipts_dir / ".toolchain.json"
    if stale_cache.is_file():
        try:
            stale_cache.unlink()
        except OSError:
            pass
    try:
        toolchain, toolchain_version = toolchain_identity(mncs)
        stats["subprocesses"] += 1
        provider_available = True
        toolchain_note = None
    except VerifyError as error:
        toolchain, toolchain_version = "unmeasurable", "unknown"
        provider_available = False
        toolchain_note = str(error)
    outside_roots: list[str] = []
    for obligation in obligations:
        executor = obligation.get("executor", {})
        declared = executor.get("library_paths", []) if isinstance(executor, dict) else []
        if isinstance(declared, list):
            for raw in declared:
                if not isinstance(raw, str) or not raw:
                    continue
                candidate = Path(raw)
                resolved = candidate if candidate.is_absolute() else (repo / candidate)
                try:
                    resolved.resolve().relative_to(repo)
                except ValueError:
                    outside_roots.append(str(resolved))
    try:
        revision, repo_fingerprint = repository_fingerprint(
            repo, inventory_relpath, outside_roots, stats, mncs=mncs
        )
        git_note = None
    except VerifyError as error:
        revision, repo_fingerprint = "unknown", "unmeasurable"
        git_note = str(error)

    measured: dict[str, dict] = {}
    for obligation in measurable:
        identity = obligation["identity"]
        try:
            if git_note is not None:
                raise VerifyError(git_note)
            measured[identity] = measure_obligation(
                obligation,
                repo,
                adapter_native,
                base_environment,
                mncs,
                toolchain,
                revision,
                repo_fingerprint,
                receipts_dir,
                inventory_timeout,
                stats,
                inventory_relpath,
                store_dir,
                admit_store,
                stores,
                closure_cache,
            )
        except VerifyError as error:
            entries[identity] = {
                "identity": identity,
                "status": "measurement_failed",
                "reason": str(error),
                "action": "unresolved",
                "verdict": None,
            }

    rows: list[dict] = []
    row_order: list[str] = []
    for identity, world in measured.items():
        try:
            rows.append(
                build_coherence_row(
                    world["obligation"],
                    world["bound"],
                    world["inventory_identities"],
                    world["inventory_truncated"],
                    world["presented"],
                    provider_available,
                )
            )
            row_order.append(identity)
        except VerifyError as error:
            entries[identity] = {
                "identity": identity,
                "status": "measurement_failed",
                "reason": str(error),
                "action": "unresolved",
                "verdict": None,
            }
            del measured[identity]

    coherence: dict = {"verdicts": [], "run_queue": [], "summary": {}}
    if rows:
        stats["subprocesses"] += 1
        stats["coherence_runs"] += 1
        coherence = evaluate_coherence(
            rows,
            mncs=mncs,
            cwd=repo,
            environment=base_environment,
            max_executions=max_executions,
            timeout_seconds=coherence_timeout,
        )
    verdicts = {
        item["identity"]: item
        for item in coherence.get("verdicts", [])
        if isinstance(item, dict) and isinstance(item.get("identity"), str)
    }
    run_queue = set(coherence.get("run_queue", []))

    selection_identities = [
        identity for identity in row_order
        if verdicts.get(identity, {}).get("status") in ("current", "stale")
    ]
    selection_worlds = [measured[identity] for identity in selection_identities]
    selection_statuses = [verdicts[identity]["status"] for identity in selection_identities]
    selection_admissions = evaluate_selection_admissions(
        selection_worlds,
        include_heads=[status == "current" for status in selection_statuses],
        include_candidates=[status == "stale" for status in selection_statuses],
        mncs=mncs,
        cwd=repo,
        environment=base_environment,
        stats=stats,
    )
    for identity, admission in zip(selection_identities, selection_admissions, strict=True):
        measured[identity]["selection_admission"] = admission

    # Historical recall: for obligations whose head evidence is stale,
    # present the newest vaulted evidence for this exact semantic world
    # (if any) and let native policy verify admission on it. The head
    # stays the projection target and lineage anchor; recall only
    # changes which evidence the verdict speaks about.
    stale_identities = [
        identity for identity in row_order
        if verdicts.get(identity, {}).get("status") == "stale"
    ]
    selected_candidates = find_recall_candidates(
        [measured[identity] for identity in stale_identities],
        mncs=mncs,
        cwd=repo,
        environment=base_environment,
        stats=stats,
    )
    recall_rows: list[dict] = []
    recall_candidates: dict[str, dict] = {}
    for identity, candidate in zip(stale_identities, selected_candidates, strict=True):
        if candidate is None:
            continue
        try:
            world = measured[identity]
            recall_rows.append(
                build_coherence_row(
                    world["obligation"],
                    world["bound"],
                    world["inventory_identities"],
                    world["inventory_truncated"],
                    candidate,
                    provider_available,
                )
            )
            recall_candidates[identity] = candidate
        except VerifyError:
            continue
    if recall_rows:
        stats["subprocesses"] += 1
        stats["coherence_runs"] += 1
        recall_coherence = evaluate_coherence(
            recall_rows,
            mncs=mncs,
            cwd=repo,
            environment=base_environment,
            max_executions=max_executions,
            timeout_seconds=coherence_timeout,
        )
        for item in recall_coherence.get("verdicts", []):
            if not isinstance(item, dict) or not isinstance(item.get("identity"), str):
                continue
            if item.get("status") != "current":
                continue
            identity = item["identity"]
            candidate = recall_candidates.get(identity)
            if candidate is None:
                continue
            world = measured[identity]
            world["recall"] = candidate
            world["presented"] = candidate
            admission = world.get("selection_admission")
            if isinstance(admission, dict):
                # This candidate passed the native selection filter before
                # native semantic recall promoted it to the presented receipt.
                admission["head_matches"] = True
            verdicts[identity] = item
            run_queue.discard(identity)

    # Only this checkout's fixed integration may launch the sibling tools.
    # Never execute an argv supplied by a repository under inspection.
    external = "mncs-test.native-application-build-vm"
    world = measured.get(external)
    if (
        world and repo.resolve() == adapter_native.parent and not dry_run
        and provider_available and len(run_queue) < max_executions
        and world["obligation"]["executor"].get("argv") == APPLICATION_VM_COMMAND
        and verdicts.get(external, {}).get("reason") == "executor_not_runnable"
    ):
        try:
            stats["subprocesses"] += 1
            stats["suite_runs"] += 1
            child = subprocess.run(
                [mncs, *APPLICATION_VM_COMMAND[1:]], cwd=repo, env=base_environment,
                capture_output=True, timeout=min(180, suite_timeout), check=True,
            )
            row = dict(rows[row_order.index(external)])
            row.update(external_evidence_present=True, external_evidence=json.loads(child.stdout))
            stats["subprocesses"] += 1
            stats["coherence_runs"] += 1
            evaluated = evaluate_coherence(
                [row], mncs=mncs, cwd=repo, environment=base_environment,
                max_executions=0, timeout_seconds=coherence_timeout,
            )
            for item in evaluated["verdicts"]:
                if item["identity"] == external and item["status"] == "current":
                    verdicts[external] = item
                    world["external_execution"] = True
        except (OSError, subprocess.SubprocessError, ValueError, VerifyError) as error:
            world["external_error"] = str(error)[:MAX_STDERR_TEXT]

    for identity in row_order:
        world = measured[identity]
        verdict = verdicts.get(identity)
        if verdict is None:
            entries[identity] = {
                "identity": identity,
                "status": "coherence_missing",
                "reason": "native policy returned no verdict for the obligation",
                "action": "unresolved",
                "verdict": None,
            }
            continue
        entries[identity] = act_on_verdict(
            world,
            verdict,
            identity in run_queue,
            repo,
            mncs,
            receipts_dir,
            artifacts_root,
            store_dir,
            base_environment,
            suite_timeout,
            max_failures,
            admit_store,
            stats,
            dry_run,
            stores,
        )

    if stores is not None:
        stats["store_read_opens"] = stores.read_opens
        stats["store_write_opens"] = stores.write_opens
    removed = 0 if dry_run else collect_garbage(artifacts_root)
    return assemble_report(
        repository,
        revision,
        obligations,
        entries,
        measured,
        coherence.get("summary", {}),
        stats,
        removed,
        toolchain_version,
        toolchain_note,
        git_note,
        max_executions,
        dry_run,
    )


def measure_obligation(
    obligation: dict,
    repo: Path,
    adapter_native: Path,
    base_environment: dict[str, str],
    mncs: str,
    toolchain: str,
    revision: str,
    repo_fingerprint: str,
    receipts_dir: Path,
    inventory_timeout: float,
    stats: dict,
    inventory_relpath: str,
    store_dir: Path,
    admit_store: bool,
    stores: RunStores | None = None,
    closure_cache: dict | None = None,
) -> dict:
    identity = bound_text(obligation["identity"], "obligation identity", MAX_IDENTITY_BYTES)
    executor = obligation.get("executor", {})
    if not isinstance(executor, dict):
        raise VerifyError("obligation executor must be an object")
    kind = executor.get("kind")
    if kind not in EXECUTOR_KINDS:
        raise VerifyError(f"obligation has an unknown executor kind: {kind!r}")
    definition = sha256_hex(canonical_json(obligation))
    executor_identity = sha256_hex(canonical_json(executor))
    invalidation = measure_invalidation(repo, obligation)
    sources = executor.get("source_paths", [])
    if not isinstance(sources, list):
        raise VerifyError("obligation source paths must be a list")
    libraries = obligation_libraries(obligation, repo, adapter_native)
    inventory_identities: list[str] = []
    inventory_truncated = False
    test_count = 0
    if kind == NATIVE_KIND and len(sources) == 1 and isinstance(sources[0], str):
        stats["subprocesses"] += 1
        stats["inventory_runs"] += 1
        report = measure_inventory(
            mncs, repo, sources[0], libraries, base_environment, inventory_timeout
        )
        inventory = report["inventory"]
        subject_identity = bound_text(
            inventory.get("subject_identity"), "subject identity", MAX_IDENTITY_BYTES
        )
        subject_fingerprint = bound_text(
            inventory.get("subject_fingerprint"), "subject fingerprint", MAX_FINGERPRINT_BYTES
        )
        inventory_identity = sha256_hex(canonical_json(inventory))
        raw_tests = inventory.get("tests", [])
        if not isinstance(raw_tests, list):
            raise VerifyError("compiler inventory tests must be a list")
        test_count = len(raw_tests)
        for item in raw_tests[:MAX_IDENTITIES]:
            if not isinstance(item, dict):
                raise VerifyError("compiler inventory test must be an object")
            inventory_identities.append(
                bound_text(
                    item.get("test_case_identity"), "test case identity", MAX_IDENTITY_BYTES
                )
            )
        inventory_truncated = len(raw_tests) > MAX_IDENTITIES
    else:
        entrypoint = executor.get("entrypoint", kind)
        subject_identity = bound_text(
            f"executor:{kind}:{entrypoint}", "executor subject", MAX_IDENTITY_BYTES
        )
        subject_fingerprint = executor_identity[:MAX_FINGERPRINT_BYTES]
        inventory_identity = "no-native-inventory"
    # Obligations in one run usually share the same library roots, so
    # the closure -- a pure function of (libraries, repo, manifests,
    # toolchain, environment) -- is measured once per distinct input.
    # Measuring once is more consistent than re-walking mid-run, never
    # less: the inputs cannot change meaningfully within one run, and a
    # mid-run filesystem change is observed identically either way.
    closure_key = (tuple(libraries), str(repo), inventory_relpath, mncs)
    if closure_cache is not None and closure_key in closure_cache:
        closure_identity, closure_trusted = closure_cache[closure_key]
    else:
        closure_identity, closure_trusted = measure_closure(
            libraries, stats, mncs=mncs, repo=repo, inventory_relpath=inventory_relpath
        )
        if closure_cache is not None:
            closure_cache[closure_key] = (closure_identity, closure_trusted)
    bound = {
        "definition_identity": definition,
        "subject_identity": subject_identity,
        "subject_fingerprint": subject_fingerprint,
        "executor_identity": executor_identity,
        "invalidation_identity": invalidation,
        "toolchain_identity": toolchain,
        "inventory_identity": inventory_identity,
        "repository_revision": revision,
        "repository_fingerprint": repo_fingerprint,
        "closure_identity": closure_identity,
        "closure_trusted": closure_trusted,
        "closure_fileset": CLOSURE_FILESET,
    }
    return {
        "obligation": obligation,
        "bound": bound,
        "libraries": libraries,
        "inventory_identities": inventory_identities,
        "inventory_truncated": inventory_truncated,
        "test_count": test_count,
        **resolve_world_evidence(
            identity, receipts_dir, store_dir, admit_store, stats, stores
        ),
    }


def resolve_world_evidence(
    identity: str,
    receipts_dir: Path,
    store_dir: Path,
    admit_store: bool,
    stats: dict,
    stores: RunStores | None = None,
) -> dict:
    """Resolve the evidence a coherence decision may use.

    With Store admission enabled, evidence comes only from the
    authoritative vault head: the local receipt file is a projection
    used solely for staleness comparison and diagnostics. With
    --no-store the operator explicitly accepts file authority (no
    rollback protection) and the file is the evidence.
    """
    file_receipt = read_receipt(receipts_dir, identity)
    if not admit_store:
        return {
            "receipt": file_receipt,
            "presented": file_receipt,
            "recall": None,
            "file_receipt": file_receipt,
            "history": [],
            "authority": {
                "status": "disabled",
                "detail": "Store admission disabled; file authority without rollback protection",
                "generation": None,
            },
        }
    stats["store_reads"] = stats.get("store_reads", 0) + 1
    authority = resolve_obligation_evidence(store_dir, identity, stores=stores)
    return {
        "receipt": authority["head"],
        "presented": authority["head"],
        "recall": None,
        "file_receipt": file_receipt,
        "history": authority["history"],
        "authority": {
            "status": authority["status"],
            "detail": authority["detail"],
            "generation": authority["generation"],
        },
    }


def recall_candidates(world: dict) -> list[dict]:
    """Return bounded, head-anchored records with eligible host provenance."""
    head = world.get("receipt")
    history = world.get("history", [])
    if head is None or not isinstance(history, list) or not history:
        return []
    by_id = {item["evidence_id"]: item for item in history}
    seen = {head["evidence_id"]}
    current = head.get("previous_evidence_id")
    steps = 0
    candidates: list[dict] = []
    while current and current not in seen and steps < MAX_HISTORY_SCAN:
        seen.add(current)
        steps += 1
        candidate = by_id.get(current)
        if candidate is None:
            # Candidates earlier in the lineage were checked before the
            # former host walker reached this gap. Preserve that prefix so
            # native admission can still select an earlier match.
            return candidates
        if candidate.get("producer") == VERIFY_VERSION:
            candidates.append(candidate)
            if len(candidates) >= MAX_HISTORY_SCAN:
                return candidates
        current = candidate.get("previous_evidence_id")
    return candidates


def bound_diff(world: dict) -> list[str]:
    """Name the bound fields that differ from the recorded receipt.

    Obligation-level affected-ness only: the system can prove WHICH
    obligation would rerun and WHICH identity moved, not which test
    inside the suite is affected (that needs the compiler-resolved
    closure of MNCS-TEST-P-014).
    """
    receipt = world.get("receipt")
    if receipt is None:
        return ["no prior evidence"]
    stored = receipt.get("bound", {})
    current = world.get("bound", {})
    fields = (
        "definition_identity",
        "subject_identity",
        "subject_fingerprint",
        "executor_identity",
        "invalidation_identity",
        "toolchain_identity",
        "inventory_identity",
        "closure_identity",
    )
    moved = [key for key in fields if stored.get(key) != current.get(key)]
    if stored.get("closure_trusted", False) is not True:
        moved.append("closure_untrusted_before")
    if current.get("closure_trusted", False) is not True:
        moved.append("closure_untrusted_now")
    if stored.get("closure_fileset") != current.get("closure_fileset"):
        moved.append("closure_fileset")
    if stored.get("repository_revision") != current.get("repository_revision"):
        moved.append("repository_revision")
    if stored.get("repository_fingerprint") != current.get("repository_fingerprint"):
        moved.append("repository_fingerprint")
    return moved


def repair_projection(receipts_dir: Path, world: dict) -> str | None:
    """Rebuild the file projection when it diverges from the Store head.

    Returns a note for the entry, or None when the projection already
    matches (or no head exists to project). Repair only ever copies
    Store -> file, so it cannot roll authority backward. Failures are
    reported, never raised: the projection is convenience, the Store
    stays authoritative.
    """
    head = world.get("receipt")
    if head is None:
        return None
    filed = world.get("file_receipt")
    if filed is not None and filed.get("evidence_id") == head.get("evidence_id"):
        return None
    history = world.get("history", [])
    parent_id = head.get("previous_evidence_id")
    parent = next(
        (item for item in history if item["evidence_id"] == parent_id), None
    )
    previous_verdict = parent.get("verdict") if parent else None
    authority_generation = world.get("authority", {}).get("generation")
    projected = {
        "schema_version": RECEIPT_SCHEMA,
        "obligation_identity": head["obligation_identity"],
        "verdict": head["verdict"],
        "bound": head["bound"],
        "verifier_identity": head["verifier_identity"],
        "selected_test_identities": head["selected_test_identities"],
        "digest": head["digest"],
        "result_sha256": head["result_sha256"],
        "artifact_dir": None,
        "previous_verdict": previous_verdict,
        "previous_evidence_id": head.get("previous_evidence_id"),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "producer": head.get("producer"),
        "evidence_id": head["evidence_id"],
        "projection_rebuilt": True,
        "store_generation": authority_generation,
    }
    try:
        write_receipt(receipts_dir, projected)
    except OSError as error:
        return f"projection repair failed ({error}); Store head remains authoritative"
    claimed = filed.get("evidence_id") if filed else None
    if claimed is None:
        return (
            f"projection rebuilt from Store head {head['evidence_id'][:12]} "
            f"(vault generation {authority_generation})"
        )
    return (
        f"stale projection repaired: file claimed {claimed[:12]}, "
        f"authority head is {head['evidence_id'][:12]}"
    )


def act_on_verdict(
    world: dict,
    verdict: dict,
    queued: bool,
    repo: Path,
    mncs: str,
    receipts_dir: Path,
    artifacts_root: Path,
    store_dir: Path,
    base_environment: dict[str, str],
    suite_timeout: float,
    max_failures: int,
    admit_store: bool,
    stats: dict,
    dry_run: bool = False,
    stores: RunStores | None = None,
) -> dict:
    obligation = world["obligation"]
    identity = obligation["identity"]
    status = verdict.get("status", "unknown")
    reason = verdict.get("reason", "unknown")
    resolved = [item for item in verdict.get("resolved_test_identities", []) if item]
    entry: dict = {
        "identity": identity,
        "status": status,
        "reason": reason,
        "action": "unresolved",
        "verdict": None,
        "verdict_source": None,
        "transition": None,
        "tests_considered": world["test_count"],
        "resolved_test_identities": resolved,
        "notes": [],
    }
    if world.get("external_execution"):
        entry.update(action="executed", verdict=verdict["verdict"],
                     evidence_id=verdict["evidence_id"], verdict_source="external")
        return entry
    if "external_error" in world:
        entry["notes"].append(world["external_error"])
    if admit_store and not dry_run:
        repair_note = repair_projection(receipts_dir, world)
        if repair_note:
            entry["notes"].append(repair_note)
    authority = world.get("authority", {})
    if authority.get("status") not in ("ok", "disabled", "empty") and status in (
        "current",
        "stale",
        "new_execution_required",
    ):
        entry["notes"].append(
            f"evidence authority {authority.get('status')}: {authority.get('detail')}"
        )
    if status == "current":
        receipt = world["presented"]
        if receipt is None:  # Native policy trusts evidence we cannot read: re-check.
            entry["notes"].append("current without a readable receipt; treating as unresolved")
            return entry
        # The verifier itself is trust base: a receipt from another producer
        # version never reuses, even when the bound world matches.
        if receipt.get("producer") != VERIFY_VERSION:
            entry["notes"].append(
                "receipt producer differs from this verifier; re-executing"
            )
            admission = world.get("selection_admission", {})
            required = (
                admission.get("required_test_identities")
                if isinstance(admission, dict) and admission.get("provable") is True
                else None
            )
            if required is None:
                entry["notes"].append("MNCS could not prove the required selection; leaving unresolved")
                return entry
            if dry_run:
                entry["action"] = "would_execute"
                entry["notes"].append("affected: verifier changed since the receipt")
                return entry
            return execute_bound_suite(
                world, entry, repo, mncs, receipts_dir, artifacts_root, store_dir,
                suite_timeout, max_failures, admit_store, stats, list(required),
                stores=stores, environment=base_environment,
            )
        # A `current` verdict carries no resolved selection (nothing to
        # execute), so the native selection application supplies both the
        # current requirement and exact receipt coverage decision.
        admission = world.get("selection_admission", {})
        required = (
            admission.get("required_test_identities")
            if isinstance(admission, dict) and admission.get("provable") is True
            else None
        )
        if required is None:
            entry["notes"].append(
                "MNCS could not prove the required selection; "
                "refusing reuse without re-execution"
            )
            return entry
        if not isinstance(admission, dict) or type(admission.get("head_matches")) is not bool:
            entry["notes"].append("native selection admission is unavailable; leaving unresolved")
            return entry
        if not admission["head_matches"]:
            entry["notes"].append(
                "MNCS found that the receipt does not cover the required selection; re-executing"
            )
            if dry_run:
                entry["action"] = "would_execute"
                entry["notes"].append("affected: test selection changed")
                return entry
            return execute_bound_suite(
                world, entry, repo, mncs, receipts_dir, artifacts_root, store_dir,
                suite_timeout, max_failures, admit_store, stats, list(required),
                stores=stores, environment=base_environment,
            )
        # The receipt consulted here is already authoritative: with
        # Store admission it is the vault head (the file is a projection
        # repaired above when divergent), and with --no-store the
        # operator explicitly accepts file authority. No cross-check
        # remains: a check that fails open on unreadable authority was
        # the P-015 hole.
        entry["store_generation"] = world.get("authority", {}).get("generation")
        entry["action"] = "would_reuse" if dry_run else "reused"
        entry["verdict"] = receipt["verdict"]
        recalled = world.get("recall") is not None
        if recalled:
            head = world.get("receipt") or {}
            entry["notes"].append(
                f"closure recall: reusing {receipt['evidence_id'][:12]} "
                f"(verdict {receipt['verdict']}) for identical semantics; "
                f"latest chronological evidence is {head.get('verdict')} "
                f"({str(head.get('evidence_id', '?'))[:12]}); not executed now"
            )
            entry["verdict_source"] = "recalled-closure"
            if head.get("verdict") != receipt["verdict"]:
                entry["transition"] = "recalled"
        elif reason == "closure_current":
            produced = receipt.get("bound", {}).get("repository_revision", "?")
            current = world["bound"].get("repository_revision", "?")
            entry["notes"].append(
                f"closure reuse: produced at {str(produced)[:12]}, "
                f"reused at {str(current)[:12]}; semantic closure identical"
            )
            entry["verdict_source"] = "reused-closure"
        else:
            entry["verdict_source"] = "reused"
        entry["digest"] = receipt.get("digest")
        entry["evidence_id"] = receipt.get("evidence_id")
        return entry
    if status in ("new_execution_required", "stale") and queued and not verdict.get(
        "deferred", False
    ):
        if dry_run:
            entry["action"] = "would_execute"
            moved = bound_diff(world)
            entry["notes"].append(f"affected: {', '.join(moved)}")
            return entry
        return execute_bound_suite(
            world, entry, repo, mncs, receipts_dir, artifacts_root, store_dir,
            suite_timeout, max_failures, admit_store, stats, resolved,
            stores=stores, environment=base_environment,
        )
    if verdict.get("deferred", False):
        entry["action"] = "deferred"
        return entry
    return entry


def run_stamp() -> str:
    # Unique across processes: timestamp alone can collide between two
    # concurrent verifiers, which would interleave result.json bytes.
    return f"{time.time_ns():x}-{os.getpid():x}-{secrets.token_hex(4)}"


def execute_bound_suite(
    world: dict,
    entry: dict,
    repo: Path,
    mncs: str,
    receipts_dir: Path,
    artifacts_root: Path,
    store_dir: Path,
    suite_timeout: float,
    max_failures: int,
    admit_store: bool,
    stats: dict,
    resolved: list[str],
    environment: dict[str, str] | None = None,
    stores: RunStores | None = None,
) -> dict:
    obligation = world["obligation"]
    identity = obligation["identity"]
    executor = obligation.get("executor", {})
    kind = executor.get("kind")
    sources = executor.get("source_paths", [])
    if kind != NATIVE_KIND:
        entry["action"] = "not_executed"
        entry["notes"].append(f"executor kind {kind} is not natively executable")
        return entry
    if not isinstance(sources, list) or len(sources) != 1 or not isinstance(sources[0], str):
        entry["action"] = "not_executed"
        entry["notes"].append("native obligation has no single-source runnable binding")
        return entry
    if not resolved:
        entry["action"] = "not_executed"
        entry["notes"].append("resolved selection is empty; refusing to broaden silently")
        return entry
    artifacts_dir = artifacts_root / (
        f"{sha256_hex(identity.encode())[:16]}-{run_stamp()}"
    )
    stats["subprocesses"] += 1
    stats["suite_runs"] += 1
    execution = execute_suite(
        mncs, repo, sources[0], world["libraries"], resolved, artifacts_dir, suite_timeout
    )
    return finish_execution(
        world, entry, execution, artifacts_dir, receipts_dir, store_dir,
        mncs, repo, max_failures, admit_store, stats, resolved, stores=stores,
        environment=environment,
    )


def finish_execution(
    world: dict,
    entry: dict,
    execution: dict,
    artifacts_dir: Path,
    receipts_dir: Path,
    store_dir: Path,
    mncs: str,
    repo: Path,
    max_failures: int,
    admit_store: bool,
    stats: dict,
    resolved: list[str],
    stores: RunStores | None = None,
    environment: dict[str, str] | None = None,
) -> dict:
    obligation = world["obligation"]
    identity = obligation["identity"]
    outcome = execution.get("outcome", "unknown")
    entry["execution"] = {
        key: execution.get(key)
        for key in ("outcome", "detail", "exit_code", "result_path")
    }
    if outcome in ("pass", "fail", "unsupported"):
        result = execution["result"]
        stats["subprocesses"] += 1
        stats["digest_runs"] += 1
        try:
            digest = run_native_app(
                "test-digest-project.json",
                {
                    "schema_version": "mncs.test-digest-request/1",
                    "max_failures": min(max_failures, 2**64 - 1),
                    "result": result,
                },
                request_schema="mncs.test-digest-request/1",
                result_schema="mncs.test-digest/1",
                result_filename="digest.json",
                mncs=mncs,
                cwd=repo,
                environment=environment if environment is not None else dict(os.environ),
            )
        except (VerifyError, NativeTransportError) as error:
            entry["action"] = "unresolved"
            entry["notes"].append(f"digest failed: {error}")
            return entry
        verdict = {"pass": "PASS", "fail": "FAIL", "unsupported": "UNKNOWN"}[outcome]
        entry["coverage"] = {
            "considered": world["test_count"],
            "selected": len(resolved),
            "complete": not world["inventory_truncated"],
        }
        if world["inventory_truncated"]:
            # Native selection expresses at most 64 identities: the executed
            # subset is a useful signal but never a verdict over the whole
            # inventory. Report it, write no receipt, stay UNKNOWN.
            entry["action"] = "executed"
            entry["verdict"] = "UNKNOWN"
            entry["verdict_source"] = "executed-partial"
            entry["digest"] = digest
            entry["notes"].append(
                f"inventory truncated: executed {len(resolved)} of "
                f"{world['test_count']} tests; no receipt written"
            )
            return entry
        previous = world["receipt"]
        previous_verdict = previous.get("verdict") if previous else None
        previous_evidence_id = previous.get("evidence_id") if previous else None
        receipt = {
            "schema_version": RECEIPT_SCHEMA,
            "obligation_identity": identity,
            "verdict": verdict,
            "bound": world["bound"],
            "verifier_identity": obligation.get("executor", {}).get(
                "verifier_identity", VERIFY_VERSION
            ),
            "selected_test_identities": resolved,
            "digest": digest,
            "result_sha256": sha256_hex(canonical_json(result)),
            "artifact_dir": artifacts_dir.name,
            "previous_verdict": previous_verdict,
            "previous_evidence_id": previous_evidence_id,
            "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "producer": VERIFY_VERSION,
        }
        receipt["evidence_id"] = evidence_id_for(receipt_core(receipt))
        # Authority first, projection second: admit the evidence to the
        # vault before writing the file projection, so a crash can only
        # leave "Store committed, projection stale" (rebuildable), never
        # "projection exists, Store never committed" (unusable). A failed
        # admission never invalidates the verdict just produced; it only
        # defers future reuse of this evidence.
        if admit_store:
            # Bare admission: the envelope already carries core, lineage,
            # and producer, and the descriptor carries the digest. Typed
            # Store relations use a fixed-width taxonomy this client does
            # not forge; revisit when the relation vocabulary for test
            # evidence is defined.
            stats["store_writes"] = stats.get("store_writes", 0) + 1
            entry["store"] = admit_receipt_to_store(
                store_dir, receipt, relations=[], provenance=[], stores=stores
            )
        else:
            entry["store"] = {"status": "skipped", "detail": "store admission disabled"}
        receipt["store_admission"] = entry["store"]
        if admit_store and entry["store"]["status"] not in ("admitted", "duplicate"):
            entry["notes"].append(
                f"admission deferred ({entry['store'].get('detail')}); "
                "verdict stands, projection uncommitted"
            )
        write_receipt(receipts_dir, receipt)
        entry["action"] = "executed"
        entry["verdict"] = verdict
        entry["verdict_source"] = "executed"
        entry["digest"] = digest
        entry["evidence_id"] = receipt["evidence_id"]
        entry["previous_evidence_id"] = previous_evidence_id
        entry["store_generation"] = entry["store"].get("generation")
        if previous_verdict == "PASS" and verdict == "FAIL":
            entry["transition"] = "regression"
        elif previous_verdict == "FAIL" and verdict == "PASS":
            entry["transition"] = "fixed"
        elif previous_verdict is None:
            entry["transition"] = "new"
        else:
            entry["transition"] = "stable"
        return entry
    entry["action"] = "not_executed"
    entry["verdict"] = None
    entry["notes"].append(f"suite outcome is {outcome}: {execution.get('detail')}")
    return entry


# ---------------------------------------------------------------------------
# Report assembly and rendering.
# ---------------------------------------------------------------------------


def assemble_report(
    repository: str,
    revision: str,
    obligations: list[dict],
    entries: dict[str, dict],
    measured: dict[str, dict],
    coherence_summary: dict,
    stats: dict,
    artifacts_removed: int,
    toolchain_version: str,
    toolchain_note: str | None,
    git_note: str | None,
    max_executions: int,
    dry_run: bool,
) -> dict:
    ordered = [entries[obligation["identity"]] for obligation in obligations]
    tests_considered = sum(item["test_count"] for item in measured.values())
    summary = {
        "obligations": len(obligations),
        "tests_considered": tests_considered,
        "reused": 0,
        "reused_closure": 0,
        "reused_recalled": 0,
        "executed": 0,
        "would_reuse": 0,
        "would_execute": 0,
        "pass": 0,
        "fail": 0,
        "unknown": 0,
        "deferred": 0,
        "not_executed": 0,
        "unresolved": 0,
        "regressions": 0,
        "fixed": 0,
    }
    store = {"admitted": 0, "duplicate": 0, "skipped": 0}
    for entry in ordered:
        action = entry.get("action")
        if action == "reused":
            summary["reused"] += 1
            if entry.get("verdict_source") == "reused-closure":
                summary["reused_closure"] += 1
            elif entry.get("verdict_source") == "recalled-closure":
                summary["reused_recalled"] += 1
        elif action == "executed":
            summary["executed"] += 1
        elif action == "would_reuse":
            summary["would_reuse"] += 1
            if entry.get("verdict_source") == "reused-closure":
                summary["reused_closure"] += 1
            elif entry.get("verdict_source") == "recalled-closure":
                summary["reused_recalled"] += 1
        elif action == "would_execute":
            summary["would_execute"] += 1
        elif action == "deferred":
            summary["deferred"] += 1
        elif action == "not_executed":
            summary["not_executed"] += 1
        else:
            summary["unresolved"] += 1
        verdict = entry.get("verdict")
        if verdict == "PASS":
            summary["pass"] += 1
        elif verdict == "FAIL":
            summary["fail"] += 1
        elif verdict == "UNKNOWN" or (action in ("unresolved", "deferred", "not_executed")):
            summary["unknown"] += 1
        if entry.get("transition") == "regression":
            summary["regressions"] += 1
        if entry.get("transition") == "fixed":
            summary["fixed"] += 1
        outcome = (entry.get("store") or {}).get("status")
        if outcome in store:
            store[outcome] += 1
    if summary["fail"] > 0:
        overall = "FAIL"
    elif summary["unknown"] > 0 or summary["unresolved"] > 0 or summary["would_execute"] > 0:
        overall = "INCOMPLETE"
    else:
        overall = "PASS"
    return {
        "schema_version": REPORT_SCHEMA,
        "producer": VERIFY_VERSION,
        "repository": repository,
        "revision": revision,
        "overall": overall,
        "summary": summary,
        "coherence_summary": coherence_summary,
        "store": store,
        "stats": dict(stats),
        "artifacts_removed": artifacts_removed,
        "toolchain_version": toolchain_version,
        "toolchain_note": toolchain_note,
        "git_note": git_note,
        "max_executions": max_executions,
        "dry_run": dry_run,
        "obligations": ordered,
    }


def render_report_text(report: dict) -> str:
    summary = report["summary"]
    dry_run = report.get("dry_run", False)
    verb = "affected" if dry_run else "verify"
    lines = [
        (
            f"mncs-test {verb}: {report['repository']} @ {report['revision'][:12]} "
            f"({summary['obligations']} obligations, "
            f"{summary['tests_considered']} tests considered) -> {report['overall']}"
        ),
    ]
    if dry_run:
        lines.append(
            f"  would-reuse: {summary['would_reuse']} "
            f"({summary['reused_closure']} closure, "
            f"{summary['reused_recalled']} recalled) "
            f"· would-execute: {summary['would_execute']} "
            f"· pass: {summary['pass']} · fail: {summary['fail']} "
            f"· unknown: {summary['unknown']} · deferred: {summary['deferred']} "
            f"· unresolved: {summary['unresolved']}"
        )
    else:
        lines.append(
            f"  reused: {summary['reused']} ({summary['reused_closure']} closure, "
            f"{summary['reused_recalled']} recalled) "
            f"· executed: {summary['executed']} "
            f"· pass: {summary['pass']} · fail: {summary['fail']} "
            f"· unknown: {summary['unknown']} · deferred: {summary['deferred']} "
            f"· not-executed: {summary['not_executed']} · unresolved: {summary['unresolved']}"
        )
    if summary["regressions"] or summary["fixed"]:
        lines.append(
            f"  transitions: {summary['regressions']} regression(s), "
            f"{summary['fixed']} fixed"
        )
    for entry in report["obligations"]:
        action = entry.get("action")
        verdict = entry.get("verdict") or "—"
        source = entry.get("verdict_source") or action
        line = f"  [{action}] {entry['identity']}: {verdict} ({source})"
        if entry.get("transition") in ("regression", "fixed"):
            line += f" *** {entry['transition'].upper()} ***"
        if action in ("unresolved", "not_executed", "deferred"):
            line += f" [{entry.get('status')}/{entry.get('reason')}]"
        coverage = entry.get("coverage") or {}
        if coverage and not coverage.get("complete", True):
            line += f" [partial {coverage.get('selected')}/{coverage.get('considered')}]"
        lines.append(line)
        for note in entry.get("notes", [])[:3]:
            lines.append(f"    note: {note}")
        digest = entry.get("digest") or {}
        for failure in (digest.get("failures") or [])[:8]:
            lines.append(
                f"    FAIL {failure.get('qualified_name')} "
                f"expected={failure.get('expected')} actual={failure.get('actual')} "
                f"code={failure.get('assertion_code')} "
                f"{failure.get('source')}:{failure.get('line')}"
            )
        omitted = (digest.get("failures_omitted") or 0) if isinstance(digest, dict) else 0
        if omitted:
            lines.append(f"    ... {omitted} further failure(s) omitted (digest bound)")
    store = report.get("store", {})
    lines.append(
        f"  store: {store.get('admitted', 0)} admitted · "
        f"{store.get('duplicate', 0)} duplicate · {store.get('skipped', 0)} skipped"
    )
    stats = report.get("stats", {})
    store_opens = stats.get("store_read_opens", 0) + stats.get("store_write_opens", 0)
    lines.append(
        f"  cost: {stats.get('subprocesses', 0)} subprocesses "
        f"({stats.get('inventory_runs', 0)} inventory, {stats.get('suite_runs', 0)} suite, "
        f"{stats.get('coherence_runs', 0)} coherence, {stats.get('selection_runs', 0)} selection, "
        f"{stats.get('recall_runs', 0)} recall, "
        f"{stats.get('digest_runs', 0)} digest; {store_opens} store opens)"
    )
    return "\n".join(lines) + "\n"


def exit_code_for(report: dict) -> int:
    summary = report["summary"]
    if summary["fail"] > 0:
        return 1
    if summary["unknown"] > 0 or summary["unresolved"] > 0 or summary["would_execute"] > 0:
        return 3
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="native-first family verification")
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--mncs", default=None)
    parser.add_argument("--max-executions", type=int, default=16)
    parser.add_argument("--suite-timeout", type=float, default=600.0)
    parser.add_argument("--inventory-timeout", type=float, default=120.0)
    parser.add_argument("--max-failures", type=int, default=8)
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--report-out", type=Path, default=None)
    parser.add_argument("--no-store", action="store_true")
    parser.add_argument(
        "--changed",
        action="store_true",
        help="dry run: report which obligations are affected without executing anything",
    )
    parser.add_argument("--version", action="store_true")
    arguments = parser.parse_args(argv)
    if arguments.version:
        print(VERIFY_VERSION)
        return 0
    try:
        repo = arguments.repo.resolve()
        mncs = find_mncs(arguments.mncs, repo)
        report = verify_repository(
            repo,
            mncs=mncs,
            max_executions=arguments.max_executions,
            suite_timeout=arguments.suite_timeout,
            inventory_timeout=arguments.inventory_timeout,
            max_failures=arguments.max_failures,
            admit_store=not arguments.no_store,
            dry_run=arguments.changed,
        )
    except VerifyError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if arguments.report_out is not None:
        arguments.report_out.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    if arguments.format == "json":
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(render_report_text(report), end="")
    return exit_code_for(report)


if __name__ == "__main__":
    raise SystemExit(main())




