from moteinspelaren import tray


def test_notifications_show_only_the_date():
    assert tray.label("2026-12-20_2012") == "20 dec"
    assert tray.processed_text("2026-05-03_0900", True) == "Dokumenten från mötet 3 maj är klara."
    assert "stannade" in tray.processed_text("2026-05-03_0900", False)
    assert "3 maj" in tray.reminder_text("2026-05-03_0900")


def test_hourly_housekeeping_deletes_and_reminds(monkeypatch):
    from types import SimpleNamespace

    from moteinspelaren import retention

    calls = []
    monkeypatch.setattr(retention, "purge_expired", lambda: calls.append("purge"))
    monkeypatch.setattr(retention, "reminders_due", lambda: ["2026-12-20_2012"])
    api = SimpleNamespace(_window=SimpleNamespace(native=None))
    icon = tray.Tray(api)
    monkeypatch.setattr(icon, "notify", lambda text, meeting_id=None: calls.append(meeting_id))
    icon._housekeeping()
    assert calls == ["purge", "2026-12-20_2012"]
