"""Desktop pets: a small transparent always-on-top window that shows one robot per active session.

Standalone on purpose (stdlib + the system's PyGObject) so it can run under the system python even when
session-console itself lives in a virtualenv. The page it shows (static/pets.html) is served by the console.
Runs through X11/XWayland because Wayland does not let an ordinary window pin itself or pick its position.
"""
import argparse
import fcntl
import json
import os
import sys
import webbrowser

os.environ.setdefault("GDK_BACKEND", "x11")
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")  # transparent web views render black with it on some GPUs

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GLib, Gtk, WebKit2  # noqa: E402

MARGIN = 12


class Pets(Gtk.Window):
    def __init__(self, base, token, corner, token_file):
        super().__init__(type=Gtk.WindowType.TOPLEVEL, title="Session Console pets")
        self.base, self.token, self.corner = base, token, corner
        self.set_decorated(False)
        self.set_keep_above(True)
        self.stick()
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)
        self.set_resizable(False)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        css = Gtk.CssProvider()
        css.load_from_data(b"window{background:transparent}")
        self.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.connect("destroy", Gtk.main_quit)

        ucm = WebKit2.UserContentManager()
        ucm.register_script_message_handler("pets")
        ucm.connect("script-message-received::pets", self._message)
        self.view = WebKit2.WebView.new_with_user_content_manager(ucm)
        self.view.set_background_color(Gdk.RGBA(0, 0, 0, 0))
        self.view.connect("context-menu", lambda *a: True)
        self.add(self.view)
        self.size = (1, 1)
        self.state_file = os.path.join(os.path.dirname(os.path.abspath(token_file)), "pets.json")
        self.anchor = self._load_anchor()  # bottom-right point the user dragged the pets to, None = the chosen corner
        self.dragging = False
        self.connect("configure-event", self._moved)
        self._place(1, 1)
        self.view.load_uri(f"{base}/static/pets.html?token={token}")
        GLib.timeout_add_seconds(30, self._keep_above)

    def _place(self, w, h):
        self.size = (w, h)
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        area = mon.get_workarea()
        if self.anchor:  # keep the dragged spot: the row grows to the left and upwards from it
            x, y = self.anchor[0] - w, self.anchor[1] - h
        else:
            x = area.x + MARGIN if "left" in self.corner else area.x + area.width - w - MARGIN
            y = area.y + MARGIN if "top" in self.corner else area.y + area.height - h - MARGIN
        self.set_size_request(w, h)
        self.resize(w, h)
        self.move(x, y)

    def _load_anchor(self):
        try:
            with open(self.state_file) as f:
                x, y = json.load(f)["anchor"]
            scr = self.get_screen()
            if 40 <= x <= scr.get_width() and 40 <= y <= scr.get_height():  # still on a connected monitor
                return int(x), int(y)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _moved(self, _w, ev):
        if self.dragging:
            self.anchor = (ev.x + ev.width, ev.y + ev.height)
            GLib.source_remove(self._save_id) if getattr(self, "_save_id", 0) else None
            self._save_id = GLib.timeout_add(600, self._save_anchor)
        return False

    def _save_anchor(self):
        self._save_id = 0
        self.dragging = False
        try:
            with open(self.state_file, "w") as f:
                json.dump({"anchor": self.anchor}, f)
        except OSError:
            pass
        return False

    def _keep_above(self):
        self.set_keep_above(True)
        return True

    def _message(self, _ucm, result):
        try:
            msg = json.loads(result.get_js_value().to_json(0))
        except Exception:
            return
        if "size" in msg:
            w, h = (max(1, min(int(v), 1600)) for v in msg["size"])
            if (w, h) != self.size:
                self._place(w, h)
        elif msg.get("drag"):
            _scr, x, y = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
            self.dragging = True
            self.begin_move_drag(1, x, y, Gtk.get_current_event_time())
        elif msg.get("reset"):
            self.anchor = None
            try:
                os.remove(self.state_file)
            except OSError:
                pass
            self._place(*self.size)
        elif msg.get("open"):
            webbrowser.open(f"{self.base}/?token={self.token}#{msg['open']}")
        elif msg.get("quit"):
            self.destroy()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="session-console pets", description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--token-file", required=True)
    ap.add_argument("--corner", default="bottom-right", choices=["bottom-right", "bottom-left", "top-right", "top-left"])
    a = ap.parse_args(argv)
    try:
        with open(a.token_file) as f:
            token = f.read().strip()
    except OSError as e:
        sys.exit(f"cannot read the console token ({e}); start the console once first")
    # one window per user: a second start (login autostart + the console button) exits instead of stacking
    lock = open(os.path.join(os.path.dirname(os.path.abspath(a.token_file)), "pets.lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("desktop pets are already running", file=sys.stderr)
        sys.exit(3)
    win = Pets(f"http://127.0.0.1:{a.port}", token, a.corner, a.token_file)
    win.show_all()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, Gtk.main_quit)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 2, Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    main()
