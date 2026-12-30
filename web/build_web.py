# -*- coding: utf-8 -*-
"""把 partner_engine + bazixiyong(bazi_core) + lunar_python 打包为 base64 zip 注入单文件 HTML。

用法：
    python3 web/build_web.py
产物：
    web/partner_engine.html （单文件自包含；仅首次运行需从 CDN 加载 Pyodide 运行时）
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import json
import re
import shutil
import zipfile
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # partner_engine/


def _add_dir(zf: zipfile.ZipFile, src: Path, arc_prefix: str):
    for p in sorted(src.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        arc = arc_prefix + "/" + p.relative_to(src).as_posix()
        zf.write(p, arc)


def build_bundle() -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        _add_dir(zf, ROOT / "partner_engine", "partner_engine")
        _add_dir(zf, ROOT / "vendor" / "bazixiyong" / "bazi_core", "vendor/bazixiyong/bazi_core")
        spec = importlib.util.find_spec("lunar_python")
        if spec is None or not spec.submodule_search_locations:
            raise SystemExit("未找到 lunar_python，请先 pip install -r requirements.txt")
        _add_dir(zf, Path(list(spec.submodule_search_locations)[0]), "lunar_python")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def validate_outbound_hosts(template: str) -> None:
    """规格 v1.4 §7.3：构建期扫描外部域名，未登记 host 使构建失败。"""
    cfg = json.loads((HERE / "outbound_hosts.json").read_text(encoding="utf-8"))
    allowed = set(cfg["allowed_hosts"])
    urls = set(re.findall(r"https?://[^\s\"'<>);]+", template))
    bad = []
    for u in sorted(urls):
        host = urlparse(u).hostname or ""
        if host not in allowed:
            bad.append(u)
    if bad:
        raise SystemExit("构建失败：发现未登记的外部域名 → " + "；".join(bad))
    lock = json.loads((HERE / "pyodide_runtime_lock.json").read_text(encoding="utf-8"))
    for idx in lock["index_urls"]:
        m = re.search(r"pyodide/v([0-9.]+)/", idx)
        if not m or idx not in template:
            raise SystemExit("构建失败：Pyodide 运行时版本与 pyodide_runtime_lock.json 不一致 → " + idx)


def assemble_pwa_site(html: str) -> Path:
    """把单文件 HTML 与 PWA manifest / SW / 图标组装成可整目录发布的站点。"""
    import build_pwa_icons
    build_pwa_icons.main()

    site = HERE / "pwa_site"
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir(parents=True, exist_ok=True)
    (site / "index.html").write_text(html, encoding="utf-8")
    shutil.copy2(HERE / "pwa" / "manifest.webmanifest", site / "manifest.webmanifest")
    shutil.copy2(HERE / "pwa" / "sw.js", site / "sw.js")
    shutil.copytree(HERE / "pwa" / "icons", site / "icons")
    return site


def main():
    template = (HERE / "app_template.html").read_text(encoding="utf-8")
    validate_outbound_hosts(template)
    sample = json.loads((ROOT / "examples" / "sample_input.json").read_text(encoding="utf-8"))
    sample_js = json.dumps(sample, ensure_ascii=False, indent=2).replace("</", "<\\/")
    b64 = build_bundle()
    if "__PY_BUNDLE_B64__" not in template or "__SAMPLE_INPUT_JSON__" not in template:
        raise SystemExit("模板占位符缺失")
    html = template.replace("__PY_BUNDLE_B64__", b64).replace("__SAMPLE_INPUT_JSON__", sample_js)
    out = HERE / "partner_engine.html"
    out.write_text(html, encoding="utf-8")
    site = assemble_pwa_site(html)
    manifest = {
        "artifact": "web/partner_engine.html",
        "size_bytes": out.stat().st_size,
        "sha256": hashlib.sha256(out.read_bytes()).hexdigest(),
        "outbound_hosts": json.loads((HERE / "outbound_hosts.json").read_text(encoding="utf-8")),
        "pyodide_runtime_lock": json.loads((HERE / "pyodide_runtime_lock.json").read_text(encoding="utf-8")),
        "pdf_export": {
            "version": "0.10.1",
            "url": "https://fastly.jsdelivr.net/npm/html2pdf.js@0.10.1/dist/html2pdf.bundle.min.js",
            "size_bytes": 905956,
            "sha256": "85e6ee9ce246e3ae4424313f7e46a5ed860a28d757811de8dc9c43f306049d65",
            "note": "PDF 生成库按需从白名单 CDN 加载；加载或生成失败时回退浏览器打印另存。"
        },
        "python_requirements": ["lunar_python==1.4.9"],
        "note": "Pyodide 静态运行时当前由白名单 CDN 提供（已锁定版本与文件 sha256）；正式推广前仍需按 v1.4 §7.3 全量自托管。",
    }
    manifest["pwa"] = {
        "site_dir": "web/pwa_site",
        "entry": "index.html",
        "manifest": "manifest.webmanifest",
        "service_worker": "sw.js",
        "offline_scope": "应用外壳与图标进入本地缓存；Pyodide/PDF CDN 运行时不纳入全量离线包。",
    }
    (HERE / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"built {out}  size={out.stat().st_size/1024:.1f} KB  bundle_b64={len(b64)/1024:.1f} KB  sha256={manifest['sha256'][:12]}")
    print(f"pwa site: {site}")


if __name__ == "__main__":
    main()