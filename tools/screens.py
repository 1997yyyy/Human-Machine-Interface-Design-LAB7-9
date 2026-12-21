# -*- coding: utf-8 -*-
"""Скриншоты страниц Campus Events через Chrome DevTools Protocol.

CLI-режим `msedge --headless --screenshot` перестал писать файлы, поэтому
браузер запускается с --remote-debugging-port, а снимок запрашивается
командой Page.captureScreenshot.
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

import websocket

BASE = "http://127.0.0.1:8017"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "screens"
PORT = 9334


def wait_http(url, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    raise RuntimeError(f"не дождались {url}")


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.i = 0

    def send(self, method, **params):
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.i:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def close(self):
        try:
            self.ws.close()
        except Exception:  # noqa: BLE001
            pass


def shot(cdp, url, out, height):
    cdp.send("Page.enable")
    cdp.send(
        "Emulation.setDeviceMetricsOverride",
        width=1280, height=height, deviceScaleFactor=1, mobile=False,
    )
    cdp.send("Page.navigate", url=url)
    time.sleep(1.8)
    data = cdp.send("Page.captureScreenshot", format="png")["data"]
    out.write_bytes(base64.b64decode(data))


def crop_bottom(path, pad=24, tol=14):
    """Убирает пустое поле под подвалом.

    Фон страницы залит цветом body, поэтому граница ищется как последняя
    строка, в которой есть пиксель, отличный от фонового цвета нижнего края.
    """
    import pymupdf

    px = pymupdf.Pixmap(str(path))
    w, h, n, st = px.width, px.height, px.n, px.stride
    s = px.samples
    base = (h - 1) * st
    bg = (s[base], s[base + 1], s[base + 2])
    last = None
    for y in range(h - 1, -1, -1):
        row = y * st
        for x in range(0, w, 5):
            i = row + x * n
            if (abs(s[i] - bg[0]) > tol or abs(s[i + 1] - bg[1]) > tol
                    or abs(s[i + 2] - bg[2]) > tol):
                last = y
                break
        if last is not None:
            break
    if last is None:
        return
    newh = min(last + pad, h)
    if newh >= h:
        return
    out = pymupdf.Pixmap(pymupdf.csRGB, w, newh, bytes(s[: newh * st]), 0)
    out.save(str(path))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.gettempdir()) / "ce_cdp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen(
        [
            EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--disable-features=Translate", f"--remote-debugging-port={PORT}",
            f"--user-data-dir={tmp / 'profile'}", "--window-size=1280,1000", "about:blank",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        wait_http(f"http://127.0.0.1:{PORT}/json/version")

        index = urllib.request.urlopen(BASE + "/").read().decode("utf-8")
        detail = re.search(r'href="(/events/[^"]+)"', index).group(1)
        detail_html = urllib.request.urlopen(BASE + detail).read().decode("utf-8")
        m = re.search(r'href="(/events/[^"]+/share/)"', detail_html)
        share = m.group(1) if m else None

        pages = [
            ("01-afisha", "/", 1400),
            ("02-karta", detail, 1800),
            ("03-poisk", "/search/?q=" + urllib.parse.quote("робот"), 1150),
            ("04-vhod", "/accounts/login/", 950),
            ("05-registraciya", "/accounts/signup/", 1050),
        ]
        if share:
            pages.append(("06-podelitsya", share, 950))

        for name, path, height in pages:
            url = BASE + urllib.parse.quote(path, safe="/?=&%")
            req = urllib.request.Request(
                f"http://127.0.0.1:{PORT}/json/new?about:blank", method="PUT"
            )
            target = json.loads(urllib.request.urlopen(req).read())
            cdp = CDP(target["webSocketDebuggerUrl"])
            try:
                shot(cdp, url, OUT / f"{name}.png", height)
                crop_bottom(OUT / f"{name}.png")
                print(name, "ok", (OUT / f"{name}.png").stat().st_size, "байт")
            finally:
                cdp.close()
                urllib.request.urlopen(
                    f"http://127.0.0.1:{PORT}/json/close/{target['id']}"
                ).read()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
