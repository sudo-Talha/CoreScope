<div align="center">

<img src="packaging/corescope.svg" width="96" alt="CoreScope icon">

# CoreScope

**See what your computer is doing, right in your terminal.**

[![Tests](https://github.com/sudo-Talha/CoreScope/actions/workflows/tests.yml/badge.svg)](https://github.com/sudo-Talha/CoreScope/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/sudo-Talha/CoreScope)](https://github.com/sudo-Talha/CoreScope/releases/latest)
![Python](https://img.shields.io/badge/python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-orange)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![CoreScope running on a ThinkPad](docs/screenshot.png)

</div>

## ✨ Features

- 🧠 **CPU:** per-core meters, history graph, clock speed, temperature and load
- 💾 **Memory and disk:** RAM, swap, cache and disk usage
- 🌐 **Network and I/O:** live download, upload, read and write speeds
- 📋 **Processes:** sort, filter and inspect the full command
- 🛑 **Safe kill:** always asks before terminating a process
- ⏸️ **Pause and help** built in

Sensor readings appear only where your system reports them.

## 📦 Install

### 🐧 Ubuntu and Debian

1. Download the `.deb` file from the [latest release](https://github.com/sudo-Talha/CoreScope/releases/latest).
2. Install it from the folder you saved it in:

```bash
sudo apt install ./corescope_0.2.0_all.deb
```

3. Open **CoreScope** from your app menu, or type `corescope` in a terminal.

Dependencies are installed automatically. Maximize the window for the best view.

To remove it: `sudo apt remove corescope`

### 🪟 Windows

Download `CoreScope.exe` from the [latest release](https://github.com/sudo-Talha/CoreScope/releases/latest) and run it. No Python needed. Temperature readings are not available on Windows, and the file is unsigned, so SmartScreen may warn you.

## ⌨️ Controls

| Key | Action |
|-----|--------|
| `↑` `↓`, `PgUp` `PgDn` | Move the selection |
| `c` `m` `p` `n` | Sort by CPU, memory, PID or name |
| `/` | Filter processes |
| `Esc` | Clear the filter |
| `Space` | Pause or resume |
| `k` | Terminate the selected process |
| `?` | Help |
| `q` | Quit |

## 🛠️ Development

Built with Python, `curses` and [psutil](https://github.com/giampaolo/psutil).

```bash
sudo apt install python3-psutil
python3 corescope.py                          # run
python3 -m unittest discover -s tests -t .    # test
sh build_deb.sh                               # package into dist/
```

## 👤 About the author

**M. Talha** ([@sudo-Talha](https://github.com/sudo-Talha))

Student developer who loves computers and makes them do interesting things with Python, C and C++.

## 📄 License

[MIT](LICENSE) © 2026 M. Talha

---

<div align="center">If CoreScope is useful to you, consider giving it a ⭐</div>
