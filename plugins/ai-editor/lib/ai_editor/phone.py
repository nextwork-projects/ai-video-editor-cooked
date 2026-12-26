"""Phone mode: the home and review pages on your own phone, through Tailscale, as a home-screen app.

    python phone.py on       turn it on, print the phone link and a QR code
    python phone.py off      turn it off
    python phone.py status

`tailscale serve` proxies https://<this computer's MagicDNS name>:<port> to the page's 127.0.0.1 port, so the
servers still listen on 127.0.0.1 only: nothing on the Wi-Fi or the internet can reach them, only devices on the
tailnet. Never `tailscale funnel` (that is the public internet).

A request through the proxy carries that Host name and Tailscale-User-Login, which tailscaled sets itself (a
client's own copy is replaced). The pages take that Host only while phone mode is on, only from this computer's
own Tailscale login (a shared tailnet's other people get 403), and the token is still required.

State: $AI_EDITOR_HOME/home/phone.json {"host", "login", "ports"}; no file = off.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

LOCAL = ("127.0.0.1", "localhost")


class Off(Exception):
    """Tailscale is missing, signed out or refused: a sentence for the page."""


def path():
    return Path(os.environ.get("AI_EDITOR_HOME", "").strip() or Path.home() / ".ai-video-editor") / "home" / "phone.json"


def cfg():
    try:
        return json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save(c):
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".part")
    tmp.write_text(json.dumps(c), encoding="utf-8")
    os.replace(tmp, p)


def cli():
    for c in (shutil.which("tailscale"), "/usr/local/bin/tailscale", "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        if c and Path(c).exists():
            return c
    raise Off("Install Tailscale on this computer and your phone, and sign in to both with the same account.")


def _ts(*args, timeout=30):
    try:
        r = subprocess.run([cli(), *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        raise Off("Tailscale did not answer. Open the Tailscale app and try again.")
    if r.returncode:
        raise Off((r.stderr or r.stdout).strip().splitlines()[-1] if (r.stderr or r.stdout).strip() else "Tailscale refused.")
    return r.stdout


def me():
    """(this computer's MagicDNS name, its Tailscale login)."""
    try:
        d = json.loads(_ts("status", "--json"))
    except ValueError:
        raise Off("Tailscale did not answer. Open the Tailscale app and try again.")
    if d.get("BackendState") != "Running":
        raise Off("Tailscale is off. Open the Tailscale app and sign in.")
    host = (d.get("Self") or {}).get("DNSName", "").rstrip(".")
    login = ((d.get("User") or {}).get(str((d.get("Self") or {}).get("UserID"))) or {}).get("LoginName")
    if not host or not login or host not in (d.get("CertDomains") or []):
        raise Off("Turn on MagicDNS and HTTPS for your tailnet in the Tailscale admin console (DNS page), then try again.")
    return host, login


def host_ok(headers, c=None):
    """The page's own address, or the phone's: the MagicDNS name through `tailscale serve`, from this computer's
    own Tailscale login, while phone mode is on. Every other Host (DNS rebinding) is refused."""
    host = (headers.get("Host") or "").split(":")[0]
    if host in LOCAL:
        return True
    c = cfg() if c is None else c
    return bool(c.get("host")) and host == c["host"] and headers.get("Tailscale-User-Login") == c.get("login")


def from_phone(headers):
    return (headers.get("Host") or "").split(":")[0] not in LOCAL and host_ok(headers)


def share(port):
    """https://<name>:<port> for a 127.0.0.1 port (the home page, or a video's review page), served once."""
    c = cfg()
    if not c.get("host"):
        raise Off("Phone mode is off.")
    port = int(port)
    if port not in c.get("ports", []):
        _ts("serve", "--bg", f"--https={port}", f"http://127.0.0.1:{port}")
        c["ports"] = c.get("ports", []) + [port]
        _save(c)
    return f"https://{c['host']}:{port}"


def phone_url(local_url):
    """A page's http://127.0.0.1:<port>/... address as the phone reaches it."""
    rest = local_url.split("://", 1)[1]
    hostport, _, tail = rest.partition("/")
    return share(hostport.rsplit(":", 1)[1]) + "/" + tail


def on(local_url):
    """Phone mode on for the home page at local_url: (the phone link, with its token)."""
    host, login = me()
    c = cfg()
    _save({"host": host, "login": login, "ports": c.get("ports", []) if c.get("host") == host else []})
    return phone_url(local_url)


def off():
    for p in cfg().get("ports", []):
        try:
            _ts("serve", f"--https={p}", "off")
        except Off:   # already gone (Tailscale reset, or a port it never served)
            pass
    path().unlink(missing_ok=True)


def qr(text):
    """The QR code's modules (rows of booleans, True = dark), from macOS CoreImage; None elsewhere."""
    try:
        import Quartz
        from Foundation import NSData
    except ImportError:
        return None
    f = Quartz.CIFilter.filterWithName_("CIQRCodeGenerator")
    b = text.encode()
    f.setValue_forKey_(NSData.dataWithBytes_length_(b, len(b)), "inputMessage")
    f.setValue_forKey_("M", "inputCorrectionLevel")
    im = f.outputImage()
    cg = Quartz.CIContext.contextWithOptions_(None).createCGImage_fromRect_(im, im.extent())
    w, h = Quartz.CGImageGetWidth(cg), Quartz.CGImageGetHeight(cg)
    bpr, bpp = Quartz.CGImageGetBytesPerRow(cg), Quartz.CGImageGetBitsPerPixel(cg) // 8
    px = bytes(Quartz.CGDataProviderCopyData(Quartz.CGImageGetDataProvider(cg)))
    return [[px[y * bpr + x * bpp] < 128 for x in range(w)] for y in range(h)]


def qr_svg(text):
    m = qr(text)
    if not m:
        return None
    n = len(m) + 4
    d = "".join(f"M{x + 2} {y + 2}h1v1h-1z" for y, r in enumerate(m) for x, v in enumerate(r) if v)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
            f'<rect width="{n}" height="{n}" fill="#fff"/><path d="{d}" fill="#000"/></svg>')


def qr_text(text):
    """Two rows per line in half blocks, for the terminal."""
    m = qr(text)
    if not m:
        return ""
    w = len(m[0]) + 4
    m = [[False] * w] * 2 + [[False, False] + r + [False, False] for r in m] + [[False] * w] * 3
    ch = {(0, 0): "█", (0, 1): "▀", (1, 0): "▄", (1, 1): " "}   # dark on a light square
    return "\n".join("".join(ch[(m[y][x], m[y + 1][x])] for x in range(w)) for y in range(0, len(m) - 1, 2))


def _home_url():
    try:
        return (path().parent / ".server").read_text(encoding="utf-8").strip()
    except OSError:
        return None


def demo():
    import tempfile
    os.environ["AI_EDITOR_HOME"] = tempfile.mkdtemp(prefix="phone_demo_")
    name, me_login = "mac.tail1.ts.net", "max@example.com"
    ran = []
    globals()["_ts"] = lambda *a, **k: ran.append(a) or ""
    globals()["me"] = lambda: (name, me_login)
    assert host_ok({"Host": "127.0.0.1:4"}) and host_ok({"Host": "localhost"})
    phone = {"Host": name + ":47821", "Tailscale-User-Login": me_login}
    assert not host_ok(phone), "phone mode off: the tailnet name is refused"
    url = on("http://127.0.0.1:47821/?t=tok")
    assert url == f"https://{name}:47821/?t=tok" and ran[-1] == ("serve", "--bg", "--https=47821", "http://127.0.0.1:47821"), (url, ran)
    assert host_ok(phone) and from_phone(phone) and not from_phone({"Host": "127.0.0.1"})
    assert not host_ok({**phone, "Tailscale-User-Login": "coworker@example.com"}), "another person on a shared tailnet"
    assert not host_ok({"Host": name}), "no login: not through tailscale serve"
    assert not host_ok({"Host": "evil.example", "Tailscale-User-Login": me_login}), "DNS rebinding"
    n = len(ran)
    assert phone_url("http://127.0.0.1:47821/x") == f"https://{name}:47821/x" and len(ran) == n, "served once"
    assert phone_url("http://127.0.0.1:50000/?t=r") == f"https://{name}:50000/?t=r" and cfg()["ports"] == [47821, 50000]
    off()
    assert ("serve", "--https=50000", "off") in ran and not path().exists() and not host_ok(phone)
    try:
        share(1)
        raise AssertionError("served while off")
    except Off:
        pass
    if sys.platform == "darwin":
        s = qr_svg("https://mac.tail1.ts.net:47821/?t=x")
        assert s and s.startswith("<svg") and s.count("h1v1") > 100, "a QR code"
        assert len(qr_text("x").splitlines()) > 10
    print("phone demo ok")


def main():
    cmd = (sys.argv[1:2] or ["status"])[0]
    if cmd == "demo":
        return demo()
    try:
        if cmd == "on":
            local = _home_url()
            if not local:
                sys.exit("Open cooked. first (home.py serve), then run this again.")
            url = on(local)
            print(qr_text(url))
            print(f"Open this on your phone (signed in to Tailscale), then Share > Add to Home Screen:\n{url}")
        elif cmd == "off":
            off()
            print("Phone mode is off.")
        else:
            c = cfg()
            print(f"On: https://{c['host']} for {c['login']}" if c.get("host") else "Phone mode is off.")
    except Off as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
