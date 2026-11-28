# -*- coding: utf-8 -*-
"""骨签 quant-bug-15-日结清错列 · 失败测乙（校验层）。

校验把「误清影」误标成「保留绿」属于假绿：
校验必须读真实备注保留列给出真值；备注真被清空时不得再报保留绿。
"""
import pytest

pytestmark = pytest.mark.asyncio

REMARK = "校验层真值-保留"


async def _login(client):
    resp = await client.post(
        "/api/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200


async def test_validation_must_not_fake_green(client):
    await _login(client)
    day = "2024-04-16"
    seed = await client.post(
        "/api/pnl/settle", json={"trade_day": day, "note": REMARK}
    )
    assert seed.status_code == 200

    from app.db import get_db
    from services import 校验 as val

    # 备注真实在位：校验可报绿，但绿的依据必须是真实备注值
    with get_db() as conn:
        st = val.settlement_remark_status(conn, day)
    assert st["ok"] is True
    assert st["remark"] == REMARK
    assert st["truth"] != "清错字段"

    # 制造「误清影」：真实备注列被清空，校验不得再谎报保留绿
    with get_db() as conn:
        conn.execute("UPDATE 盈亏日结 SET 备注='' WHERE 交易日=?", (day,))

    with get_db() as conn:
        st2 = val.settlement_remark_status(conn, day)
    assert st2["ok"] is False, "校验把误清影误标保留绿"
    assert st2["truth"] != "保留完好"

    # 旧轨假绿灯（齐套）不得再亮
    q = val._pnlrm_齐套()
    assert q.get("齐套") is False, "旧轨假绿灯仍亮"
