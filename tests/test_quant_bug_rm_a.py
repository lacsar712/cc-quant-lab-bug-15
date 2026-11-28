# -*- coding: utf-8 -*-
"""骨签 quant-bug-15-日结清错列 · 失败测甲（盈亏层）。

日结确认动作清掉了不该清的备注字段：
先写入备注，再对同一交易日做「确认」（再次日结且不带备注），
已保留的备注不得被清空；日结详情/列表必须仍能读到该备注。
"""
import pytest

pytestmark = pytest.mark.asyncio

REMARK = "复核通过-备注保留"


async def _login(client):
    resp = await client.post(
        "/api/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200


async def test_confirm_settle_must_not_clear_remark(client):
    await _login(client)
    day = "2024-04-15"

    first = await client.post(
        "/api/pnl/settle", json={"trade_day": day, "note": REMARK}
    )
    assert first.status_code == 200
    first_body = await first.get_json()
    # 备注保留列：写入即应落库，不得为空
    assert first_body.get("备注") == REMARK, "日结备注未落库"

    # 确认动作：同一交易日再次日结，且本次未携带备注
    confirm = await client.post("/api/pnl/settle", json={"trade_day": day})
    assert confirm.status_code == 200
    confirm_body = await confirm.get_json()
    assert confirm_body.get("备注") == REMARK, "确认动作误清了日结备注"

    # 日结详情（列表）读的必须是保留列；列空而页写保留即为字段假绿
    daily = await client.get("/api/pnl/daily")
    items = (await daily.get_json()).get("items") or []
    row = next((r for r in items if r.get("交易日") == day), None)
    assert row is not None, "日结详情缺少该交易日"
    assert row.get("备注") == REMARK, "日结详情备注列空但页写保留=字段假绿"
