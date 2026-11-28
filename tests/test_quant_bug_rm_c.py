# -*- coding: utf-8 -*-
"""骨签 quant-bug-15-日结清错列 · 争用失败测（并发）。

确认与读日结并发互盖：
一侧反复「确认」日结，另一侧反复读日结详情，保留备注不得被互相覆盖。
"""
import threading

import pytest

pytestmark = pytest.mark.asyncio

REMARK = "并发保留-不得互盖"
DAY = "2024-04-17"


async def _login(client):
    resp = await client.post(
        "/api/login", json={"username": "admin", "password": "123456"}
    )
    assert resp.status_code == 200


async def test_concurrent_confirm_and_read_do_not_clobber_remark(client):
    await _login(client)
    seed = await client.post(
        "/api/pnl/settle", json={"trade_day": DAY, "note": REMARK}
    )
    assert seed.status_code == 200
    assert (await seed.get_json()).get("备注") == REMARK

    from app.db import get_db
    from services import 盈亏 as pnl

    seen: list[str] = []
    errors: list[Exception] = []

    def confirmer():
        try:
            for _ in range(12):
                with get_db() as conn:
                    pnl.generate_daily_settlement(conn, DAY)
        except Exception as exc:  # noqa: BLE001 - 争用失败要显式暴露
            errors.append(exc)

    def reader():
        try:
            for _ in range(12):
                with get_db() as conn:
                    row = next(
                        (
                            x
                            for x in pnl.list_daily_pnl(conn, limit=80)
                            if x["交易日"] == DAY
                        ),
                        None,
                    )
                    if row is not None:
                        seen.append(row.get("备注"))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [
        threading.Thread(target=confirmer),
        threading.Thread(target=reader),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, errors
    assert seen, "并发读侧未读到日结"
    assert all(v == REMARK for v in seen), f"确认与读并发互盖备注: {seen}"

    with get_db() as conn:
        final = next(
            (x for x in pnl.list_daily_pnl(conn, limit=80) if x["交易日"] == DAY),
            None,
        )
    assert final is not None
    assert final.get("备注") == REMARK
