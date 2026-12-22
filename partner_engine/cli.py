# -*- coding: utf-8 -*-
"""命令行入口：

    python -m partner_engine.cli analyze --input examples/sample_input.json \
        --out-json examples/sample_output.json --out-md examples/sample_report.md

    python -m partner_engine.cli intro --input examples/sample_intro_input.json \
        --out-json examples/sample_intro_output.json --out-md examples/sample_intro_report.md

    python -m partner_engine.cli group --input examples/sample_group_input.json \
        --out-json examples/sample_group_output.json --out-md examples/sample_group_report.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .engine import analyze_partnership
from .group_engine import analyze_group_partnership
from .group_report import render_group_markdown
from .intro import analyze_intro
from .marriage_engine import analyze_marriage
from .role_engine import analyze_role
from .report import render_intro_markdown, render_markdown, render_marriage_markdown, render_role_markdown


def _load(path: str) -> dict:
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        try:
            import yaml  # type: ignore
            return yaml.safe_load(text)
        except Exception as exc:
            raise SystemExit(f"无法解析输入文件 {path}：{exc}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="partner_engine", description="合伙关系诊断 / 合盘规则引擎（规格 v1.7）")
    sub = parser.add_subparsers(dest="cmd")
    ap = sub.add_parser("analyze", help="完整诊断：读取输入 JSON，输出结果 JSON 与 Markdown 报告")
    ap.add_argument("--input", "-i", required=True)
    ap.add_argument("--out-json", "-j", default=None)
    ap.add_argument("--out-md", "-m", default=None)
    ap.add_argument("--indent", type=int, default=2)
    ip = sub.add_parser("intro", help="初筛模式：只用八字，输出初筛 JSON 与 Markdown 报告")
    ip.add_argument("--input", "-i", required=True)
    ip.add_argument("--out-json", "-j", default=None)
    ip.add_argument("--out-md", "-m", default=None)
    ip.add_argument("--indent", type=int, default=2)
    rp = sub.add_parser("role", help="角色化关系观察：输出双向线索、证据状态与现实核验清单")
    rp.add_argument("--input", "-i", required=True)
    rp.add_argument("--out-json", "-j", default=None)
    rp.add_argument("--out-md", "-m", default=None)
    rp.add_argument("--indent", type=int, default=2)
    mp = sub.add_parser("marriage", help="婚恋合盘 marriage-2.0：双人五维观察 + 合盘倾向分，或我的婚姻底色（无总分）")
    mp.add_argument("--input", "-i", required=True)
    mp.add_argument("--out-json", "-j", default=None)
    mp.add_argument("--out-md", "-m", default=None)
    mp.add_argument("--indent", type=int, default=2)
    gp = sub.add_parser("group", help="多人合伙群组模式 M0（3—8 人）：五层输出 JSON 与 Markdown 报告")
    gp.add_argument("--input", "-i", required=True)
    gp.add_argument("--out-json", "-j", default=None)
    gp.add_argument("--out-md", "-m", default=None)
    gp.add_argument("--indent", type=int, default=2)
    args = parser.parse_args(argv)

    if args.cmd not in ("analyze", "intro", "role", "marriage", "group"):
        parser.print_help()
        return 2

    data = _load(args.input)
    if args.cmd == "group":
        result = analyze_group_partnership(data)
        out_json = args.out_json or str(Path(args.input).with_name("sample_group_output.json"))
        out_md = args.out_md or str(Path(args.input).with_name("sample_group_report.md"))
        Path(out_json).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=args.indent) + "\n", encoding="utf-8")
        Path(out_md).write_text(render_group_markdown(result), encoding="utf-8")
        if result.get("ok"):
            print(f"[ok] group={result.get('mode')} status={result.get('status')} cl={result.get('cl')} members={result.get('meta', {}).get('member_count')} → {out_json} / {out_md}")
            return 0
        print(f"[拒出] {result.get('reason')}")
        return 1
    if args.cmd == "marriage":
        result = analyze_marriage(data)
        default_stem = "sample_marriage_self" if result.get("entry") == "self" else "sample_marriage_couple"
        out_json = args.out_json or str(Path(args.input).with_name(default_stem + "_output.json"))
        out_md = args.out_md or str(Path(args.input).with_name(default_stem + "_report.md"))
        Path(out_json).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=args.indent) + "\n", encoding="utf-8")
        Path(out_md).write_text(render_marriage_markdown(result), encoding="utf-8")
        if result.get("ok"):
            sc = result.get("score") or {}
            sc_txt = f"合盘倾向分={sc.get('total')}" if sc.get("total") is not None else "无总分"
            print(f"[ok] entry={result.get('entry')} status={result.get('status')} marriage={result.get('meta', {}).get('marriage_version')} cl={result.get('cl')}（{sc_txt}）→ {out_json} / {out_md}")
            return 0
        print(f"[拒出] {result.get('reason')}")
        return 1

    if args.cmd == "intro":
        result = analyze_intro(data)
        out_json = args.out_json or str(Path(args.input).with_name("sample_intro_output.json"))
        out_md = args.out_md or str(Path(args.input).with_name("sample_intro_report.md"))
        Path(out_json).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=args.indent) + "\n", encoding="utf-8")
        Path(out_md).write_text(render_intro_markdown(result), encoding="utf-8")
        if result.get("ok"):
            sc = result.get("score") or {}
            print(f"[ok] status={result.get('status')} level={sc.get('level')} total={sc.get('total')} cl={result.get('cl')} → {out_json} / {out_md}")
            return 0
        print(f"[拒出] {result.get('reason')}")
        return 1

    if args.cmd == "role":
        result = analyze_role(data)
        out_json = args.out_json or str(Path(args.input).with_name("sample_role_output.json"))
        out_md = args.out_md or str(Path(args.input).with_name("sample_role_report.md"))
        Path(out_json).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=args.indent) + "\n", encoding="utf-8")
        Path(out_md).write_text(render_role_markdown(result), encoding="utf-8")
        if result.get("ok"):
            print(f"[ok] status={result.get('status')} role={result.get('role')} cl={result.get('cl')} evidence={result.get('evidence_status')} → {out_json} / {out_md}")
            return 0
        print(f"[拒出] {result.get('reason')}")
        return 1

    result = analyze_partnership(data)
    out_json = args.out_json or str(Path(args.input).with_name("sample_output.json"))
    out_md = args.out_md or str(Path(args.input).with_name("sample_report.md"))
    Path(out_json).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=args.indent) + "\n", encoding="utf-8")
    Path(out_md).write_text(render_markdown(result), encoding="utf-8")

    status = result.get("status")
    if result.get("ok"):
        g = (result.get("grading") or {}).get("final_grade") or "—"
        print(f"[ok] status={status} grade={g} cl={result.get('cl')} → {out_json} / {out_md}")
        return 0
    print(f"[拒出] {result.get('reason')}")
    return 1


if __name__ == "__main__":
    sys.exit(main())