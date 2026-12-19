#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (c) 2026 The SMS GC TNRP contributors.
"""Graphical launcher for the Yu-Gi-Oh! The Falsebound Kingdom port.

Pick your disc (ISO, NKit ISO, or the 7z/zip it came in), set it up once
(renderer, host and the lifted game, all built into ../work), then PLAY.
Resolution, full screen, vertical sync, volume and the performance overlay
are Eye of Providence settings: the launcher writes them to the renderer's
settings files in ../work/eop/user before each start; the in-game F1 menu
changes the same files.

  launcher.py            open the window
  launcher.py --check    print what is ready and what is missing (no window)
"""
import json
import re
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("FBK_WORK") or ROOT.parent / "work")
sys.path.insert(0, str(ROOT / "scripts"))
import fbkdisc  # noqa: E402

SETTINGS = WORK / "launcher-settings.json"
EOP_USER = WORK / "eop" / "user"
REPO_URL = "https://github.com/thebabyhippo303/Yu-Gi-Oh-The-Falsebound-Kingdom-Timed-Bring-Up"
DEFAULTS = {"disc": "", "scale": 2, "fullscreen": False, "vsync": False, "overlay": True, "volume": 100}
SCALES = [(1, "1x  640 x 480 (original)"), (2, "2x  1280 x 960"), (3, "3x  1920 x 1440"),
          (4, "4x  2560 x 1920"), (5, "5x  3200 x 2400"), (6, "6x  3840 x 2880")]
CONTROLS = [
    ("Keyboard", "GameCube"),
    ("Arrow keys", "Control stick  (move the cursor, choose)"),
    ("X", "A  (confirm, command, attack)"),
    ("Z", "B  (cancel, back)"),
    ("C / S", "X / Y  (item / info)"),
    ("D", "Z  (save on the campaign map, icon mode)"),
    ("Q / W", "L / R  (escape / defend in battle)"),
    ("I / J / K / L", "C-stick  (camera)"),
    ("T / F / G / H", "D-pad"),
    ("Return", "Start  (start battle, skip)"),
    ("F1 / Escape", "Renderer menu: video, audio, controls, saves"),
    ("F3", "Performance overlay"),
    ("F11", "Full screen"),
]
LAUNCH_TIP = ("On the campaign map, Start begins the battle and Z saves to the memory card. In battle, A attacks "
              "with the highlighted monster. A controller works too.")


def load_settings():
    s = dict(DEFAULTS)
    try:
        s.update(json.loads(SETTINGS.read_text()))
    except (OSError, ValueError):
        pass
    if not s.get("disc"):  # the disc setup.sh staged, as run.sh uses it
        staged = sorted([*(WORK / "disc").glob("*.iso"), *(WORK / "disc").glob("*.gcm")])
        if staged:
            s["disc"] = str(staged[0])
    return s


def save_settings(s):
    WORK.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=2) + "\n")


def find_eop():
    cands = [os.environ.get("EOP_LIB", ""),
             # the newest downloaded release first (version order: 0.1.10 after 0.1.9)
             *sorted(map(str, WORK.glob("eye-of-providence-*-linux-x86_64/lib/libsagas_live_graphics.so")),
                     key=lambda p: [int(n) for n in re.findall(r"\d+", Path(p).parents[1].name)], reverse=True),
             str(WORK / "eye-of-providence/build/renderer/base/native/sagas/libsagas_live_graphics.so"),
             str(Path.home() / "eye-of-providence-public/build/renderer/base/native/sagas/libsagas_live_graphics.so")]
    return next((Path(c) for c in cands if c and Path(c).is_file()), None)


_core_cache = {}


def core_symbols_ok(core):
    """The lift has the Direct GX hooks (a lift without them is a stale one)."""
    key = (str(core), core.stat().st_mtime)
    if key not in _core_cache:
        try:
            out = subprocess.run(["nm", "-D", "--defined-only", str(core)], capture_output=True, text=True).stdout
            names = {line.split()[-1] for line in out.splitlines() if line.split()}
            _core_cache[key] = "nimbus_gx_stream" in names
        except OSError:
            _core_cache[key] = True  # no nm: run.sh decides
    return _core_cache[key]


def find_core():
    cores = sorted((WORK / "ppc" / "native").glob("*.so"))
    return cores[0] if cores and core_symbols_ok(cores[0]) else None


def lift_optimization():
    """The compiler optimisation of the lift in work/ppc ("O0".."O3"), or None if unknown."""
    try:
        return json.loads((WORK / "ppc" / "result.json").read_text()).get("optimization")
    except (OSError, ValueError):
        return None


def renderer_name(lib):
    for part in lib.parts:
        if part.startswith("eye-of-providence-") and part.endswith("-linux-x86_64"):
            return f"Eye of Providence {part[len('eye-of-providence-'):-len('-linux-x86_64')]} (release)"
    return f"Eye of Providence (local build: {lib.parents[5].name if len(lib.parents) > 5 else lib.parent})"


_disc_cache = {}


def check_disc(path):
    if not path:
        return False, "no disc chosen"
    p = Path(path)
    if not p.is_file():
        return False, f"{p} is missing"
    key = (str(p), p.stat().st_mtime)
    if key not in _disc_cache:
        _disc_cache[key] = fbkdisc.check(p) if fbkdisc.is_disc(p) else (False, "not a GameCube disc image")
    return _disc_cache[key]


def status(settings):
    disc_ok, disc_msg = check_disc(settings.get("disc"))
    host = ROOT / "build" / "fbk-gc"
    core, eop = find_core(), find_eop()
    return {
        "disc": (disc_ok, disc_msg),
        "renderer": (eop is not None, renderer_name(eop) if eop else "Eye of Providence not installed (Set up)"),
        "host": (host.is_file(), "built" if host.is_file() else "not built (Set up)"),
        "game": (core is not None, ("lifted: one core (main.dol and its battle modules)" if lift_optimization() == "O2"
                                    else f"lifted at -{lift_optimization() or 'O?'}, a slow build: remove work/ppc, then Set up"
                                    ) if core else
                 "an older lift: remove work/ppc, then Set up"
                 if any((WORK / "ppc" / "native").glob("*.so")) else "not lifted yet (Set up)"),
    }


def write_renderer_settings(s):
    """Merge the launcher's choices into the renderer's own settings files."""
    EOP_USER.mkdir(parents=True, exist_ok=True)

    def merge(path, values):
        cur = {}
        if path.is_file():
            for line in path.read_text().splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    cur[k] = v
        cur.update({k: str(v) for k, v in values.items()})
        path.write_text("".join(f"{k}={v}\n" for k, v in sorted(cur.items())))
    merge(EOP_USER / "settings.ini", {"scale": int(s["scale"]), "fullscreen": int(bool(s["fullscreen"])),
                                      "vsync": int(bool(s["vsync"])), "audio_volume": int(s["volume"])})
    rows = int(bool(s["overlay"]))
    merge(EOP_USER / "performance.ini", {k: rows for k in ("fps", "speed", "maximum", "load", "frametime", "vi", "resolution")})


def check_main():
    s = load_settings()
    st = status(s)
    for k, (ok, msg) in st.items():
        print(f"{k:9} {'ready' if ok else 'MISSING':8} {msg}")
    return 0 if all(ok for ok, _ in st.values()) else 1


def gui_main():
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib, Gtk, Gdk

    css = b"""
    window { background: #10131c; color: #e8ecf4; }
    .card { background: #1a1f2c; border-radius: 12px; padding: 16px; }
    .title { font-size: 20px; font-weight: 800; }
    .sub { color: #9aa4b8; }
    .ok { color: #57d38c; } .bad { color: #ff7a6b; }
    .play { background: #f5a623; color: #1a1205; font-size: 18px; font-weight: 800; border-radius: 10px; padding: 12px 28px; }
    .play:disabled { background: #4a4f5c; color: #8a90a0; }
    .ghost { background: transparent; border: 1px solid #3a4256; color: #e8ecf4; border-radius: 8px; }
    """
    prov = Gtk.CssProvider()
    prov.load_from_data(css)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    class Launcher(Gtk.Window):
        def __init__(self):
            super().__init__(title="Yu-Gi-Oh! The Falsebound Kingdom")
            self.set_default_size(760, 560)
            self.set_position(Gtk.WindowPosition.CENTER)
            self.settings = load_settings()
            self.proc = None
            self.log_path = None
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=18)
            self.add(outer)

            head = Gtk.Box(spacing=16)
            head.get_style_context().add_class("card")
            self.cover = Gtk.Image()
            head.pack_start(self.cover, False, False, 0)
            titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            t = Gtk.Label(label="Yu-Gi-Oh! The Falsebound Kingdom", xalign=0)
            t.get_style_context().add_class("title")
            sub = Gtk.Label(label="GameCube · native port · Eye of Providence renderer", xalign=0)
            sub.get_style_context().add_class("sub")
            titles.pack_start(t, False, False, 0)
            titles.pack_start(sub, False, False, 0)
            head.pack_start(titles, True, True, 0)
            self.play_btn = Gtk.Button(label="▶  PLAY")
            self.play_btn.get_style_context().add_class("play")
            self.play_btn.connect("clicked", self.on_play)
            head.pack_end(self.play_btn, False, False, 0)
            outer.pack_start(head, False, False, 0)

            body = Gtk.Box(spacing=14)
            outer.pack_start(body, True, True, 0)
            body.pack_start(self.status_card(), True, True, 0)
            body.pack_start(self.settings_card(), True, True, 0)

            self.msg = Gtk.Label(label="", xalign=0, wrap=True)
            self.msg.get_style_context().add_class("sub")
            outer.pack_start(self.msg, False, False, 0)
            self.refresh()

        # --- cards
        def status_card(self):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            card.get_style_context().add_class("card")
            lab = Gtk.Label(label="SETUP", xalign=0)
            lab.get_style_context().add_class("sub")
            card.pack_start(lab, False, False, 0)
            self.rows = {}
            grid = Gtk.Grid(column_spacing=12, row_spacing=6)
            for i, (key, name) in enumerate((("disc", "Disc"), ("renderer", "Renderer"), ("host", "Host"), ("game", "Game"))):
                grid.attach(Gtk.Label(label=name, xalign=0), 0, i, 1, 1)
                val = Gtk.Label(label="", xalign=0, wrap=True, max_width_chars=34)
                grid.attach(val, 1, i, 1, 1)
                self.rows[key] = val
            card.pack_start(grid, False, False, 0)
            btns = Gtk.Box(spacing=8)
            for label, cb in (("Choose disc…", self.on_choose), ("Set up…", self.on_setup)):
                b = Gtk.Button(label=label)
                b.get_style_context().add_class("ghost")
                b.connect("clicked", cb)
                btns.pack_start(b, False, False, 0)
            card.pack_start(btns, False, False, 4)
            more = Gtk.Box(spacing=8)
            for label, cb in (("Controls", self.on_controls), ("Saves folder", self.on_saves), ("About", self.on_about)):
                b = Gtk.Button(label=label)
                b.get_style_context().add_class("ghost")
                b.connect("clicked", cb)
                more.pack_start(b, False, False, 0)
            card.pack_end(more, False, False, 0)
            return card

        def settings_card(self):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            card.get_style_context().add_class("card")
            lab = Gtk.Label(label="SETTINGS", xalign=0)
            lab.get_style_context().add_class("sub")
            card.pack_start(lab, False, False, 0)

            row = Gtk.Box(spacing=10)
            row.pack_start(Gtk.Label(label="Internal resolution", xalign=0), True, True, 0)
            self.scale = Gtk.ComboBoxText()
            for k, text in SCALES:
                self.scale.append(str(k), text)
            self.scale.set_active_id(str(self.settings.get("scale", 2)))
            self.scale.connect("changed", lambda c: self.set("scale", int(c.get_active_id())))
            row.pack_end(self.scale, False, False, 0)
            card.pack_start(row, False, False, 0)

            for key, text in (("fullscreen", "Full screen"), ("vsync", "Vertical sync"), ("overlay", "Performance overlay (F3)")):
                row = Gtk.Box(spacing=10)
                row.pack_start(Gtk.Label(label=text, xalign=0), True, True, 0)
                sw = Gtk.Switch(active=bool(self.settings.get(key)))
                sw.connect("notify::active", lambda w, _p, k=key: self.set(k, w.get_active()))
                row.pack_end(sw, False, False, 0)
                card.pack_start(row, False, False, 0)

            row = Gtk.Box(spacing=10)
            row.pack_start(Gtk.Label(label="Volume", xalign=0), False, False, 0)
            vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
            vol.set_value(int(self.settings.get("volume", 100)))
            vol.connect("value-changed", lambda w: self.set("volume", int(w.get_value())))
            row.pack_start(vol, True, True, 0)
            card.pack_start(row, False, False, 0)

            tip = Gtk.Label(label=LAUNCH_TIP, xalign=0, wrap=True, max_width_chars=40)
            tip.get_style_context().add_class("sub")
            card.pack_end(tip, False, False, 0)
            return card

        # --- state
        def set(self, key, value):
            self.settings[key] = value
            save_settings(self.settings)

        def refresh(self):
            st = status(self.settings)
            for key, (ok, msg) in st.items():
                lab = self.rows[key]
                lab.set_text(("✓ " if ok else "✗ ") + msg)
                ctx = lab.get_style_context()
                ctx.remove_class("ok")
                ctx.remove_class("bad")
                ctx.add_class("ok" if ok else "bad")
            self.play_btn.set_sensitive(all(ok for ok, _ in st.values()) and self.proc is None)
            disc = self.settings.get("disc")
            if st["disc"][0]:
                try:
                    png, _ = fbkdisc.banner(disc)
                    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
                    loader.write(png)
                    loader.close()
                    self.cover.set_from_pixbuf(loader.get_pixbuf().scale_simple(192, 64, GdkPixbuf.InterpType.NEAREST))
                except (ValueError, KeyError, OSError, GLib.Error):
                    self.cover.clear()
            else:
                self.cover.clear()

        def note(self, text):
            self.msg.set_text(text)

        # --- actions
        def run_logged(self, title, argv, done):
            dlg = Gtk.Dialog(title=title, transient_for=self, modal=True)
            dlg.set_default_size(720, 420)
            buf = Gtk.TextBuffer()
            view = Gtk.TextView(buffer=buf, editable=False, monospace=True)
            sc = Gtk.ScrolledWindow()
            sc.add(view)
            dlg.get_content_area().pack_start(sc, True, True, 0)
            close = dlg.add_button("Close", Gtk.ResponseType.CLOSE)
            close.set_sensitive(False)
            dlg.show_all()

            def append(text):
                buf.insert(buf.get_end_iter(), text)
                view.scroll_to_iter(buf.get_end_iter(), 0, False, 0, 0)
                return False

            def worker():
                p = subprocess.Popen(argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     env=dict(os.environ, FBK_WORK=str(WORK)))
                out = []
                for line in p.stdout:
                    out.append(line)
                    GLib.idle_add(append, line)
                rc = p.wait()
                GLib.idle_add(append, f"\n{'finished' if rc == 0 else f'failed (exit {rc})'}\n")
                GLib.idle_add(close.set_sensitive, True)
                GLib.idle_add(done, rc, "".join(out))
            threading.Thread(target=worker, daemon=True).start()
            dlg.run()
            dlg.destroy()

        def on_choose(self, _b):
            dlg = Gtk.FileChooserDialog(title="Choose your Yu-Gi-Oh! The Falsebound Kingdom disc", transient_for=self, action=Gtk.FileChooserAction.OPEN)
            dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Open", Gtk.ResponseType.OK)
            f = Gtk.FileFilter()
            f.set_name("GameCube disc or archive (iso, nkit.iso, gcm, 7z, zip)")
            for pat in ("*.iso", "*.ISO", "*.gcm", "*.7z", "*.zip"):
                f.add_pattern(pat)
            dlg.add_filter(f)
            path = dlg.get_filename() if dlg.run() == Gtk.ResponseType.OK else None
            dlg.destroy()
            if not path:
                return
            if fbkdisc.is_disc(path):
                self.set("disc", path)
                ok, msg = check_disc(path)
                self.note(("Disc ready: " if ok else "Wrong disc: ") + msg)
                self.refresh()
                return

            def done(rc, out):
                lines = [l for l in out.splitlines() if l.startswith("/")]
                if rc == 0 and lines:
                    self.set("disc", lines[-1])
                self.note("Disc unpacked into the work folder." if rc == 0 else "That archive did not hold the right disc.")
                self.refresh()
            self.run_logged("Unpacking the disc", [sys.executable, "-I", str(ROOT / "scripts/fbkdisc.py"), "import", path], done)

        def on_setup(self, _b):
            argv = [str(ROOT / "scripts/setup.sh")]
            if check_disc(self.settings.get("disc"))[0]:
                argv.append(self.settings["disc"])

            def done(rc, _out):
                self.note("Set up finished." if rc == 0 else "Set up stopped; the log shows why.")
                self.refresh()
            self.run_logged("Setting up", argv, done)

        def on_play(self, _b):
            write_renderer_settings(self.settings)
            logs = WORK / "logs"
            logs.mkdir(parents=True, exist_ok=True)
            self.log_path = logs / time.strftime("run-%Y%m%d-%H%M%S.log")
            log = open(self.log_path, "w")
            self.proc = subprocess.Popen([str(ROOT / "scripts/run.sh"), self.settings["disc"]], cwd=ROOT,
                                         stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, FBK_WORK=str(WORK)))
            log.close()
            self.note("Playing… (close the game window to come back here)")
            self.refresh()
            GLib.timeout_add(500, self.poll_game)

        def poll_game(self):
            if self.proc is None or self.proc.poll() is None:
                return True
            rc = self.proc.returncode
            self.proc = None
            if rc == 0:
                self.note("Game closed.")
            else:
                tail = self.log_path.read_text(errors="replace").strip().splitlines()[-3:] if self.log_path else []
                self.note(f"The game stopped (exit {rc}). Log: {self.log_path}\n" + "\n".join(tail))
            self.refresh()
            return False

        def on_controls(self, _b):
            dlg = Gtk.Dialog(title="Controls", transient_for=self, modal=True)
            grid = Gtk.Grid(column_spacing=18, row_spacing=6, margin=16)
            for i, (k, v) in enumerate(CONTROLS):
                a = Gtk.Label(label=k, xalign=0)
                if i == 0:
                    a.get_style_context().add_class("sub")
                grid.attach(a, 0, i, 1, 1)
                b = Gtk.Label(label=v, xalign=0)
                if i == 0:
                    b.get_style_context().add_class("sub")
                grid.attach(b, 1, i, 1, 1)
            tip = Gtk.Label(label=LAUNCH_TIP, xalign=0, wrap=True, max_width_chars=60)
            grid.attach(tip, 0, len(CONTROLS), 2, 1)
            dlg.get_content_area().pack_start(grid, True, True, 0)
            dlg.add_button("Close", Gtk.ResponseType.CLOSE)
            dlg.show_all()
            dlg.run()
            dlg.destroy()

        def on_saves(self, _b):
            saves = WORK / "saves"
            saves.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(["xdg-open", str(saves)])

        def on_about(self, _b):
            dlg = Gtk.AboutDialog(transient_for=self, modal=True)
            dlg.set_program_name("Yu-Gi-Oh! The Falsebound Kingdom — native port")
            dlg.set_comments("A static recompilation of the GameCube game (GYFEA4) with Nimbus Lifter Kit 07, "
                             "drawn by Eye of Providence. No game code or assets are included: you supply your own disc.")
            dlg.set_license_type(Gtk.License.GPL_3_0_ONLY)
            dlg.set_website(REPO_URL)
            dlg.run()
            dlg.destroy()

    win = Launcher()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(check_main() if "--check" in sys.argv[1:] else gui_main())
