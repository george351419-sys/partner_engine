# -*- coding: utf-8 -*-
"""合伙合盘规则引擎（partner_engine）。

实现依据：docs/spec_v1.7.md（规则引擎规格 v1.7）与 docs/prd_v3.3.md（评审简版 v3.3）。
排盘与喜用：复用 vendor/bazixiyong 的 bazi_core（排盘、旺衰、喜用、调候、格局）。

对外入口：
    from partner_engine.engine import analyze_partnership
    from partner_engine.report import render_markdown
"""

__version__ = "0.7.8"
SPEC_VERSION = "v1.7"
PRD_VERSION = "v3.3"
MARRIAGE_VERSION = "marriage-2.0"
MARRIAGE_SPEC_VERSION = "v1.4"