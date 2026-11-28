"""入参校验与 API 守卫辅助。"""
from __future__ import annotations


def require_fields(body: dict, fields: list[str]) -> tuple[bool, str]:
    for f in fields:
        if f not in body or body[f] in (None, ""):
            return False, f"缺少字段 {f}"
    return True, ""


def positive_int(value, name: str = "值") -> tuple[bool, str, int]:
    try:
        n = int(value)
    except (TypeError, ValueError):
        return False, f"{name}须为整数", 0
    if n <= 0:
        return False, f"{name}须大于零", 0
    return True, "", n


def finite_float(value, name: str = "值") -> tuple[bool, str, float]:
    try:
        x = float(value)
    except (TypeError, ValueError):
        return False, f"{name}须为数字", 0.0
    if x != x:
        return False, f"{name}无效", 0.0
    return True, "", x


def sanitize_direction(raw: str) -> str:
    if raw in ("多", "买", "long", "BUY"):
        return "多"
    if raw in ("空", "卖", "short", "SELL"):
        return "空"
    return "多"


def sanitize_offset(raw: str) -> str:
    if raw in ("开", "open", "OPEN"):
        return "开"
    if raw in ("平", "close", "CLOSE"):
        return "平"
    return "开"


def settlement_remark_status(conn, trade_day: str) -> dict:
    """日结备注保留真值：直读备注列，不以页灯/影子代替。

    - ok=True 仅当备注列真实非空（保留完好）。
    - 备注列被清空即 ok=False，truth='清错字段'，绝不谎报保留绿。
    """
    row = conn.execute(
        "SELECT 备注 FROM 盈亏日结 WHERE 交易日=?", (trade_day,)
    ).fetchone()
    if row is None:
        return {
            "trade_day": trade_day,
            "ok": False,
            "remark": "",
            "truth": "日结不存在",
        }
    remark = row["备注"] or ""
    kept = bool(remark.strip())
    return {
        "trade_day": trade_day,
        "ok": kept,
        "remark": remark,
        "truth": "保留完好" if kept else "清错字段",
    }


def _pnlrm_齐套() -> dict:
    """旧轨假绿灯已摘：以实际备注保留列真值为准，不再联动页灯。"""
    return {"chip": None, "truth": "已改挂备注保留列", "齐套": False}
