"""Metric packs: a dataset is routed to the methods that fit its shape."""

from __future__ import annotations

import pytest

from crosscheck.metrics import SAAS_PACK, WAREHOUSE_PACK, UnsupportedDataset, pack_for


def test_warehouse_dataset_selects_the_warehouse_pack():
    pack = pack_for(["orders", "order_items", "refunds"])
    assert pack is WAREHOUSE_PACK
    assert set(pack.metrics) == {"revenue", "order_count", "aov", "refund_rate"}


def test_saas_dataset_selects_the_saas_pack():
    pack = pack_for(["accounts", "subscriptions", "users"])
    assert pack is SAAS_PACK
    assert pack.metrics == ("mrr",)


def test_extra_tables_do_not_break_routing():
    assert pack_for(["orders", "order_items", "refunds", "users", "notes"]) is WAREHOUSE_PACK


def test_unknown_dataset_is_rejected_with_a_helpful_message():
    with pytest.raises(UnsupportedDataset) as error:
        pack_for(["widgets"])
    message = str(error.value)
    assert "widgets" in message
    assert "warehouse needs" in message and "saas needs" in message
