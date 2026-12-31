"""Desktop pets: a small transparent always-on-top window that shows one robot per active session.

Standalone on purpose (stdlib + the system's PyGObject) so it can run under the system python even when
session-console itself lives in a virtualenv. The page it shows (static/pets.html) is served by the console.
Runs through X11/XWayland because Wayland does not let an ordinary window pin itself or pick its position.
"""
import argparse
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
    def __init__(self, base, token, corner):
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
        self._place(1, 1)
        self.view.load_uri(f"{base}/static/pets.html?token={token}")
        GLib.timeout_add_seconds(30, self._keep_above)

    def _place(self, w, h):
        self.size = (w, h)
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        area = mon.get_workarea()
        x = area.x + MARGIN if "left" in self.corner else area.x + area.width - w - MARGIN
        y = area.y + MARGIN if "top" in self.corner else area.y + area.height - h - MARGIN
        self.set_size_request(w, h)
        self.resize(w, h)
        self.move(x, y)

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
    win = Pets(f"http://127.0.0.1:{a.port}", token, a.corner)
    win.show_all()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, Gtk.main_quit)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 2, Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    main()
