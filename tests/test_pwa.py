# -*- coding: utf-8 -*-
"""PWA 静态资产与网页接入回归。"""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
TEMPLATE = WEB / "app_template.html"
PWA = WEB / "pwa"
MANIFEST = PWA / "manifest.webmanifest"
SW = PWA / "sw.js"


def test_template_declares_pwa_metadata_and_registration():
    html = TEMPLATE.read_text(encoding="utf-8")
    assert '<link rel="manifest" href="./manifest.webmanifest">' in html
    assert 'name="theme-color" content="#b0452d"' in html
    assert 'rel="apple-touch-icon" href="./icons/apple-touch-icon.png"' in html
    assert "manifest-src 'self'" in html
    assert "navigator.serviceWorker.register('./sw.js'" in html


def test_manifest_is_valid_and_icons_exist():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["name"]
    assert manifest["short_name"]
    assert manifest["start_url"] == "./"
    assert manifest["scope"] == "./"
    assert manifest["display"] == "standalone"
    assert manifest["icons"]

    for icon in manifest["icons"]:
        icon_path = PWA / icon["src"].lstrip("./")
        assert icon_path.exists(), icon_path
        with Image.open(icon_path) as img:
            sizes = [int(x) for x in icon["sizes"].split("x")]
            assert img.size == tuple(sizes)
            assert icon["type"] == "image/png"


def test_service_worker_is_self_contained():
    sw = SW.read_text(encoding="utf-8")
    for event in ("install", "activate", "fetch"):
        assert f"self.addEventListener('{event}'" in sw
    assert "caches.open(CACHE_NAME)" in sw
    assert "self.location.origin" in sw
    assert "http://" not in sw
    assert "https://" not in sw
    for asset in ("./manifest.webmanifest", "./icons/icon-192.png", "./icons/icon-512.png"):
        assert asset in sw


def test_apple_touch_icon_exists():
    icon = PWA / "icons" / "apple-touch-icon.png"
    assert icon.exists()
    with Image.open(icon) as img:
        assert img.size == (180, 180)
