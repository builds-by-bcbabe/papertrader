import json

from papertrader import trade


class FakeClient:
    sent = []

    def account(self): return {"equity": "100000", "cash": "60000", "last_equity": "100000"}
    def orders_since(self, _): return []
    def positions(self): return []
    def clock(self): return {"is_open": True}
    def latest_ask(self, sym): return 300.0

    def submit(self, *a):
        FakeClient.sent.append(a)
        return {"id": "paper-1"}


def setup(tmp_path, monkeypatch, proposals):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"watchlist": ["VTI"]}))
    (tmp_path / "data").mkdir()
    (tmp_path / "data/proposals.json").write_text(json.dumps(proposals))
    monkeypatch.setattr(trade, "PaperClient", FakeClient)
    monkeypatch.setattr(trade, "load_env", lambda: None)
    FakeClient.sent = []


GOOD = {"symbol": "VTI", "side": "buy", "qty": 10, "limit_price": 300.0, "reason": "Trend intact."}
TOO_BIG = {"symbol": "VTI", "side": "buy", "qty": 30, "limit_price": 300.0, "reason": "Too big."}


def test_dry_run_sends_nothing(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch, [GOOD])
    trade.main([])
    assert FakeClient.sent == []
    assert "PASSES" in capsys.readouterr().out
    assert "DRY RUN" in next((tmp_path / "journal").glob("*.md")).read_text()


def test_submit_sends_only_passing(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch, [GOOD, TOO_BIG])
    trade.main(["--submit"])
    out = capsys.readouterr().out
    assert len(FakeClient.sent) == 1 and "REJECTED BUY 30 VTI" in out
    assert FakeClient.sent[0][4:] == (276.0, 345.0)  # stop and target


def test_second_buy_counts_against_cap(tmp_path, monkeypatch, capsys):
    setup(tmp_path, monkeypatch, [GOOD, dict(GOOD, qty=7)])  # $3,000 then $2,100 -> 5.1%
    trade.main(["--submit"])
    assert len(FakeClient.sent) == 1
