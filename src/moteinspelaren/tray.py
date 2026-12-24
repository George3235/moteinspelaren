"""The icon in the taskbar's notification area, Ctrl+Alt+M and Windows notifications.

Built on Windows' own NotifyIcon (through pythonnet, which pywebview already
uses) and RegisterHotKey, so no new package is needed (beslut 2026-12-21;
pystray is LGPL). Notifications never contain names or meeting text, only dates.

Menu clicks and the hotkey are handed to the page (window.trayAction), so they do
exactly what the buttons in the window do, with the choices made there.
"""

import ctypes
import json
import logging
import threading
from ctypes import wintypes
from datetime import datetime

from moteinspelaren import retention

log = logging.getLogger(__name__)

HOTKEY_TEXT = "Ctrl+Alt+M"
MONTHS = "jan feb mar apr maj jun jul aug sep okt nov dec".split()
VIOLET = (86, 69, 212)
RED = (204, 51, 51)
HOUSEKEEPING_EVERY_S = 3600


def label(meeting_id: str) -> str:
    """'2026-12-20_2012' -> '20 dec'. Only the date: notifications show no names."""
    day = datetime.strptime(meeting_id[:10], "%Y-%m-%d")
    return f"{day.day} {MONTHS[day.month - 1]}"


def processed_text(meeting_id: str, ok: bool) -> str:
    if ok:
        return f"Dokumenten från mötet {label(meeting_id)} är klara."
    return f"Bearbetningen av mötet {label(meeting_id)} stannade. Ljudet finns kvar."


def reminder_text(meeting_id: str) -> str:
    return (
        f"Anteckningarna och transkriptet från mötet {label(meeting_id)} raderas om "
        "högst 3 dagar. Exportera det du vill spara."
    )


def attach(api) -> None:
    """Called by webview.start() on its own thread once the window exists."""
    try:
        api._window.events.shown.wait(30)  # the native window does not exist before that
        Tray(api).start()
    except Exception as error:  # the app still works without the icon
        log.error("tray icon failed: %s", type(error).__name__)


class Tray:
    def __init__(self, api):
        self.api = api
        self.window = api._window
        self.form = self.window.native
        self.icon = None
        self.quitting = False
        self.last_meeting = None  # opened when a notification is clicked

    def start(self) -> None:
        from System import Action

        self.form.Invoke(Action(self._build))
        self.window.events.closing += self._closing
        self.api._on_processed = self._processed
        self.api._on_stopped = self.notify
        threading.Thread(target=self._hotkey_loop, daemon=True).start()

    # --- Built on the window's own thread --------------------------------------

    def _build(self) -> None:
        import clr

        clr.AddReference("System.Windows.Forms")
        clr.AddReference("System.Drawing")
        from System.Windows.Forms import ContextMenuStrip, NotifyIcon, Timer

        self.idle_icon, self.recording_icon = _dot(*VIOLET), _dot(*RED)
        self.icon = NotifyIcon()
        self.icon.Icon = self.idle_icon
        self.icon.Text = "Mötesinspelaren"
        self.icon.ContextMenuStrip = ContextMenuStrip()
        self.icon.ContextMenuStrip.Opening += lambda sender, args: self._fill_menu()
        self.icon.MouseClick += self._clicked
        self.icon.BalloonTipClicked += lambda sender, args: self._later(self._open_last)
        self.icon.Visible = True
        self._fill_menu()

        self.timer = Timer()
        self.timer.Interval = 1000
        self.timer.Tick += lambda sender, args: self._tick()
        self.ticks = 0
        self.timer.Start()
        self._later(self._housekeeping)

    def _fill_menu(self) -> None:
        state = self.api.recording_state()
        items = self.icon.ContextMenuStrip.Items
        items.Clear()
        self._item("Visa Mötesinspelaren", self._show)
        items.Add("-")
        if state["aktiv"]:
            self._item("Fortsätt" if state["pausad"] else "Paus", lambda: self._page("pause"))
            if not state["pausad"]:
                self._item("Känslig punkt", lambda: self._page("sensitive"))
            self._item("Stoppa", lambda: self._page("stop"))
        else:
            self._item(f"Spela in   {HOTKEY_TEXT}", lambda: self._page("start"))
        items.Add("-")
        self._item("Avsluta", self._quit)

    def _item(self, text: str, action) -> None:
        item = self.icon.ContextMenuStrip.Items.Add(text)
        item.Click += lambda sender, args: self._later(action)

    def _clicked(self, sender, args) -> None:
        from System.Windows.Forms import MouseButtons

        if args.Button == MouseButtons.Left:
            self._later(self._show)

    def _tick(self) -> None:
        # Shows in the icon whether a recording is running, also when the window is hidden.
        state = self.api.recording_state()
        recording = state["aktiv"] and not state["pausad"]
        self.icon.Icon = self.recording_icon if recording else self.idle_icon
        if state["aktiv"]:
            minutes = int(state["sekunder"] // 60)
            word = "Pausad" if state["pausad"] else "Spelar in"
            self.icon.Text = f"Mötesinspelaren – {word}, {minutes} min"
        else:
            self.icon.Text = "Mötesinspelaren"
        self.ticks += 1
        if self.ticks % HOUSEKEEPING_EVERY_S == 0:
            self._later(self._housekeeping)

    # --- Off the window's thread: may wait on it -----------------------------

    def _later(self, action) -> None:
        # Menu and timer events run on the window's thread; evaluate_js waits on that
        # same thread, so the work goes to a thread of its own.
        threading.Thread(target=action, daemon=True).start()

    def _page(self, action: str) -> None:
        def shown_if_failed(failed):  # the promise's value: True when start failed
            if failed is True:
                self._later(self._show)

        self.window.evaluate_js(f"window.trayAction({json.dumps(action)})", shown_if_failed)

    def _show(self) -> None:
        self.window.show()
        self.window.restore()

    def _open_last(self) -> None:
        self._show()
        if self.last_meeting:
            self.window.evaluate_js(f"window.trayAction('open', {json.dumps(self.last_meeting)})")

    def notify(self, text: str, meeting_id: str | None = None) -> None:
        from System import Action
        from System.Windows.Forms import ToolTipIcon

        self.last_meeting = meeting_id
        none = getattr(ToolTipIcon, "None")  # "None" is a Python keyword
        self.form.Invoke(
            Action(lambda: self.icon.ShowBalloonTip(5000, "Mötesinspelaren", text, none))
        )

    def _processed(self, meeting_id: str, ok: bool) -> None:
        self.notify(processed_text(meeting_id, ok), meeting_id)

    def _housekeeping(self) -> None:
        # Every hour while the app runs, also hidden in the tray (PLAN.md asks for daily).
        retention.purge_expired()
        for meeting_id in retention.reminders_due():
            self.notify(reminder_text(meeting_id), meeting_id)

    def _closing(self):
        if self.quitting or not self.api.is_busy():
            self._dispose()
            return True
        self._later(self.window.hide)
        self._later(
            lambda: self.notify(
                "Mötesinspelaren arbetar vidare i bakgrunden. Ikonen finns här nere till höger."
            )
        )
        return False  # cancels the close

    def _quit(self) -> None:
        self.quitting = True
        if self.api.recording_state()["aktiv"]:
            self.api.stop()  # the recording is saved; "Försök igen" finishes the processing
        self.window.destroy()

    def _dispose(self) -> None:
        from System import Action

        def remove():
            self.timer.Stop()
            self.icon.Visible = False
            self.icon.Dispose()

        self.form.BeginInvoke(Action(remove))

    # --- Ctrl+Alt+M ------------------------------------------------------------

    def _hotkey_loop(self) -> None:
        user32 = ctypes.windll.user32
        mod_alt, mod_control, mod_norepeat, wm_hotkey = 0x1, 0x2, 0x4000, 0x312
        if not user32.RegisterHotKey(None, 1, mod_alt | mod_control | mod_norepeat, ord("M")):
            self.notify(f"{HOTKEY_TEXT} används redan av ett annat program och fungerar inte.")
            return
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == wm_hotkey:
                self._later(lambda: self._page("hotkey"))


def _dot(red: int, green: int, blue: int):
    """A filled circle with a white centre, drawn at start so no icon file is needed."""
    from System.Drawing import Bitmap, Color, Graphics, Icon, SolidBrush
    from System.Drawing.Drawing2D import SmoothingMode

    bitmap = Bitmap(32, 32)
    graphics = Graphics.FromImage(bitmap)
    graphics.SmoothingMode = SmoothingMode.AntiAlias
    graphics.FillEllipse(SolidBrush(Color.FromArgb(red, green, blue)), 2, 2, 28, 28)
    graphics.FillEllipse(SolidBrush(Color.White), 11, 11, 10, 10)
    return Icon.FromHandle(bitmap.GetHicon())
