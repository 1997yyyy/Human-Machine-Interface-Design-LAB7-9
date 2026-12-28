# -*- coding: utf-8 -*-
"""Скриншоты страниц ошибок Campus Events (нужен сервер с DJANGO_DEBUG=0).

Запуск:
    DJANGO_DEBUG=0 python manage.py runserver 127.0.0.1:8018 --noreload --insecure
    python tools/error_screens.py
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from screens import CDP, crop_bottom, wait_http  # noqa: E402

BASE = "http://127.0.0.1:8018"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
OUT = ROOT / "assets" / "screens"
PORT = 9337


def js(cdp, expr):
    return cdp.send(
        "Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True
    )


def new_tab():
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/json/new?about:blank", method="PUT"
    )
    target = json.loads(urllib.request.urlopen(req).read())
    cdp = CDP(target["webSocketDebuggerUrl"])
    cdp.send("Page.enable")
    cdp.send("Runtime.enable")
    return cdp, target["id"]


def close_tab(cdp, tab_id):
    try:
        cdp.close()
    finally:
        urllib.request.urlopen(
            f"http://127.0.0.1:{PORT}/json/close/{tab_id}"
        ).read()


def capture(cdp, url, out, height, settle=1.8):
    cdp.send(
        "Emulation.setDeviceMetricsOverride",
        width=1280, height=height, deviceScaleFactor=1, mobile=False,
    )
    cdp.send("Page.navigate", url=url)
    time.sleep(settle)
    data = cdp.send("Page.captureScreenshot", format="png")["data"]
    out.write_bytes(base64.b64decode(data))
    crop_bottom(out)
    print(out.name, "ok", out.stat().st_size, "байт")


def build_static_error_html(bad_tmp, err_tmp):
    """Рендерит 400.html и 500.html штатными обработчиками Django в файлы."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django

    django.setup()
    from django.core.exceptions import SuspiciousOperation
    from django.test import RequestFactory
    from django.views.defaults import bad_request, server_error

    rf = RequestFactory()
    html400 = bad_request(
        rf.get("/"), SuspiciousOperation("invalid host")
    ).content.decode("utf-8")
    html400 = (
        html400.replace('href="/static/', f'href="{BASE}/static/')
        .replace('src="/static/', f'src="{BASE}/static/')
    )
    bad_tmp.write_text(html400, encoding="utf-8")
    html500 = server_error(rf.get("/")).content.decode("utf-8")
    err_tmp.write_text(html500, encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.gettempdir()) / "ce_err_cdp"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    html_400 = tmp / "ce_400.html"
    html_500 = tmp / "ce_500.html"
    build_static_error_html(html_400, html_500)

    proc = subprocess.Popen(
        [
            EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--no-default-browser-check", "--disable-extensions",
            "--disable-features=Translate", f"--remote-debugging-port={PORT}",
            f"--user-data-dir={tmp / 'profile'}", "--window-size=1280,900", "about:blank",
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        wait_http(f"http://127.0.0.1:{PORT}/json/version")

        # 404: несуществующее (или неопубликованное) мероприятие
        cdp, tab = new_tab()
        try:
            capture(
                cdp,
                BASE + "/events/" + urllib.parse.quote("нет-такого-мероприятия") + "/",
                OUT / "07-oshibka-404.png",
                900,
            )
        finally:
            close_tab(cdp, tab)

        # 403: POST без CSRF-токена на /register/
        index = urllib.request.urlopen(BASE + "/").read().decode("utf-8")
        slug = re.search(r'href="/events/([^"/]+)/"', index).group(1)
        register_path = "/events/" + urllib.parse.quote(slug) + "/register/"
        cdp, tab = new_tab()
        try:
            cdp.send("Emulation.setDeviceMetricsOverride",
                     width=1280, height=900, deviceScaleFactor=1, mobile=False)
            cdp.send("Page.navigate", url=BASE + "/")
            time.sleep(1.2)
            status = js(cdp, 
                "(async () => {"
                f"  const r = await fetch({json.dumps(register_path)}, {{"
                "    method: 'POST', credentials: 'same-origin',"
                "    headers: {'Content-Type': 'application/x-www-form-urlencoded'},"
                "    body: 'x=1' });"
                "  const t = await r.text();"
                "  document.open(); document.write(t); document.close();"
                "  return r.status;"
                "})()"
            )["result"]["value"]
            print("csrf status:", status)
            time.sleep(1.4)
            data = cdp.send("Page.captureScreenshot", format="png")["data"]
            (OUT / "08-oshibka-403.png").write_bytes(base64.b64decode(data))
            crop_bottom(OUT / "08-oshibka-403.png")
            print("08-oshibka-403.png ok")
        finally:
            close_tab(cdp, tab)

        # 400 и 500: штатные шаблоны Django, отрендеренные в файл
        cdp, tab = new_tab()
        try:
            capture(cdp, html_400.as_uri(), OUT / "09-oshibka-400.png", 900)
            capture(cdp, html_500.as_uri(), OUT / "10-oshibka-500.png", 820)
        finally:
            close_tab(cdp, tab)

        # Ошибка входа: неверный пароль
        cdp, tab = new_tab()
        try:
            cdp.send("Emulation.setDeviceMetricsOverride",
                     width=1280, height=950, deviceScaleFactor=1, mobile=False)
            cdp.send("Page.navigate", url=BASE + "/accounts/login/?next=/")
            time.sleep(1.6)
            js(cdp, 
                "(() => {"
                "  document.querySelector('#id_username').value = 'student1';"
                "  document.querySelector('#id_password').value = 'wrong-password';"
                "  document.querySelector('form').submit();"
                "})()"
            )
            time.sleep(2.2)
            data = cdp.send("Page.captureScreenshot", format="png")["data"]
            (OUT / "11-vhod-oshibka.png").write_bytes(base64.b64decode(data))
            crop_bottom(OUT / "11-vhod-oshibka.png")
            print("11-vhod-oshibka.png ok")
        finally:
            close_tab(cdp, tab)

        # Ошибки валидации формы регистрации
        cdp, tab = new_tab()
        try:
            cdp.send("Emulation.setDeviceMetricsOverride",
                     width=1280, height=1250, deviceScaleFactor=1, mobile=False)
            cdp.send("Page.navigate", url=BASE + "/accounts/signup/")
            time.sleep(1.6)
            js(cdp, 
                "(() => {"
                "  const set = (name, value) => {"
                "    const el = document.querySelector('[name=\"' + name + '\"]');"
                "    if (el) el.value = value;"
                "  };"
                "  set('username', 'bad login!');"
                "  set('first_name', '');"
                "  set('email', 'not-an-email');"
                "  set('password', '123');"
                "  document.querySelector('form').submit();"
                "})()"
            )
            time.sleep(2.2)
            data = cdp.send("Page.captureScreenshot", format="png")["data"]
            (OUT / "12-registraciya-oshibki.png").write_bytes(base64.b64decode(data))
            crop_bottom(OUT / "12-registraciya-oshibki.png")
            print("12-registraciya-oshibki.png ok")
        finally:
            close_tab(cdp, tab)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:  # noqa: BLE001
            proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
