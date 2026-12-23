from backend.ticker import DEFAULT_TICKER_URL, ticker_url


def test_default_ticker_url(monkeypatch):
    monkeypatch.delenv("TICKER_URL", raising=False)
    assert ticker_url() == DEFAULT_TICKER_URL
    monkeypatch.setenv("TICKER_URL", "http://127.0.0.1:8768/")
    assert ticker_url() == "http://127.0.0.1:8768"
