from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = next(
    (path for path in (ROOT.parent, *ROOT.parents) if (path / "mncs-language").is_dir()),
    ROOT.parent,
)
LANGUAGE_ROOT = WORKSPACE_ROOT / "mncs-language"
_default_mncs = LANGUAGE_ROOT / "target/release/mncs"
if not _default_mncs.is_file():
    _default_mncs = LANGUAGE_ROOT / "target/debug/mncs"
MNCS = Path(os.environ.get("MNCS_BINARY", os.environ.get("MNCS", str(_default_mncs))))

sys.path.insert(0, str(ROOT / "tools"))
import mncs_test  # noqa: E402
from mncs_test_native import run_test_inventory_filter  # noqa: E402


pytestmark = pytest.mark.skipif(
    not MNCS.is_file() or not os.access(MNCS, os.X_OK),
    reason="a built sibling MNCS executable is required",
)


def _environment() -> dict[str, str]:
    environment = dict(os.environ)
    explicit = environment.get("MNCS_STDLIB_ROOT")
    stdlib = Path(explicit) / "library" if explicit else WORKSPACE_ROOT / "mncs-stdlib/library"
    if not stdlib.is_dir():
        stdlib = LANGUAGE_ROOT / "library"
    environment["MNCS_LIBRARY_PATH"] = os.pathsep.join((str(stdlib), str(ROOT / "native")))
    return environment


def _reference(search_texts: list[str], filters: list[str]) -> list[int]:
    if not filters:
        return list(range(len(search_texts)))
    return [
        index for index, text in enumerate(search_texts)
        if any(pattern in text for pattern in filters)
    ]


def _select(tmp_path: Path, search_texts: list[str], filters: list[str]) -> dict[str, object]:
    return run_test_inventory_filter(
        search_texts,
        filters,
        mncs=str(MNCS),
        cwd=tmp_path,
        environment=_environment(),
    )


def test_native_inventory_filter_matches_independent_reference(tmp_path: Path) -> None:
    search_texts = [
        "tests.math arithmetic",
        "tests.string string_add",
        "long identity " + ("x" * 90) + "needle" + ("y" * 90),
        "caf\u00e9 operations",
        "",
    ]
    filters = ["arithmetic", "needle", "f\u00e9", "missing"]

    result = _select(tmp_path, search_texts, filters)

    assert result["selected_indices"] == _reference(search_texts, filters)
    assert result["calls"] == 1
    assert result["case_count"] == len(search_texts)
    assert result["filter_count"] == len(filters)


def test_native_inventory_filter_searches_full_long_unicode_text(
    tmp_path: Path,
) -> None:
    search_texts = [
        ("x" * 1023) + "café" + ("x" * 1023) + "café" + ("z" * 100),
        "unmatched " + ("y" * 2200),
    ]
    filters = ["café", "not-present"]

    result = _select(tmp_path, search_texts, filters)

    assert result["selected_indices"] == _reference(search_texts, filters) == [0]
    assert result["calls"] == 1
    assert result["case_count"] == 2


def test_runner_does_not_start_the_native_kernel_without_filter_terms(
    tmp_path: Path,
) -> None:
    tests = [{"id": "one"}, {"id": "two"}]
    summary: dict[str, object] = {}

    selected = mncs_test.select_tests(
        tests,
        [],
        mncs="not-invoked-without-filter-terms",
        cwd=tmp_path,
        environment={},
        timeout_seconds=1,
        selection_summary=summary,
    )

    assert selected is tests
    assert summary["status"] == "not_required"
    assert summary["calls"] == 0


def test_candidate_and_filter_matrix_keeps_inventory_order(
    tmp_path: Path,
) -> None:
    search_texts = [f"record-{index}" for index in range(65)]
    filters = [f"absent-{index}" for index in range(64)] + ["record-64"]

    result = _select(tmp_path, search_texts, filters)

    assert result["selected_indices"] == [64]
    assert result["calls"] == 1


def test_fragmented_needle_keeps_only_common_starts(tmp_path: Path) -> None:
    needle = "a" * 2047 + "é" + "z" * 2048
    texts = ["x" * 2047 + needle, needle[:2048] + "x" + needle[2048:], needle[:-1], ""]
    assert _select(tmp_path, texts, [needle])["selected_indices"] == [0]


def test_native_filter_handles_repeated_prefix(tmp_path: Path) -> None:
    assert _select(tmp_path, ["a" * 4096], ["a" * 1024])["selected_indices"] == [0]


@pytest.mark.parametrize("tests, filters, expected", [
    pytest.param(
        [{"id": "a" * 1000, "entry": ""} for _ in range(16)],
        ["a" * 899 + chr(ord("b") + i) + "b" for i in range(16)],
        [], id="endpoint-mismatch",
    ),
    pytest.param(
        [{"id": "x" * 1023 + "needle" + "y" * 1200, "entry": ""},
         {"id": "other" * 300, "entry": ""}],
        ["needle"], [0], id="long-record",
    ),
    pytest.param([{"id": "record"}], ["absent"] * 1025, [], id="many-terms"),
    pytest.param(
        [{"id": f"record-{i}", "entry": ""} for i in range(65)],
        ["record"] * 1025, list(range(65)), id="early-matches",
    ),
    pytest.param(
        [{"id": "needle" + "x" * 1025, "entry": "long_name"}],
        ["needle" + "x" * 1025], [0], id="large-filter",
    ),
    pytest.param(
        [{"id": "a" * 4096, "entry": ""}], ["a" * 500 + "b" + "a" * 523],
        [], id="dense-nonmatch",
    ),
    pytest.param([{"id": "x" * 65526, "entry": "needle"}], ["needle"], [0], id="65536"),
    pytest.param([{"id": "x" * 65527, "entry": "needle"}], ["needle"], [0], id="65537"),
])
def test_runner_filter_transport(tmp_path, tests, filters, expected):
    summary = {}
    selected = mncs_test.select_tests(
        tests, filters, mncs=str(MNCS), cwd=tmp_path, environment=_environment(),
        timeout_seconds=120, selection_summary=summary,
    )
    assert selected == [tests[i] for i in expected]
    assert summary == {
        "authority": "mncs.test.inventory_search", "mode": "substring_any",
        "status": "returned", "calls": 1, "case_count": len(tests),
        "filter_count": len(filters), "selected_count": len(expected),
    }


def test_native_inventory_filter_scans_utf8_text_at_65536_byte_bound(
    tmp_path: Path,
) -> None:
    search_text = ("€" * 21845) + "x"
    assert len(search_text.encode("utf-8")) == 65536

    result = _select(tmp_path, [search_text], ["x"])

    assert result["selected_indices"] == [0]
    assert result["calls"] == 1


def test_native_inventory_filter_matches_across_utf8_part_boundary(
    tmp_path: Path,
) -> None:
    search_text = ("x" * 4095) + "é" + ("y" * 4000)
    assert len(search_text.encode("utf-8")) == 8097

    result = _select(tmp_path, [search_text], ["xé"])

    assert result["selected_indices"] == [0]
    assert result["calls"] == 1


def test_choice_continuation_preserves_first_and_last_hits(tmp_path: Path) -> None:
    items = ["first", "absent", "last", "first last"]
    filters = ["first"] + ["missing"] * 2047 + ["last"]
    result = _select(tmp_path, items, filters)
    assert result["calls"] == 2
    assert result["selected_indices"] == [0, 2, 3]


def test_projection_preserves_nul_quotes_and_escapes(tmp_path: Path) -> None:
    pattern = 'a\x00"\\é'
    items = ["x" * 4094 + pattern, "a\\u0000", "", pattern]
    assert _select(tmp_path, items, [pattern])["selected_indices"] == [0, 3]
