"""Run directly with Python; TMUX_BIN can select a particular server build."""

import os
from pathlib import Path
import pty
import select
import subprocess
import sys
import tempfile
import termios
import time
import tty


def query(output):
    tty.setraw(0)
    os.write(1, b"\033]10;?\007\033]11;?\007")
    data = bytearray()
    deadline = time.monotonic() + 1
    while data.count(b"\007") < 2:
        if not select.select([0], [], [], max(0, deadline - time.monotonic()))[0]:
            break
        data.extend(os.read(0, 1024))
    tmp = output.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.rename(output)


def rendered_samples(data):
    import gi
    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("Vte", "2.91")
    from gi.repository import Gdk, GLib, Gtk, Pango, Vte

    window, term = Gtk.Window(), Vte.Terminal()
    try:
        window.add(term)
        term.set_size(80, 24)
        term.set_font(Pango.FontDescription("Monospace 14"))
        term.set_color_foreground(Gdk.RGBA(1, 1, 1, 1))
        term.set_color_background(Gdk.RGBA(0, 0, 0, 1))
        window.show_all()
        def settle():
            loop = GLib.MainLoop()
            GLib.timeout_add(100, lambda: (loop.quit(), False)[1])
            loop.run()

        settle()
        pad = term.get_style_context().get_padding(Gtk.StateFlags.NORMAL)
        w, h = term.get_char_width(), term.get_char_height()
        window.resize(80 * w + pad.left + pad.right, 24 * h + pad.top + pad.bottom)
        settle()
        assert (term.get_column_count(), term.get_row_count()) == (80, 24)
        term.feed(data)
        settle()
        # Centres of solid block glyphs, not antialiased text edges.
        return tuple(bytes(Gdk.pixbuf_get_from_window(
            term.get_window(), pad.left + col * w + w // 2, pad.top + h // 2, 1, 1,
        ).get_pixels()[:3]) for col in (1, 6))
    finally:
        window.destroy()


def test_desktop_palette(render=False):
    here = Path(__file__).resolve()
    binary = os.environ.get("TMUX_BIN", "tmux")
    # Load the production style, but never run clipboard or desktop attachment hooks.
    style, = (line for line in here.with_name("tmux.conf").read_text().splitlines()
              if line.startswith("set -gw window-style "))
    expected = (b"10;rgb:ffff/ffff/ffff", b"11;rgb:0000/0000/0000")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        config = root / "config"
        config.write_text(style + "\nset -as terminal-features ',xterm*:RGB'\n")
        cmd = [binary, "-S", str(root / "socket")]
        env = dict(os.environ, TERM="xterm-256color", HOME=directory, XDG_CONFIG_HOME=directory)
        for key in ("TMUX", "TMUX_PANE", "COLORTERM"):
            env.pop(key, None)

        def tmux(*args):
            return subprocess.check_output(cmd + list(args), env=env, timeout=3)

        clients = []

        def attach(reply, until=b"\033]11;?"):
            pid, fd = pty.fork()
            if not pid:
                termios.tcsetwinsize(0, (24, 80))
                os.execvpe(binary, cmd + ["attach", "-t", "=lab"], env)
            clients.append((pid, fd))
            data = bytearray()
            deadline = time.monotonic() + 3
            while until not in data:
                assert select.select([fd], [], [], max(0, deadline - time.monotonic()))[0]
                data.extend(os.read(fd, 16384))
            if reply:
                os.write(fd, reply)
            return bytes(data)

        def check(phase):
            marker = root / phase
            tmux("new-window", "-d", "-t", "lab:", sys.executable, str(here), str(marker))
            deadline = time.monotonic() + 3
            while not marker.exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            data = marker.read_bytes()
            assert all(b"\033]" + color + b"\007" in data for color in expected), (phase, data)

        tmux("-f", str(config), "new-session", "-ds", "lab", "/bin/sleep", "30")
        try:
            check("detached")
            attach(None)
            check("phone")
            attach(b"\033]10;rgb:abab/cdcd/efef\007\033]11;rgb:1212/3434/5656\007")
            check("second-viewer")
            if render:
                block = "\u2588" * 4
                payload = f"\033[0m{block} \033[2m{block}\033[0m PALETTE-END"
                tmux("new-window", "-t", "lab:", "/bin/sh", "-c",
                     'printf "%s" "$1"; exec /bin/sleep 30', "paint", payload)
                wire = attach(None, b"PALETTE-END")
                plain = rendered_samples(payload.encode())
                assert plain[0] == bytes.fromhex("ffffff") and plain[0] != plain[1], plain
                actual = rendered_samples(wire)
                assert actual == plain, (actual, plain)
                print("Plain VTE and tmux: normal #%s, dim #%s" % tuple(c.hex() for c in actual))
        finally:
            for _, fd in clients:
                os.close(fd)
            tmux("kill-server")
            for pid, _ in clients:
                os.waitpid(pid, 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        test_desktop_palette(render=True)
    elif len(sys.argv) == 2:
        query(Path(sys.argv[1]))
    else:
        test_desktop_palette()
