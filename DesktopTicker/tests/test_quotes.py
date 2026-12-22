import asyncio

from backend.config import settings
from backend.plugins.quotes import _normalize_symbol, get_quote
from backend.plugins.stock_holdings import parse_holding_items, reset_holdings_cache


HOLDINGS_PAYLOAD = {
    "items": [
        {"code": "000988", "name": "华工科技", "tags": {"holding": True}},
        {"code": "002371", "name": "北方华创", "tags": {"holding": True}},
        {"code": "563300", "name": "中证2000", "tags": {"holding": True}},
        {"code": "588080", "name": "科创板50", "tags": {"holding": True}},
        {"code": "601138", "name": "工业富联", "tags": {"holding": True}},
        {"code": "600519", "name": "贵州茅台", "tags": {"holding": False, "watchlist": True}},
    ]
}


def test_normalize_a_share_and_etf_symbols():
    assert _normalize_symbol("000988") == "sz000988"
    assert _normalize_symbol("002371") == "sz002371"
    assert _normalize_symbol("300750") == "sz300750"
    assert _normalize_symbol("601138") == "sh601138"
    assert _normalize_symbol("563300") == "sh563300"
    assert _normalize_symbol("588080") == "sh588080"
    assert _normalize_symbol("sh600519") == "sh600519"


def test_parse_holding_items_keeps_only_holdings():
    rows = parse_holding_items(HOLDINGS_PAYLOAD)
    assert [item["code"] for item in rows] == ["000988", "002371", "563300", "588080", "601138"]
    assert rows[0]["name"] == "华工科技"


def test_quote_uses_stock_holdings_in_mock(monkeypatch):
    reset_holdings_cache()
    monkeypatch.setattr(settings, "quote_source", "mock")
    monkeypatch.setattr(settings, "quote_holdings_source", "stock")

    async def fake_holdings():
        return parse_holding_items(HOLDINGS_PAYLOAD)

    monkeypatch.setattr("backend.plugins.quotes.load_stock_holdings", fake_holdings)
    quote = asyncio.run(get_quote())
    assert quote["stocks_source"] == "stock"
    assert [item["name"] for item in quote["stocks"]] == [
        "华工科技",
        "北方华创",
        "中证2000",
        "科创板50",
        "工业富联",
    ]
    assert [item["symbol"] for item in quote["stocks"]] == [
        "sz000988",
        "sz002371",
        "sh563300",
        "sh588080",
        "sh601138",
    ]


def test_quote_falls_back_to_env_stocks(monkeypatch):
    reset_holdings_cache()
    monkeypatch.setattr(settings, "quote_source", "mock")
    monkeypatch.setattr(settings, "quote_holdings_source", "stock")
    monkeypatch.setattr(settings, "quote_stocks", "sh600519,sz300750,sh600036")

    async def boom():
        raise RuntimeError("stock down")

    monkeypatch.setattr("backend.plugins.quotes.load_stock_holdings", boom)
    quote = asyncio.run(get_quote())
    assert quote["stocks_source"] == "env"
    assert [item["symbol"] for item in quote["stocks"]] == ["sh600519", "sz300750", "sh600036"]
