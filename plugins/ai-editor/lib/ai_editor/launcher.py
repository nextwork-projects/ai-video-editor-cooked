#!/usr/bin/env python3
"""nextwork-editor: open the cooked. window, with Claude Code behind it. Stdlib only.

    nextwork-editor                 open the window (the same address every time), with a listening Claude behind it
    nextwork-editor --window-only   open the window only, never start Claude
    nextwork-editor --app           the cooked. app icon: the window, served in the background (start_app)
    install_app() / uninstall_app() the cooked. app icon (setup.py install-launcher puts it in ~/Applications)
    nextwork-editor --dry-run [--os Darwin|Linux|Windows]   print what it would run, and where
    open_claude(folder, prompt)     a Claude of its own for each new video (home.py claude_for): a new terminal window
    connect(folder)                 the home page's "Connect Claude": a new terminal with a listening Claude
    python3 launcher.py demo        self-check

`setup.py install-launcher` puts the `nextwork-editor` command on the PATH; `uninstall-launcher` takes
it off. Inside Claude Code the same thing is `/ai-editor:start`.

When the home page is already served (a Claude Code session has it open), its address opens again in
the browser, and when no Claude is listening (`home.py wait`), connect() opens one in a new terminal
window. Otherwise Claude Code starts in the library folder (library.py)
with one first prompt, PROMPT, and opens the page there, so Claude is listening behind it. The user's
permission settings apply as always: nothing is bypassed. The session gets one extra settings layer
(--settings, allow_rules): the editor's own commands run without an Allow prompt, nothing else.
"""
import json
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import askhook  # noqa: E402
import home  # noqa: E402
import library  # noqa: E402

PLUGIN = Path(__file__).resolve().parents[2]          # plugins/ai-editor
PROMPT = "/ai-editor:start open the home page"
LISTEN = "/ai-editor:start listen for jobs"   # serve --no-open + wait: takes the queued jobs, not one video
CONNECT_S = 60   # how long a connect counts as pending: the page shows "Opening Claude..." and no second terminal opens


MARK = "installed by ai-editor setup.py install-launcher"
# picks the newest version folder next to this one at run time: /plugin update adds a folder and keeps the old ones
NEWEST = ("import glob,re,sys;d=sys.argv[1];v=lambda p:[int(x) for x in re.findall(r'\\d+',p[len(d):].split('/')[1])[:3]];"
          "print(max(glob.glob(glob.escape(d)+'/*/lib/ai_editor/launcher.py'),key=v,default=''))")


def launcher_text(os_name=None, launcher=PLUGIN / "lib" / "ai_editor" / "launcher.py", py=sys.executable):
    """The nextwork-editor file. A /plugin install lives in .../ai-editor/<version>/: the sh script runs the newest
    version there, so an update never leaves the command on old code. Windows keeps the path home.py refreshes."""
    os_name = os_name or platform.system()
    if os_name == "Windows":
        return (f"@echo off\r\nrem nextwork-editor: opens cooked. {MARK}; remove with setup.py uninstall-launcher\r\n"
                f'set "L={launcher}"\r\nset "PY={py}"\r\nif not exist "%PY%" set "PY=py"\r\n'
                'if not exist "%L%" (echo cooked. moved, maybe an update. In Claude Code, say: set up the editor. & exit /b 1)\r\n'
                '"%PY%" "%L%" %*\r\n')
    launcher = Path(launcher)
    versions = launcher.parents[3] if "/.claude/plugins/" in launcher.as_posix() else None
    newest = (f"N=$(\"$PY\" -c \"{NEWEST}\" {shlex.quote(versions.as_posix())} 2>/dev/null)\n"
              '[ -n "$N" ] && L="$N"\n') if versions else ""
    return (f"#!/bin/sh\n# nextwork-editor: opens cooked. {MARK}; remove with setup.py uninstall-launcher\n"
            f"L={shlex.quote(str(launcher))}\nPY={shlex.quote(str(py))}\n[ -x \"$PY\" ] || PY=python3\n" + newest +
            'if [ ! -f "$L" ]; then echo "cooked. moved, maybe an update. In Claude Code, say: set up the editor."; exit 1; fi\n'
            'exec "$PY" "$L" "$@"\n')


APP_NAME = "cooked.app"
APP_ICON = Path(__file__).resolve().with_name("cooked.icns")


def app_script(os_name=None, launcher=PLUGIN / "lib" / "ai_editor" / "launcher.py", py=sys.executable):
    """The cooked. app's program (macOS bundle, Linux .desktop Exec): nextwork-editor --app, with the login shell's
    PATH first (an app opened from the Dock or Finder starts with a bare PATH, so ffmpeg and claude would be missing)."""
    t = launcher_text(os_name or platform.system(), launcher, py)
    t = t.replace('exec "$PY" "$L" "$@"', 'exec "$PY" "$L" --app "$@"')
    head, rest = t.split("\n", 2)[:2], t.split("\n", 2)[2]
    # interactive too: Homebrew and ~/.local/bin are often set in .zshrc, which a login shell alone skips
    # perl's alarm: a .zshrc that waits on something can never hold the app on "Opening cooked." (5 s at most)
    path = ('P=$(perl -e \'alarm 5; exec @ARGV\' "${SHELL:-/bin/zsh}" -ilc \'printf "\\n@@%s" "$PATH"\' 2>/dev/null </dev/null | sed -n "s/^@@//p" | tail -1)\n'
            'export PATH="${P:+$P:}/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"\n')
    return "\n".join(head) + "\n" + path + rest


def app_dir(os_name=None, home_dir=None):
    """Where the app icon goes: ~/Applications on a Mac (Launchpad and Spotlight list it, no admin), the user's
    applications menu on Linux. None on Windows (nextwork-editor only)."""
    os_name, home_dir = os_name or platform.system(), Path(home_dir or Path.home())
    return home_dir / "Applications" if os_name == "Darwin" else \
        home_dir / ".local" / "share" / "applications" if os_name == "Linux" else None


APP_SRC = Path(__file__).resolve().with_name("cooked.swift")


def ours(app):
    """A cooked.app this plugin made (its Resources/cooked.sh, or an older one's program, carries MARK)."""
    for f in (app / "Contents" / "Resources" / "cooked.sh", app / "Contents" / "MacOS" / "cooked"):
        try:
            if MARK in f.read_text(encoding="utf-8", errors="ignore"):
                return True
        except OSError:
            pass
    return False


def build(exe, swiftc=None):
    """Compile cooked.swift into exe (the app's own window: Dock icon, one window). Skipped when exe was already
    built from this source (a hash beside it). False when there is no Swift compiler or the build failed."""
    import hashlib
    if not APP_SRC.is_file():
        return False
    digest = hashlib.sha256(APP_SRC.read_bytes()).hexdigest()
    stamp = exe.with_name(".source")
    if exe.is_file() and stamp.is_file() and stamp.read_text(encoding="utf-8") == digest:
        return True
    swiftc = swiftc if swiftc is not None else shutil.which("swiftc")
    if not swiftc:
        return False
    tmp = exe.with_name("cooked.new")
    try:
        r = subprocess.run([swiftc, "-O", "-o", str(tmp), str(APP_SRC)], capture_output=True, timeout=600)
        ok = r.returncode == 0 and subprocess.run([str(tmp), "--check"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok:
        tmp.unlink(missing_ok=True)
        return False
    os.replace(tmp, exe)
    stamp.write_text(digest, encoding="utf-8")
    return True


def install_app(os_name=None, home_dir=None, script=None, swiftc=None, rebuild=True):
    """Put the cooked. app icon in place (app_dir). Returns its path, or None where there is no icon. A cooked.app
    another program made (no MARK in it) is left alone: None. On a Mac the app is cooked.swift built with swiftc
    (Xcode's command line tools, which Homebrew needs anyway); with none, a script that opens a browser window.
    swiftc: "" never builds (tests). rebuild False (refresh, while the page server starts): only the script and
    the plist are rewritten, never a build. A working built app is never swapped for the script."""
    os_name = os_name or platform.system()
    d = app_dir(os_name, home_dir)
    if not d:
        return None
    script = script or app_script(os_name)
    if os_name == "Linux":
        exe = d.parent / "cooked" / "cooked.sh"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_text(script, encoding="utf-8")
        exe.chmod(0o755)
        d.mkdir(parents=True, exist_ok=True)
        f = d / "cooked.desktop"
        f.write_text(f"[Desktop Entry]\nType=Application\nName=cooked.\nComment=Edit your videos with Claude ({MARK})\n"
                     f"Exec={shlex.quote(str(exe))}\nTerminal=false\nCategories=AudioVideo;Video;\n", encoding="utf-8")
        return f
    app = d / APP_NAME
    if app.exists() and not ours(app):
        return None
    exe, res = app / "Contents" / "MacOS" / "cooked", app / "Contents" / "Resources"
    exe.parent.mkdir(parents=True, exist_ok=True)
    res.mkdir(exist_ok=True)
    sh = res / "cooked.sh"   # the address of the page (--url), starting its server when none runs
    sh.write_text(script, encoding="utf-8")
    sh.chmod(0o755)
    built = lambda: exe.is_file() and exe.read_bytes()[:4] in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe")
    if rebuild and not build(exe, swiftc) and not built():   # no Swift compiler: a script that opens a browser window
        exe.with_name(".source").unlink(missing_ok=True)
        exe.unlink(missing_ok=True)
        exe.write_text(f'#!/bin/sh\n# {MARK}\nexec "$(dirname "$0")/../Resources/cooked.sh" "$@"\n', encoding="utf-8")
        exe.chmod(0o755)
    if APP_ICON.is_file():
        shutil.copyfile(APP_ICON, res / "cooked.icns")
    (app / "Contents" / "Info.plist").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>\n'
        '<key>CFBundleName</key><string>cooked.</string><key>CFBundleDisplayName</key><string>cooked.</string>\n'
        '<key>CFBundleIdentifier</key><string>ai.nextwork.cooked</string><key>CFBundleExecutable</key><string>cooked</string>\n'
        '<key>CFBundleIconFile</key><string>cooked</string><key>CFBundlePackageType</key><string>APPL</string>\n'
        '<key>CFBundleShortVersionString</key><string>1.0</string><key>LSMinimumSystemVersion</key><string>10.13</string>\n'
        '</dict></plist>\n', encoding="utf-8")
    os.utime(app)   # Finder and the Dock pick up the icon
    return app


def uninstall_app(os_name=None, home_dir=None):
    """Take the cooked. app icon away again (only one this plugin made). The path removed, or None."""
    os_name = os_name or platform.system()
    d = app_dir(os_name, home_dir)
    if not d:
        return None
    if os_name == "Linux":
        f = d / "cooked.desktop"
        if f.is_file() and MARK in f.read_text(encoding="utf-8", errors="ignore"):
            f.unlink()
            shutil.rmtree(d.parent / "cooked", ignore_errors=True)
            return f
        return None
    app = d / APP_NAME
    if app.exists() and ours(app):
        shutil.rmtree(app)
        return app
    return None


def start_app(lib, run=None, url_only=False):
    """The app icon (--app): the page in the browser, served by a process of its own that outlives this one, so it
    stays up with no Claude and no terminal. Jobs then open their own Claude (Settings: the Claude app or Terminal).
    True when a server was started, False when one already ran (its page opens again)."""
    url = home.running()
    if url:
        print(url, flush=True) if url_only else open_window(url)
        return False
    log = home.home() / "serve.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(Path(home.__file__)), "serve", "--no-open"]   # the window opens below, as an app
    if run:
        return run(cmd, lib)
    with open(log, "ab") as out:
        subprocess.Popen(cmd, cwd=str(lib), stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                         start_new_session=True)
    for _ in range(60):   # the server is up in a second or two
        url = home.running()
        if url:
            print(url, flush=True) if url_only else open_window(url)
            break
        time.sleep(0.25)
    return True


WINDOW_BROWSERS = ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium", "Arc")


def window_argv(url, os_name=None, has=None, profile=None):
    """The command that opens url as an app window of its own (no tabs, no address bar: Chrome's --app), or None
    where no such browser is installed (the default browser opens it in a tab instead). Mac only. A browser profile
    of cooked.'s own (profile): a running Chrome would otherwise take the window and leave it behind its own."""
    if (os_name or platform.system()) != "Darwin":
        return None
    has = has or (lambda n: subprocess.run(["open", "-Ra", n], capture_output=True, timeout=10).returncode == 0)
    for name in WINDOW_BROWSERS:
        try:
            if has(name):
                prof = profile or home.home().parent / "window"
                return ["open", "-na", name, "--args", f"--user-data-dir={prof}", "--no-first-run",
                        "--no-default-browser-check", "--window-size=1440,900", f"--app={url}"]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def open_window(url, os_name=None, run=None):
    """The cooked. page in a window of its own (window_argv), else a tab in the default browser."""
    argv = window_argv(url, os_name)
    try:
        if argv and (run or (lambda a: subprocess.run(a, capture_output=True, timeout=30).returncode == 0))(argv):
            return True
    except (OSError, subprocess.TimeoutExpired):
        pass
    return webbrowser.open(url)


def refresh():
    """Rewrite an installed nextwork-editor that points at another copy of the plugin (run by the newest home.py
    serve). Only files this plugin wrote (MARK); never installs one."""
    home_dir = Path.home()
    names = ["nextwork-editor.cmd"] if platform.system() == "Windows" else ["nextwork-editor"]
    dirs = [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p] + [home_dir / ".local" / "bin"]
    for d in dict.fromkeys(dirs):
        for n in names:
            f = d / n
            try:
                old = f.read_text(encoding="utf-8")
            except OSError:
                continue
            want = launcher_text()
            if MARK in old and old != want:
                with open(f, "w", encoding="utf-8", newline="") as fh:
                    fh.write(want)
    d = app_dir()   # the app icon too, when it is ours and points elsewhere
    sh = d and (d / APP_NAME / "Contents" / "Resources" / "cooked.sh" if platform.system() == "Darwin" else d.parent / "cooked" / "cooked.sh")
    try:
        if sh and MARK in sh.read_text(encoding="utf-8") and sh.read_text(encoding="utf-8") != app_script():
            install_app(rebuild=False)
    except OSError:
        pass


def allow_rules(plugin=PLUGIN):
    """The narrowest Allow rules for what the skills run: the plugin's own scripts (python3 / py / node, the path
    quoted or not), ffmpeg, ffprobe and the Remotion CLI. Never Bash on its own, never another folder."""
    root = Path(plugin).as_posix()
    own = [f"Bash({exe} {q}{root}/*)" for exe in ("python3", "py", "node") for q in ("", '"')]
    return own + ["Bash(ffmpeg *)", "Bash(ffprobe *)", "Bash(npx remotion *)"]


def installed():
    """Claude Code's installed_plugins.json "plugins" ({} when unread)."""
    from ai_editor import skillrules
    try:
        return json.loads((skillrules.claude_dir() / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))["plugins"] or {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def not_everywhere(plugins):
    """Install folders of the editor's plugins Claude Code does not load in every folder: installed for a project
    or locally only (the repo's .claude/settings.json does that), so a Claude started in the library would not
    have /ai-editor:start. The newest row of each; [] when they are installed for the user."""
    out = []
    for name in ("ai-editor", "creator-teardown"):
        rows = [r for k, v in plugins.items() if k.split("@")[0] == name and isinstance(v, list) for r in v if isinstance(r, dict)]
        if rows and not any(r.get("scope") == "user" for r in rows) and rows[-1].get("installPath"):
            out.append(rows[-1]["installPath"])
    return out


def plan(os_name=None, plugin=PLUGIN, claude=None, prompt=PROMPT, plugins=None, session=None, resume=False):
    """The Claude Code command. A plugin installed through /plugin for the user lives under ~/.claude/plugins and
    loads by itself; one installed for a project only, and a checkout of this repo, load for this session with
    --plugin-dir (a checkout's plugins/ folder, so creator-teardown comes too)."""
    os_name = os_name or platform.system()
    claude = claude or shutil.which("claude") or ("claude.exe" if os_name == "Windows" else "claude")
    # a .py stand-in (the demos' fake Claude) runs through Python: Windows cannot start a script on its own
    cmd = [sys.executable, claude] if str(claude).endswith(".py") else [claude]
    if "/.claude/plugins/" not in Path(plugin).as_posix() + "/":
        cmd += ["--plugin-dir", str(Path(plugin).parent)]
    else:
        for d in not_everywhere(installed() if plugins is None else plugins):
            cmd += ["--plugin-dir", d]
    if session:   # resume: that conversation again; else a new one under this id, so the page can name it later
        cmd += ["--resume" if resume else "--session-id", session]
    return cmd + ["--settings", json.dumps({"permissions": {"allow": allow_rules(plugin)}}), prompt]


def show(cmd, os_name):
    return subprocess.list2cmdline(cmd) if os_name == "Windows" else shlex.join(cmd)


def terminal(folder, cmd, os_name):
    """The command that opens a new terminal window running cmd in folder, or None when this computer has no
    terminal to open (Linux without x-terminal-emulator): the page then shows the command to copy."""
    if os_name == "Darwin":
        line = f"cd {shlex.quote(str(folder))} && {shlex.join(cmd)}"
        esc = line.replace("\\", "\\\\").replace('"', '\\"')   # inside an AppleScript string
        return ["osascript", "-e", f'tell application "Terminal" to do script "{esc}"',
                "-e", 'tell application "Terminal" to activate']
    if os_name == "Windows":
        # a console of its own (CREATE_NEW_CONSOLE) started in folder, so the folder is never quoted for cmd. One
        # string, not a list: a list would escape the inner quotes as \" (cmd reads them literally); cmd /k
        # strips the outer pair and runs what is inside as typed.
        return f'cmd /k "{subprocess.list2cmdline(cmd)}"'
    xte = shutil.which("x-terminal-emulator")
    if not xte:
        return None
    return [xte, "-e", "sh", "-c", f'cd {shlex.quote(str(folder))} && {shlex.join(cmd)}; exec "${{SHELL:-sh}}"']


def start(argv, folder, os_name):
    """Run terminal()'s command. True only when the window opened (as far as the OS says). AI_EDITOR_NO_REOPEN (tests,
    review.py): never."""
    if os.environ.get("AI_EDITOR_NO_REOPEN"):
        return False
    try:
        if os_name == "Darwin":   # osascript returns once Terminal has the window, non-zero when it is refused
            return subprocess.run(argv, capture_output=True, timeout=60).returncode == 0
        if os_name == "Windows":
            subprocess.Popen(argv, cwd=str(folder), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
            return True
        p = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:   # a terminal that cannot start exits at once
            return p.wait(timeout=2) == 0
        except subprocess.TimeoutExpired:
            return True
    except (OSError, subprocess.TimeoutExpired):
        return False


def open_claude(folder, prompt, os_name=None, run=start, session=None, resume=False):
    """(opened, the command as the user would type it, for the page to show when nothing opened).
    session: resume=True carries that conversation on; else the new Claude takes that id.
    run(argv, folder, os_name) -> bool; the demos pass a recorder so no real window opens."""
    os_name = os_name or platform.system()
    cmd = plan(os_name, prompt=prompt, session=session, resume=resume)
    # the window's own folders: a Terminal opened by osascript does not inherit them, so the new Claude would
    # listen on another home. Windows and x-terminal-emulator start as children and inherit them.
    pairs = [f"{k}={os.environ[k]}" for k in ("AI_EDITOR_HOME", "AI_EDITOR_LIBRARY") if os.environ.get(k)]
    if pairs and os_name != "Windows":
        cmd = ["env", *pairs] + cmd
    text = (f"cd /d {show([str(folder)], os_name)} && " if os_name == "Windows" else f"cd {show([str(folder)], os_name)} && ") \
        + show(cmd, os_name)
    argv = terminal(folder, cmd, os_name)
    return (bool(argv) and run(argv, folder, os_name)), text


_APP = {}


def desktop_app(os_name=None, run=None):
    """True when the Claude desktop app is on this computer (it opens claude:// links). Checked once per process.
    AI_EDITOR_CLAUDE_APP=1/0 overrides (tests)."""
    if os.environ.get("AI_EDITOR_CLAUDE_APP") in ("0", "1"):
        return os.environ["AI_EDITOR_CLAUDE_APP"] == "1"
    os_name = os_name or platform.system()
    if os_name in _APP:
        return _APP[os_name]
    argv = (["open", "-Ra", "Claude"] if os_name == "Darwin" else
            ["reg", "query", r"HKCU\Software\Classes\claude"] if os_name == "Windows" else None)
    try:
        ok = bool(argv) and (run or (lambda a: subprocess.run(a, capture_output=True, timeout=10).returncode == 0))(argv)
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    _APP[os_name] = ok
    return ok


def claude_in(stored=None, os_name=None, env=None):
    """Where a new video's Claude opens: "app" (a Claude desktop app session) or "terminal". The Settings choice
    (state.json "claude_in") when the app is installed; with no choice, where this Claude runs: a terminal Claude
    picks "terminal", the app's Code tab or no Claude at all (the cooked. app icon) "app". No app installed: always
    "terminal"."""
    if not desktop_app(os_name):
        return "terminal"
    if stored in ("app", "terminal"):
        return stored
    import askhook
    return "terminal" if askhook.claude_env(env).get("kind") in ("terminal", "other") else "app"


def app_link(folder, prompt):
    """The claude:// link that opens a new Code session in the desktop app, in folder, with prompt typed in its box
    (the app waits for Enter)."""
    from urllib.parse import quote, urlencode
    return "claude://code/new?" + urlencode({"folder": str(folder), "q": prompt}, quote_via=quote)


def open_app(folder, prompt, os_name=None, run=None):
    """Open app_link. True when the OS took the link. AI_EDITOR_NO_REOPEN (tests): never."""
    os_name = os_name or platform.system()
    url = app_link(folder, prompt)
    argv = ["open", url] if os_name == "Darwin" else ["cmd", "/c", "start", "", url] if os_name == "Windows" else None
    if not argv or run is None and os.environ.get("AI_EDITOR_NO_REOPEN"):
        return False
    try:
        return (run or (lambda a: subprocess.run(a, capture_output=True, timeout=30).returncode == 0))(argv)
    except (OSError, subprocess.TimeoutExpired):
        return False


def type_into(tty, text, os_name=None, run=None):
    """Type text and Enter into the Terminal tab on that tty (a Claude Code already open there takes it as a
    message). True when a Terminal tab had that tty. Terminal.app only: other apps cannot be typed into from here."""
    if (os_name or platform.system()) != "Darwin" or not tty or run is None and os.environ.get("AI_EDITOR_NO_REOPEN"):
        return False
    q = lambda x: str(x).replace("\\", "\\\\").replace('"', '\\"')
    script = (f'tell application "Terminal"\nrepeat with w in windows\nrepeat with t in tabs of w\n'
              f'if tty of t is "{q(tty)}" then\ndo script "{q(text)}" in t\nreturn "typed"\nend if\n'
              f'end repeat\nend repeat\nend tell\nreturn ""')
    try:
        out = (run or (lambda a: subprocess.run(a, capture_output=True, text=True, timeout=20).stdout))(["osascript", "-e", script])
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "typed" in (out or "")


def show_tab(tty, os_name=None, run=None):
    """Bring the Terminal tab on that tty to the front (the page's Show Claude). True when a Terminal tab had it.
    Terminal.app only, like type_into."""
    if (os_name or platform.system()) != "Darwin" or not tty or run is None and os.environ.get("AI_EDITOR_NO_REOPEN"):
        return False
    q = lambda x: str(x).replace("\\", "\\\\").replace('"', '\\"')
    script = (f'tell application "Terminal"\nrepeat with w in windows\nrepeat with t in tabs of w\n'
              f'if tty of t is "{q(tty)}" then\nset selected of t to true\nset index of w to 1\nactivate\nreturn "shown"\nend if\n'
              f'end repeat\nend repeat\nend tell\nreturn ""')
    try:
        out = (run or (lambda a: subprocess.run(a, capture_output=True, text=True, timeout=20).stdout))(["osascript", "-e", script])
    except (OSError, subprocess.TimeoutExpired):
        return False
    return "shown" in (out or "")


def connect(folder, now=None, app=False):
    """The page's "Connect Claude" and nextwork-editor: a new terminal running Claude with LISTEN, one at a time.
    app: a new session in the Claude desktop app instead (LISTEN typed in, the user presses Enter); no app link
    opened falls back to the terminal.
    (status, command to copy): "listening" (one already is), "pending" (one opened under CONNECT_S ago),
    "opened", or "manual" (no terminal opened: the command is for the user to run)."""
    if home.listening() and not (app and home.read().get("listen_kind") != "desktop"):   # a Terminal listener never spawns app sessions
        return "listening", ""
    now = now or time.time()

    def claim(d):
        if now - (d.get("connect") or 0) < CONNECT_S:
            return False
        d["connect"] = now   # the page reads it; home.py wait clears it once Claude listens
        return True
    if not home.update(claim):
        return "pending", ""
    if app:   # never a Terminal listener in its place: it would not start the app sessions (no SPAWN)
        if open_app(folder, LISTEN):
            return "opened", ""
        home.update(lambda d: d.pop("connect", None))
        return "manual", ""
    opened, text = open_claude(folder, LISTEN)
    if not opened:
        home.update(lambda d: d.pop("connect", None))
    return ("opened" if opened else "manual"), text


CONNECTED = {"listening": "Claude is already listening.", "pending": "Claude is already starting in another Terminal window.",
             "opened": "Claude is starting in a new Terminal window. It picks up what you make in the window."}


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    dry, window_only = "--dry-run" in a, "--window-only" in a
    os_name = a[a.index("--os") + 1] if "--os" in a else platform.system()
    lib = library.path(make=not dry)
    if "--app" in a:   # the cooked. app icon: the page only, kept up in the background
        if not dry:
            start_app(lib, url_only="--url" in a)   # --url: the cooked. app asks for the address and shows it itself
        return 0
    url = home.running()
    if url:
        print(f"Opening your editor...\n  Already open at {url.split('?')[0]}")
        if not dry:
            askhook.open_page(url)
        if not window_only:
            st, text = ("listening" if home.listening() else "opened", "") if dry else connect(lib)
            print("  " + CONNECTED.get(st, f"Run this in a new Terminal window so Claude picks up your jobs:\n  {text}"))
        return 0
    if window_only:   # the page alone, served from this terminal; jobs wait until a Claude listens
        serve = [sys.executable, str(Path(home.__file__)), "serve"]
        if dry:
            print(show(serve, os_name))
            return 0
        print("Opening your editor...\n  Window only: Claude is not started. Keep this terminal open while you use it.", flush=True)
        return subprocess.call(serve)
    cmd = plan(os_name)
    if dry:
        print(f"cd {show([str(lib)], os_name)}\n{show(cmd, os_name)}")
        return 0
    if not shutil.which(cmd[0]) and not Path(cmd[0]).is_file():
        print("Claude Code is not installed yet. Install it from https://claude.com/claude-code, then run this again.")
        return 1
    print(f"Opening your editor...\n  Your videos: {lib}\n  Claude Code is starting. The window opens in a moment.\n"
          "  If Claude Code asks whether you trust this folder, press the down arrow to pick \"Yes, I trust this folder\",\n"
          "  then Enter (Enter alone picks \"No, exit\"). It is your videos folder.",
          flush=True)
    os.chdir(lib)
    if os_name == "Windows":
        return subprocess.call(cmd)
    os.execvp(cmd[0], cmd)   # hand the terminal to Claude Code


def demo():
    global open_claude
    import contextlib
    import io
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="launcher_demo_"))
    os.environ["AI_EDITOR_HOME"] = str(tmp / "home")
    os.environ["AI_EDITOR_LIBRARY"] = str(tmp / "My Videos")
    # the Claude app: a session per video only where the app is installed; the link carries the folder and prompt
    os.environ["AI_EDITOR_CLAUDE_APP"] = "0"
    assert claude_in("app") == "terminal", "no app installed: always Terminal"
    os.environ["AI_EDITOR_CLAUDE_APP"] = "1"
    desk, cli = {"CLAUDE_CODE_SESSION_ID": "s", "CLAUDE_CODE_ENTRYPOINT": "claude-desktop"}, {"CLAUDE_CODE_SESSION_ID": "s"}
    assert claude_in(None, env=desk) == "app" and claude_in(None, env=cli) == "terminal", "default: where this Claude runs"
    assert claude_in("terminal", env=desk) == "terminal" and claude_in("app", env=cli) == "app", "Settings wins"
    assert claude_in(None, env={}) == "app", "opened from the app icon, no Claude: the Claude app"
    # the app icon: a bundle in ~/Applications (Mac), a .desktop entry (Linux); never someone else's cooked.app
    sc = app_script("Darwin")
    assert sc.startswith("#!/bin/sh\n") and MARK in sc and '"$L" --app "$@"' in sc and "-ilc" in sc and '/opt/homebrew/bin' in sc, sc
    app = install_app("Darwin", tmp, swiftc="")
    exe = app / "Contents" / "MacOS" / "cooked"
    assert app == tmp / "Applications" / "cooked.app" and os.access(exe, os.X_OK) and MARK in exe.read_text(encoding="utf-8")
    assert MARK in (app / "Contents" / "Resources" / "cooked.sh").read_text(encoding="utf-8"), "the page's address comes from here"
    assert "<string>cooked.</string>" in (app / "Contents" / "Info.plist").read_text(encoding="utf-8")
    assert (app / "Contents" / "Resources" / "cooked.icns").stat().st_size > 1000, "the pan icon"
    if shutil.which("swiftc") and platform.system() == "Darwin":   # the real app: its own window and Dock icon
        assert install_app("Darwin", tmp) == app and exe.read_bytes()[:4] in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"), "built"
        before = exe.stat().st_mtime_ns
        assert install_app("Darwin", tmp) == app and exe.stat().st_mtime_ns == before, "built once per source"
    assert install_app("Darwin", tmp, swiftc="") == app, "installs again over its own"
    assert uninstall_app("Darwin", tmp) == app and not app.exists()
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / "cooked").write_text("someone else's", encoding="utf-8")
    assert install_app("Darwin", tmp, swiftc="") is None and uninstall_app("Darwin", tmp) is None, "another program's cooked.app stays"
    lin = install_app("Linux", tmp)
    assert lin.name == "cooked.desktop" and "Exec=" in lin.read_text(encoding="utf-8") and uninstall_app("Linux", tmp) == lin
    assert install_app("Windows", tmp) is None, "Windows: the nextwork-editor command only"
    real_running, started = home.running, []
    home.running = lambda: None
    assert start_app(tmp, run=lambda c, f: started.append((c, f)) or True) and started[0][0][-2:] == ["serve", "--no-open"]
    w = window_argv("http://x/?t=1", "Darwin", has=lambda n: n == "Google Chrome", profile=tmp / "w")
    assert w[:4] == ["open", "-na", "Google Chrome", "--args"] and w[-1] == "--app=http://x/?t=1", "its own window, no tabs"
    assert f"--user-data-dir={tmp / 'w'}" in w, "a profile of its own, so a running Chrome cannot bury it"
    assert window_argv("u", "Darwin", has=lambda n: False) is None and window_argv("u", "Linux") is None, "else a browser tab"
    home.running = real_running
    link = app_link(Path("/lib/My Videos"), "/ai-editor:start take job video-2")
    want = "%2Flib%2FMy%20Videos" if os.sep == "/" else "%5Clib%5CMy%20Videos"   # the folder as this OS writes it
    assert link == f"claude://code/new?folder={want}&q=%2Fai-editor%3Astart%20take%20job%20video-2", link
    took = []
    assert open_app(Path("/x"), "p", "Darwin", run=lambda a: took.append(a) or True) and took[0][0] == "open", took
    assert not open_app(Path("/x"), "p", "Linux", run=lambda a: True), "Linux has no desktop app link"
    os.environ.pop("AI_EDITOR_CLAUDE_APP")
    _APP.clear()
    assert desktop_app("Darwin", run=lambda a: a[:2] == ["open", "-Ra"]) and _APP["Darwin"], "detected once, then cached"
    _APP.clear()
    for os_name in ("Darwin", "Linux", "Windows"):
        cmd = plan(os_name, plugin=Path("/repo/plugins/ai-editor"), claude="claude")
        assert cmd[:3] == ["claude", "--plugin-dir", str(Path("/repo/plugins"))] and cmd[-1] == PROMPT, cmd
        assert not any("dangerously" in c or "bypass" in c.lower() for c in cmd), "never bypass permissions"
        rules = json.loads(cmd[cmd.index("--settings") + 1])["permissions"]["allow"]
        assert "Bash(python3 /repo/plugins/ai-editor/*)" in rules and "Bash(ffmpeg *)" in rules, rules
        assert all(r.startswith("Bash(") and r != "Bash(*)" and len(r) > 12 for r in rules), "never broad Bash"
        assert set(json.loads(cmd[cmd.index("--settings") + 1])) == {"permissions"}, "only Allow rules"
        c = Path.home() / ".claude/plugins/cache/nextwork"
        rows = lambda scope: {"ai-editor@nextwork": [{"scope": scope, "installPath": str(c / "ai-editor/2.3.0")}],
                              "creator-teardown@nextwork": [{"scope": scope, "installPath": str(c / "creator-teardown/2.3.0")}]}
        cached = plan(os_name, plugin=c / "ai-editor/2.3.0", claude="claude", plugins=rows("user"))
        assert "--plugin-dir" not in cached, cached
        # installed for the cloned repo only: the library is another folder, so the session loads both itself
        proj = plan(os_name, plugin=c / "ai-editor/2.3.0", claude="claude", plugins=rows("project"))
        assert proj[1:5] == ["--plugin-dir", str(c / "ai-editor/2.3.0"), "--plugin-dir", str(c / "creator-teardown/2.3.0")], proj
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            assert main(["--dry-run", "--os", os_name]) == 0
        lines = o.getvalue().splitlines()
        q = '"' if os_name == "Windows" else "'"
        assert lines[0] == f"cd {q}{library.path(make=False)}{q}" and lines[1].endswith(f"{q}{PROMPT}{q}"), lines
        print(f"{os_name:<8} {lines[0]}  &&  {lines[1]}")
    assert not (tmp / "My Videos").exists(), "a dry run makes nothing"
    # a Claude of its own for a new video: the window it would open, per OS (recorded, never run)
    for os_name in ("Darwin", "Windows", "Linux"):
        ran = []
        opened, text = open_claude(Path("/lib/My Videos"), "/ai-editor:start take job video-2", os_name,
                                   run=lambda w, f, o: ran.append((w, f)) or True)
        assert "take job video-2" in text and "My Videos" in text, text
        if ran:
            assert opened and len(ran) == 1
            w, f = ran[0]
            flat = w if isinstance(w, str) else " ".join(w)
            assert "take job video-2" in flat and (os_name == "Windows" or "My Videos" in flat), flat
            assert os_name != "Darwin" or w[0] == "osascript", w
            assert os_name != "Windows" or (w.startswith('cmd /k "') and "My Videos" not in w and text.startswith("cd /d ")), (w, text)
        else:
            assert os_name == "Linux" and not opened and not shutil.which("x-terminal-emulator"), "no terminal: copy it"
        print(f"{os_name:<8} new Claude: {text}")
        assert open_claude(Path("/lib/My Videos"), "x", os_name, run=lambda w, f, o: False)[0] is False, "nothing opened"
    # a page already served: its address opens again, Claude Code is not started a second time
    opened, real = [], (home.running, askhook.open_page)
    home.running, askhook.open_page = (lambda: "http://127.0.0.1:47821/?t=x"), opened.append
    try:
        o = io.StringIO()
        with contextlib.redirect_stdout(o):
            assert main(["--window-only"]) == 0   # Claude's side is checked below, with the terminal faked
        assert opened == ["http://127.0.0.1:47821/?t=x"] and "Already open at http://127.0.0.1:47821/" in o.getvalue()
        assert "t=x" not in o.getvalue(), "the token is not printed"
    finally:
        home.running, askhook.open_page = real
    # "Connect Claude": the start prompt and the narrow settings layer, one terminal at a time (recorded, never run)
    real_open, ran = open_claude, []
    open_claude = lambda f, p: real_open(f, p, "Darwin", run=lambda w, fo, o: ran.append(w) or True)
    try:
        st, text = connect(tmp)
        assert st == "opened" and len(ran) == 1 and text.endswith(shlex.quote(LISTEN)), (st, text)
        script = ran[0][2]   # osascript -e '<the Terminal script>'
        assert LISTEN in script and "Bash(python3 " in script and "Bash(ffmpeg *)" in script and "Bash(*)" not in script, script
        os.environ["AI_EDITOR_HOME"] = str(tmp / "home")
        assert " && env " + shlex.quote(f"AI_EDITOR_HOME={tmp / 'home'}") + " " in open_claude(tmp, LISTEN)[1], "the new Claude uses the window's home"
        assert "dangerously" not in script and "bypass" not in script.lower(), "never bypass permissions"
        ran.clear()
        assert connect(tmp) == ("pending", "") and not ran, "no second terminal while one is pending"
        assert connect(tmp, now=time.time() + CONNECT_S + 1)[0] == "opened" and len(ran) == 1, "retry after the minute"
        home.update(lambda d: d.pop("connect", None))
        (home.home() / ".listening").write_text("sess-A", encoding="utf-8")
        ran.clear()
        assert connect(tmp) == ("listening", "") and not ran, "one is listening: nothing opens"
        # nextwork-editor with the window open: Claude only when nobody listens, never with --window-only
        home.running, askhook.open_page = (lambda: "http://127.0.0.1:47821/?t=x"), (lambda u: None)
        for args, listen, want, n in (([], True, "already listening", 0), (["--window-only"], False, None, 0),
                                       ([], False, "starting in a new Terminal", 1)):
            home.update(lambda d: d.pop("connect", None))
            (home.home() / ".listening").unlink(missing_ok=True)
            if listen:
                (home.home() / ".listening").write_text("sess-A", encoding="utf-8")
            ran.clear()
            o = io.StringIO()
            with contextlib.redirect_stdout(o):
                assert main(args) == 0
            assert len(ran) == n and (want in o.getvalue() if want else "Claude" not in o.getvalue()), (args, o.getvalue())
        o = io.StringIO()
        home.running = lambda: None
        with contextlib.redirect_stdout(o):
            assert main(["--window-only", "--dry-run"]) == 0
        assert o.getvalue().strip().endswith("home.py serve") and "--settings" not in o.getvalue(), o.getvalue()
        print("connect  ok: start prompt, narrow Allow rules, one at a time, --window-only")
        if os.name != "nt":   # nextwork-editor runs the newest version folder, not the one it was installed from
            b = Path(tmp) / ".claude/plugins/cache/nextwork/ai-editor"
            for v in ("2.4.0", "2.10.0", "2.9.9-3efeb61"):
                (b / v / "lib/ai_editor").mkdir(parents=True)
                (b / v / "lib/ai_editor/launcher.py").write_text(f"print('ran {v}')", encoding="utf-8")
            f = Path(tmp) / "ne"
            f.write_text(launcher_text("Linux", b / "2.4.0/lib/ai_editor/launcher.py"), encoding="utf-8")
            out = subprocess.run(["sh", str(f)], capture_output=True, text=True).stdout.strip()
            assert out == "ran 2.10.0", out
            print("newest   ok: nextwork-editor runs the newest installed version")
    finally:
        open_claude, (home.running, askhook.open_page) = real_open, real
    shutil.rmtree(tmp, ignore_errors=True)
    print("launcher demo ok")


if __name__ == "__main__":
    if sys.argv[1:2] == ["demo"]:
        demo()
    else:
        sys.exit(main())
