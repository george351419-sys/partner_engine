# -*- coding: utf-8 -*-
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402
from partner_engine.bazi_adapter import Chart, compute_shares  # noqa: E402
from partner_engine.ten_gods import STEM_ELEMENT  # noqa: E402


@pytest.fixture
def make_chart():
    def _make(name, pillars, yongshen, jishen, tag="中和", shares=None, primary=None,
              sex="male", dayun=None, primary_wuxings=None):
        ps = [{"gan": p[0], "zhi": p[1]} for p in pillars]
        day_gan = ps[2]["gan"]
        return Chart(
            name=name, sex=sex, sex_assumed=False,
            birth={"y": 1990, "m": 1, "d": 1, "h": 12, "minute": 0, "lon": 116.0, "truesun": True},
            pillars=ps, day_gan=day_gan, day_element=STEM_ELEMENT[day_gan],
            yongshen=list(yongshen), jishen=list(jishen), neutral=[],
            primary_wuxings=list(primary_wuxings or primary or yongshen[:1]),
            primary_gan=None, tag=tag, wangshuai_meta={"ratio_share_f_exact": 0.5},
            shares=shares or compute_shares(ps, day_gan), da_yun=dayun or [],
            cl="CL1", cl_reasons=[], as_of_year=2026,
        )
    return _make