"""Failing tests for debug drill 3."""

from reconcile import reconcile_ledgers


def test_amount_mismatch_and_legacy_only():
    legacy = [("a", 100), ("b", 200), ("c", 300)]
    modern = [("a", 100), ("b", 250), ("d", 400)]
    # b amount differs; c only in legacy; d only in modern
    assert reconcile_ledgers(legacy, modern) == ["b", "c", "d"]


def test_matching_rows_empty():
    assert reconcile_ledgers([("x", 1)], [("x", 1)]) == []


def test_modern_only():
    assert reconcile_ledgers([], [("z", 9)]) == ["z"]


def test_legacy_only():
    assert reconcile_ledgers([("z", 9)], []) == ["z"]


def test_discovery_order_legacy_then_modern():
    legacy = [("m", 1), ("a", 1)]
    modern = [("b", 1), ("m", 2)]
    # m mismatch first (seen in legacy), then a legacy-only, then b modern-only
    assert reconcile_ledgers(legacy, modern) == ["m", "a", "b"]
