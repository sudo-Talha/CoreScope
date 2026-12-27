#!/usr/bin/env python3
"""CoreScope: a terminal system monitor. Run: python3 corescope.py"""
import argparse
import curses
import locale
import os
import platform
import psutil
import socket
import time
from dataclasses import dataclass
from dataclasses import dataclass, field

__version__ = "0.1.0"

@dataclass
class Proc:
    pid: int
    name: str
    user: str
    cpu: float
    memory: int  # resident bytes
    threads: int = 0
    status: str = ""


@dataclass
class Snapshot:
    cores: list
    memory: tuple  # (used, total) bytes
    swap: tuple
    processes: list
    host: str = ""
    uptime: float = 0
    load: tuple = None
    freq: float = None  # MHz
    temp: float = None  # Celsius
    cached: int = None
    disk: tuple = (0, 0)
    net: tuple = (0, 0)  # (received, sent) bytes per second
    io: tuple = (0, 0)  # (read, written) bytes per second
    battery: tuple = None  # (percent, plugged in)

    @property
    def cpu(self):
        return sum(self.cores) / len(self.cores) if self.cores else 0.0


def clean(text):
    """Stop control characters in process names from corrupting the screen."""
    return "".join(c if c.isprintable() else "?" for c in text or "?")


def optional(read):
    """Not every system exposes every sensor or counter."""
    try:
        return read()
    except (AttributeError, OSError, RuntimeError, psutil.Error):
        return None


def temperature():
    sensors = optional(lambda: psutil.sensors_temperatures()) or {}
    for name in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
        if sensors.get(name):
            return max(s.current for s in sensors[name])
    return None


def processes():
    result = []
    fields = ["name", "username", "cpu_percent", "memory_info",
              "num_threads", "status"]
    for proc in psutil.process_iter(fields):
        if proc.pid == 0:  # the Windows idle process is not a real process
            continue
        info = proc.info
        memory = info["memory_info"]
        result.append(Proc(
            proc.pid, clean(info["name"]), clean(info["username"]),
            info["cpu_percent"] or 0.0, memory.rss if memory else 0,
            info["num_threads"] or 0, info["status"] or "?"))
    return result


def details(pid):
    """Extra facts about the selected process only, as they are costly."""
    try:
        proc = psutil.Process(pid)
        with proc.oneshot():
            started = time.strftime("%Y-%m-%d %H:%M",
                                    time.localtime(proc.create_time()))
            parent = proc.ppid()
            try:
                command = " ".join(proc.cmdline()) or proc.name()
            except psutil.Error:
                command = "(command line needs more permission)"
        return f"started {started} · parent {parent}", clean(command)
    except psutil.Error:
        return "process has exited", ""


class Sampler:
    """Keeps the previous counters so that rates can be calculated."""

    def __init__(self):
        self.host = f"{socket.gethostname()} · {platform.system()} {platform.release()}"
        self.last = None
        self.sample()  # the first CPU reading is always zero

    def sample(self):
        now = time.monotonic()
        net = optional(psutil.net_io_counters)
        io = optional(psutil.disk_io_counters)
        counters = (net.bytes_recv if net else 0, net.bytes_sent if net else 0,
                    io.read_bytes if io else 0, io.write_bytes if io else 0)
        if self.last:
            then, old = self.last
            rates = [max(a - b, 0) / max(now - then, 0.001)
                     for a, b in zip(counters, old)]
        else:
            rates = [0, 0, 0, 0]
        self.last = now, counters
        ram, swap = psutil.virtual_memory(), psutil.swap_memory()
        disk = optional(lambda: psutil.disk_usage(os.path.abspath(os.sep)))
        freq = optional(psutil.cpu_freq)
        battery = optional(lambda: psutil.sensors_battery())
        return Snapshot(
            psutil.cpu_percent(percpu=True),
            (ram.total - ram.available, ram.total), (swap.used, swap.total),
            processes(), self.host, time.time() - psutil.boot_time(),
            optional(lambda: psutil.getloadavg()),
            freq.current if freq else None, temperature(),
            getattr(ram, "cached", None),
            (disk.used, disk.total) if disk else (0, 0),
            tuple(rates[:2]), tuple(rates[2:]),
            (battery.percent, battery.power_plugged) if battery else None)


SORTS = {"c": "cpu", "m": "memory", "p": "pid", "n": "name"}
BLOCKS = "▁▂▃▄▅▆▇█"
HELP = [
    "↑ ↓  PgUp PgDn   move the selection",
    "c m p n          sort by CPU, memory, PID, name",
    "/                filter by name, user or PID",
    "Esc              clear the filter",
    "Space            pause or resume",
    "k                terminate the process (asks first)",
    "q                quit",
    "",
    "Press any key to close",
]


@dataclass
class State:
    sort: str = "cpu"
    query: str = ""
    typing: bool = False
    paused: bool = False
    help: bool = False
    selected: int = None  # a PID, so the highlight follows the process
    confirm: int = None
    message: str = ""
    top: int = 0
    history: list = field(default_factory=list)
    downloads: list = field(default_factory=list)
    detail: tuple = ("", "")


def human(size):
    for unit in ("B", "K", "M", "G"):
        if size < 1024:
            return f"{size:.0f}{unit}" if unit in "BK" else f"{size:.1f}{unit}"
        size /= 1024
    return f"{size:.1f}T"


def visible(processes, state):
    query = state.query.lower()
    rows = [p for p in processes
            if query in f"{p.name} {p.user} {p.pid}".lower()]
    descending = state.sort in ("cpu", "memory")
    return sorted(rows, key=lambda p: p.name.lower() if state.sort == "name"
                  else getattr(p, state.sort), reverse=descending)


def selected_index(rows, state):
    for index, proc in enumerate(rows):
        if proc.pid == state.selected:
            return index
    return 0


def handle_key(key, state, rows):
    """Apply a key press. Returns "quit", "kill" or None."""
    if state.help:
        state.help = False
    elif state.confirm is not None:
        if key == "y":
            return "kill"
        state.confirm, state.message = None, "Cancelled"
    elif state.typing:
        if key == "enter":
            state.typing = False
        elif key == "esc":
            state.typing, state.query = False, ""
        elif key == "backspace":
            state.query = state.query[:-1]
        elif len(key) == 1 and key.isprintable():
            state.query += key
    elif key == "q":
        return "quit"
    elif key in SORTS:
        state.sort = SORTS[key]
    elif key == "/":
        state.typing = True
    elif key == "esc":
        state.query = ""
    elif key == " ":
        state.paused = not state.paused
    elif key == "?":
        state.help = True
    elif rows:
        index = selected_index(rows, state)
        step = {"up": -1, "down": 1, "pageup": -10, "pagedown": 10}.get(key)
        if step:
            index = max(0, min(len(rows) - 1, index + step))
            state.selected, state.message = rows[index].pid, ""
        elif key == "k":
            state.selected = state.confirm = rows[index].pid
    return None


def level(percent):
    return "good" if percent < 60 else "warn" if percent < 85 else "bad"


def meter(put, y, x, width, label, percent, detail):
    bar = max(width - len(label) - len(detail) - 2, 4)
    filled = round(bar * min(percent, 100) / 100)
    put(y, x, label, "bold")
    put(y, x + len(label) + 1, "█" * filled, level(percent))
    put(y, x + len(label) + 1 + filled, "░" * (bar - filled), "dim")
    put(y, x + len(label) + bar + 2, detail, "text")


def graph(values, width, rows, ceiling):
    """Turn a history into lines of block characters, newest on the right."""
    values = [0] * (width - len(values[-width:])) + values[-width:]
    levels = [min(int(v / ceiling * rows * 8 + 0.99), rows * 8) for v in values]
    lines = []
    for row in range(rows - 1, -1, -1):
        cells = [min(max(level - row * 8, 0), 8) for level in levels]
        lines.append("".join(BLOCKS[c - 1] if c else " " for c in cells))
    return lines


def duration(seconds):
    minutes = int(seconds) // 60
    days, hours = minutes // 1440, minutes // 60 % 24
    return (f"{days}d " if days else "") + f"{hours}h {minutes % 60}m"


def box(put, y, x, height, width, title, note=""):
    put(y, x, "╭" + "─" * (width - 2) + "╮", "dim")
    for line in range(y + 1, y + height - 1):
        put(line, x, "│", "dim")
        put(line, x + width - 1, "│", "dim")
    put(y + height - 1, x, "╰" + "─" * (width - 2) + "╯", "dim")
    put(y, x + 2, f" {title} ", "title")
    if note:
        put(y, x + width - len(note) - 4, f" {note} ", "text")


def draw(screen, snap, state, styles):
    height, width = screen.getmaxyx()

    def put(y, x, text, style="text"):
        if 0 <= y < height and 0 <= x < width:
            try:
                screen.addstr(y, x, text[:width - x], styles[style])
            except Exception:  # curses raises after writing the last cell
                pass

    screen.erase()
    if width < 80 or height < 24:
        put(0, 0, "Enlarge the window to at least 80×24")
        put(1, 0, "Press q to quit", "dim")
        return

    put(0, 1, "◆ CoreScope", "title")
    put(0, 14, f"{snap.host} · up {duration(snap.uptime)}", "dim")
    status = "❚❚ paused" if state.paused else "● live"
    if snap.battery:
        percent, plugged = snap.battery
        status = f"{'⚡' if plugged else 'battery'} {percent:.0f}%   {status}"
    put(0, width - len(status) - 2, status, "warn" if state.paused else "good")

    # CPU: history on the left, one meter per core on the right
    core_rows = max(5, min(8, height // 5))
    cpu_height = core_rows + 3
    facts = []
    if snap.freq:
        facts.append(f"{snap.freq / 1000:.2f} GHz")
    if snap.temp is not None:
        facts.append(f"{snap.temp:.0f}°C")
    if snap.load:
        facts.append("load " + " ".join(f"{v:.2f}" for v in snap.load))
    box(put, 1, 0, cpu_height, width, "CPU", " · ".join(facts))
    split = width // 2
    meter(put, 2, 2, split - 3, "Total", snap.cpu, f"{snap.cpu:5.1f}%")
    # scale the graph to recent activity so that light loads stay visible
    ceiling = min(100, max(10, max(state.history[-(split - 3):] + [0]) * 1.25))
    put(3, 2, f"history · top of graph = {ceiling:.0f}%", "dim")
    for i, line in enumerate(graph(state.history, split - 3, core_rows - 1, ceiling), 1):
        put(3 + i, 2, line, "accent")
    columns = max(1, (len(snap.cores) + core_rows) // (core_rows + 1))
    columns = min(columns, (width - split - 1) // 18)
    cell = (width - split - 2) // columns
    shown = snap.cores[:columns * (core_rows + 1)]
    per_column = -(-len(shown) // columns) if shown else 1
    for i, percent in enumerate(shown):
        meter(put, 2 + i % per_column, split + 1 + i // per_column * cell,
              cell - 1, f"C{i:<2}", percent, f"{percent:3.0f}%")
    if len(shown) < len(snap.cores):
        put(cpu_height, split, f" +{len(snap.cores) - len(shown)} cores ", "dim")

    # Memory and storage beside network activity
    top = 1 + cpu_height
    box(put, top, 0, 6, split, "Memory & disk")
    for i, (label, (used, total)) in enumerate((
            ("RAM ", snap.memory), ("Swap", snap.swap), ("Disk", snap.disk))):
        percent = 100 * used / total if total else 0
        meter(put, top + 1 + i, 2, split - 4, label, percent,
              f"{percent:3.0f}%  {human(used):>6}/{human(total):<6}")
    free = f"Available {human(snap.memory[1] - snap.memory[0])}"
    if snap.cached is not None:
        free += f" · cached {human(snap.cached)}"
    put(top + 4, 2, free[:split - 4], "dim")

    right = width - split
    box(put, top, split, 6, right, "Network & I/O")
    down, up = snap.net
    put(top + 1, split + 2, f"↓ {human(down)}/s", "good")
    put(top + 1, split + right // 2, f"↑ {human(up)}/s", "accent")
    peak = max(state.downloads[-(right - 4):] + [1024])
    for i, line in enumerate(graph(state.downloads, right - 4, 2, peak)):
        put(top + 2 + i, split + 2, line, "good")
    read, written = snap.io
    put(top + 4, split + 2,
        f"Disk read {human(read)}/s · write {human(written)}/s", "dim")

    # Processes
    top += 6
    rows = visible(snap.processes, state)
    index = selected_index(rows, state)
    state.selected = rows[index].pid if rows else None
    box_height = height - top - 1
    running = sum(p.status == "running" for p in snap.processes)
    threads = sum(p.threads for p in snap.processes)
    box(put, top, 0, box_height, width, "Processes",
        f"{len(rows)}/{len(snap.processes)} shown · {running} running · {threads} threads")
    room = box_height - 5
    state.top = max(0, min(state.top, len(rows) - room, index))
    state.top = max(state.top, index - room + 1)

    def row(cells):
        return "{:>7} {:<10.10} {:>6} {:>5} {:>7} {:>4} {:<8.8} {}".format(*cells)

    heads = ["PID", "USER", "CPU%", "MEM%", "MEM", "THR", "STATE", "NAME"]
    column = {"pid": 0, "cpu": 2, "memory": 4, "name": 7}[state.sort]
    heads[column] += "▾" if state.sort in ("cpu", "memory") else "▴"
    put(top + 1, 1, row(heads).ljust(width - 2)[:width - 2], "header")
    for line, p in enumerate(rows[state.top:state.top + room], top + 2):
        share = 100 * p.memory / snap.memory[1] if snap.memory[1] else 0
        text = row([p.pid, p.user, f"{p.cpu:.1f}", f"{share:.1f}",
                    human(p.memory), p.threads, p.status, p.name])
        style = "selected" if p.pid == state.selected else "text"
        put(line, 1, text.ljust(width - 2)[:width - 2], style)
    if not rows:
        put(top + 2, 2, "No matching processes. Press Esc to clear.", "dim")
    about, command = state.detail
    bottom = top + box_height - 3
    put(bottom, 2, f"PID {state.selected} · {about}"[:width - 4] if rows else "", "accent")
    put(bottom + 1, 2, command[:width - 4], "dim")

    if state.confirm is not None:
        footer, style = f"Terminate PID {state.confirm}? (y/N)", "bad"
    elif state.typing or state.query:
        cursor = "_" if state.typing else "   (Esc clears)"
        footer, style = f"Filter: {state.query}{cursor}", "accent"
    elif state.message:
        footer, style = state.message, "warn"
    else:
        footer = "↑↓ move  / filter  c m p n sort  space pause  k kill  ? help  q quit"
        style = "dim"
    put(height - 1, 1, footer, style)

    if state.help:
        left, first = (width - 56) // 2, (height - len(HELP) - 2) // 2
        for i, text in enumerate([""] + HELP + [""]):
            put(first + i, left, f"   {text}".ljust(56), "header")


KEYS = {curses.KEY_UP: "up", curses.KEY_DOWN: "down",
        curses.KEY_PPAGE: "pageup", curses.KEY_NPAGE: "pagedown",
        curses.KEY_BACKSPACE: "backspace", "\x7f": "backspace",
        "\b": "backspace", "\n": "enter", "\r": "enter", "\x1b": "esc"}


def make_styles():
    names = ("good", "warn", "bad", "accent")
    styles = {"text": curses.A_NORMAL, "bold": curses.A_BOLD,
              "dim": curses.A_DIM, "title": curses.A_BOLD,
              "header": curses.A_REVERSE | curses.A_BOLD,
              "selected": curses.A_REVERSE,
              **{name: curses.A_BOLD for name in names}}
    if curses.has_colors():
        curses.use_default_colors()
        colors = (curses.COLOR_GREEN, curses.COLOR_YELLOW,
                  curses.COLOR_RED, curses.COLOR_CYAN)
        for number, (name, color) in enumerate(zip(names, colors), 1):
            curses.init_pair(number, color, -1)
            styles[name] = curses.color_pair(number)
        styles["title"] |= styles["accent"]
        styles["selected"] |= styles["accent"]
    return styles


def terminate(process):
    try:
        process.terminate()  # psutil refuses if the PID has been reused
        return f"Sent terminate signal to PID {process.pid}"
    except psutil.NoSuchProcess:
        return "That process has already exited"
    except psutil.AccessDenied:
        return "Permission denied for that process"


def run(screen, interval):
    try:
        curses.curs_set(0)
    except curses.error:
        pass
    screen.timeout(100)
    styles, state = make_styles(), State()
    sampler = Sampler()
    time.sleep(0.2)
    snap, due, target, shown = None, 0.0, None, None
    while True:
        if snap is None or (not state.paused and time.monotonic() >= due):
            snap = sampler.sample()
            state.history = (state.history + [snap.cpu])[-500:]
            state.downloads = (state.downloads + [snap.net[0]])[-500:]
            shown = None
            due = time.monotonic() + interval
        draw(screen, snap, state, styles)
        if state.selected != shown:  # selection moved or data refreshed
            shown = state.selected
            state.detail = details(shown) if shown else ("", "")
            draw(screen, snap, state, styles)
        screen.refresh()
        try:
            raw = screen.get_wch()
        except curses.error:  # no key within the timeout
            continue
        key = KEYS.get(raw, raw if isinstance(raw, str) else "")
        action = handle_key(key, state, visible(snap.processes, state))
        if action == "quit":
            return
        if action == "kill":
            state.message = terminate(target) if target else "Process is gone"
            state.confirm, due = None, 0.0
        elif key == "k" and state.confirm is not None:
            try:
                target = psutil.Process(state.confirm)
            except psutil.Error:
                target = None


def seconds(text):
    value = float(text)
    if not 0.2 <= value <= 60:
        raise argparse.ArgumentTypeError("must be between 0.2 and 60")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="corescope", description="A friendly terminal system monitor.")
    parser.add_argument("-i", "--interval", type=seconds, default=1.0,
                        help="seconds between updates (default: 1)")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    locale.setlocale(locale.LC_ALL, "")
    try:
        curses.wrapper(run, args.interval)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
