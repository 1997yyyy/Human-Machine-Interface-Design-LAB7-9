# -*- coding: utf-8 -*-
"""Печать HTML-презентации в PDF через Edge DevTools Protocol.

Использование: python tools/to_pdf.py presentation/presentation.html presentation/presentation.pdf
"""
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT = 9336


def wait_http(url, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    raise RuntimeError("Edge не ответил на порту отладки")


def main(src: str, dst: str):
    src_path = Path(src).resolve()
    dst_path = Path(dst).resolve()
    tmp = Path(tempfile.gettempdir()) / "ce_pdf"
    tmp.mkdir(exist_ok=True)

    proc = subprocess.Popen(
        [
            EDGE, "--headless=new", "--disable-gpu", "--no-first-run",
            "--no-default-browser-check", "--disable-extensions",
            f"--remote-debugging-port={PORT}",
            f"--user-data-dir={tmp / 'profile'}", "about:blank",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        wait_http(f"http://127.0.0.1:{PORT}/json/version")
        req = urllib.request.Request(
            f"http://127.0.0.1:{PORT}/json/new?about:blank", method="PUT"
        )
        target = json.loads(urllib.request.urlopen(req).read())
        ws = websocket.create_connection(target["webSocketDebuggerUrl"], timeout=60)

        def send(i, method, **params):
            ws.send(json.dumps({"id": i, "method": method, "params": params}))
            while True:
                msg = json.loads(ws.recv())
                if msg.get("id") == i:
                    if "error" in msg:
                        raise RuntimeError(f"{method}: {msg['error']}")
                    return msg.get("result", {})

        send(1, "Page.enable")
        send(2, "Page.navigate", url=src_path.as_uri())
        time.sleep(3)
        res = send(3, "Page.printToPDF", printBackground=True, preferCSSPageSize=True,
                   paperWidth=13.333, paperHeight=7.5, marginTop=0, marginBottom=0,
                   marginLeft=0, marginRight=0)
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        dst_path.write_bytes(base64.b64decode(res["data"]))
        print("ok", dst_path, dst_path.stat().st_size)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
