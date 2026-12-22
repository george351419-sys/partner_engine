# -*- coding: utf-8 -*-
"""bazixiyong（bazi_core）适配层：排盘、喜用、旺衰、大运、置信度分级 CL。

上游来源：vendor/bazixiyong（commit 25c16549…）。
本层只做三件事：
  1. 把引擎输入（person）翻译为 analyze_birth 的入参；
  2. 把 bazi_core 输出归一为 Chart 数据类（不做二次命理判断）；
  3. 用 lunar_python 补大运（bazi_core 不含大运）。
喜用口径（A-115 起，与上游成熟结论一致）：
  yongshen = final_xiyong.favored（三派方向融合；仅当缺失时回退 xiyong_wangshuai.favored）
  jishen   = final_xiyong.disliked（真正的反向/回避意见；不再把 neutral 并入忌神）
  neutral  = 五行全集扣除 yongshen / jishen；上游 final_xiyong.neutral 与 favored 可重叠，不能直接当忌神
  primary_wuxings 取 final_xiyong.primary_wuxings（仅用于时间轴 +2 档与主用展示）
五行能量口径：
  element_shares 取 wangshuai.climate_energy_raw 归一化（与上游 direction_fusion.climate_proxy.shares 同源）
"""
from __future__ import annotations

import datetime as _dt
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

_VENDOR = Path(__file__).resolve().parents[1] / "vendor" / "bazixiyong"
if str(_VENDOR) not in sys.path:
    sys.path.insert(0, str(_VENDOR))

from bazi_core.paipan import analyze_birth  # noqa: E402

from . import constants as K  # noqa: E402
from .ten_gods import CATEGORIES, ELEMENTS, HIDDEN_STEMS, STEM_ELEMENT, tg_cat, ELEMENT_STEMS, STEM_YINYANG  # noqa: E402

STEM_WEIGHTS_SHARE = (1.0, 0.6, 0.3)  # 十神占比用：本气 1.0 / 中气 0.6 / 余气 0.3
CANDIDATE_HOURS = (8, 12, 20)  # 时辰未知：辰 / 午 / 戌（IMPLEMENTATION_NOTES A-03）

# ---------------------------------------------------------------------------
# 出生地城市经度表（城市中心经度；含全国地级市/自治州/地区/盟及部分省直辖县市约 370 城，
# 另含自治州全称别名；用于按出生城市估算真太阳时并降级 CL2；省级表见下）
# ---------------------------------------------------------------------------
PROVINCE_CAPITALS = {
    "北京": ("北京", 116.4074), "天津": ("天津", 117.2009), "河北": ("石家庄", 114.5149),
    "山西": ("太原", 112.5489), "内蒙古": ("呼和浩特", 111.6708), "辽宁": ("沈阳", 123.4315),
    "吉林": ("长春", 125.3235), "黑龙江": ("哈尔滨", 126.5349), "上海": ("上海", 121.4737),
    "江苏": ("南京", 118.7969), "浙江": ("杭州", 120.1551), "安徽": ("合肥", 117.2830),
    "福建": ("福州", 119.2965), "江西": ("南昌", 115.8921), "山东": ("济南", 117.0009),
    "河南": ("郑州", 113.6254), "湖北": ("武汉", 114.3054), "湖南": ("长沙", 112.9388),
    "广东": ("广州", 113.2644), "广西": ("南宁", 108.3200), "海南": ("海口", 110.3312),
    "重庆": ("重庆", 106.5516), "四川": ("成都", 104.0665), "贵州": ("贵阳", 106.6302),
    "云南": ("昆明", 102.7123), "西藏": ("拉萨", 91.1322), "陕西": ("西安", 108.9398),
    "甘肃": ("兰州", 103.8236), "青海": ("西宁", 101.7782), "宁夏": ("银川", 106.2309),
    "新疆": ("乌鲁木齐", 87.6168), "香港": ("香港", 114.1694), "澳门": ("澳门", 113.5439),
    "台湾": ("台北", 121.5654),
}
CITY_LONGITUDES = {
    "北京": 116.4074, "上海": 121.4737, "天津": 117.2009, "重庆": 106.5516, "广州": 113.2644,
    "深圳": 114.0579, "珠海": 113.553, "佛山": 113.122, "东莞": 113.7518, "南京": 118.7969,
    "苏州": 120.5853, "无锡": 120.3119, "杭州": 120.1551, "宁波": 121.5503, "合肥": 117.283,
    "福州": 119.2965, "厦门": 118.0894, "南昌": 115.8921, "济南": 117.0009, "青岛": 120.3826,
    "郑州": 113.6254, "武汉": 114.3054, "长沙": 112.9388, "南宁": 108.32, "海口": 110.3312,
    "成都": 104.0665, "贵阳": 106.6302, "昆明": 102.7123, "拉萨": 91.1322, "西安": 108.9398,
    "兰州": 103.8236, "西宁": 101.7782, "银川": 106.2309, "乌鲁木齐": 87.6168, "沈阳": 123.4315,
    "大连": 121.6147, "长春": 125.3235, "哈尔滨": 126.5349, "石家庄": 114.5149, "太原": 112.5489,
    "呼和浩特": 111.6708, "香港": 114.1694, "澳门": 113.5439, "台北": 121.5654, "温州": 120.6994,
    "泉州": 118.6757, "烟台": 121.4479, "唐山": 118.1802, "徐州": 117.2841, "洛阳": 112.454,
    "桂林": 110.29, "三亚": 109.5119, "高雄": 120.3014, "台中": 120.679, "台南": 120.227,
    "新北": 121.4657, "桃园": 121.3009, "新竹": 120.9719, "基隆": 121.7392, "嘉义": 120.4491,
    "花莲": 121.6015, "宜兰": 121.7537, "屏东": 120.4886, "台东": 121.1477, "秦皇岛": 119.5866,
    "邯郸": 114.4907, "邢台": 114.5089, "保定": 115.4823, "张家口": 114.8841, "承德": 117.9392,
    "沧州": 116.8575, "廊坊": 116.7044, "衡水": 115.666, "大同": 113.2953, "阳泉": 113.5833,
    "长治": 113.1136, "晋城": 112.8513, "朔州": 112.4334, "晋中": 112.7365, "运城": 111.004,
    "忻州": 112.7335, "临汾": 111.518, "吕梁": 111.1343, "包头": 109.8404, "乌海": 106.8256,
    "赤峰": 118.9568, "通辽": 122.2631, "鄂尔多斯": 109.9903, "呼伦贝尔": 119.7582, "巴彦淖尔": 107.417,
    "乌兰察布": 113.1145, "兴安": 122.0703, "锡林郭勒": 116.091, "阿拉善": 105.7064, "鞍山": 122.9956,
    "抚顺": 123.9211, "本溪": 123.7705, "丹东": 124.383, "锦州": 121.1357, "营口": 122.2352,
    "阜新": 121.649, "辽阳": 123.1815, "盘锦": 122.0696, "铁岭": 123.8443, "朝阳": 120.4512,
    "葫芦岛": 120.8564, "吉林": 126.553, "四平": 124.3708, "辽源": 125.1453, "通化": 125.9365,
    "白山": 126.4278, "松原": 124.8236, "白城": 122.8411, "延边": 129.5132, "齐齐哈尔": 123.9579,
    "鸡西": 130.976, "鹤岗": 130.2775, "双鸭山": 131.1573, "大庆": 125.1127, "伊春": 128.8994,
    "佳木斯": 130.3616, "七台河": 131.0156, "牡丹江": 129.6186, "黑河": 127.499, "绥化": 126.9929,
    "大兴安岭": 124.7115, "常州": 119.947, "南通": 120.8646, "连云港": 119.1788, "淮安": 119.0213,
    "盐城": 120.14, "扬州": 119.421, "镇江": 119.4528, "泰州": 119.9152, "宿迁": 118.2752,
    "嘉兴": 120.7509, "湖州": 120.1024, "绍兴": 120.5821, "金华": 119.6495, "衢州": 118.8726,
    "舟山": 122.1069, "台州": 121.4286, "丽水": 119.9218, "芜湖": 118.3765, "蚌埠": 117.3632,
    "淮南": 117.0183, "马鞍山": 118.5079, "淮北": 116.7947, "铜陵": 117.8166, "安庆": 117.0436,
    "黄山": 118.3173, "滁州": 118.3163, "阜阳": 115.8197, "宿州": 116.9841, "六安": 116.5077,
    "亳州": 115.7829, "池州": 117.4892, "宣城": 118.758, "莆田": 119.0076, "三明": 117.635,
    "漳州": 117.6618, "南平": 118.1785, "龙岩": 117.0298, "宁德": 119.5271, "景德镇": 117.2147,
    "萍乡": 113.8522, "九江": 115.9928, "新余": 114.9308, "鹰潭": 117.0338, "赣州": 114.9403,
    "吉安": 114.9864, "宜春": 114.3911, "抚州": 116.3584, "上饶": 117.9712, "淄博": 118.0476,
    "枣庄": 117.558, "东营": 118.6647, "潍坊": 119.1071, "济宁": 116.5872, "泰安": 117.1291,
    "威海": 122.1164, "日照": 119.4612, "临沂": 118.3264, "德州": 116.3074, "聊城": 115.9804,
    "滨州": 118.017, "菏泽": 115.4694, "开封": 114.3414, "平顶山": 113.3077, "安阳": 114.3525,
    "鹤壁": 114.2954, "新乡": 113.884, "焦作": 113.2383, "濮阳": 115.0413, "许昌": 113.8261,
    "漯河": 114.0264, "三门峡": 111.1941, "南阳": 112.5409, "商丘": 115.6505, "信阳": 114.075,
    "周口": 114.6497, "驻马店": 114.0247, "济源": 112.59, "黄石": 115.077, "十堰": 110.7879,
    "宜昌": 111.2908, "襄阳": 112.1441, "鄂州": 114.8906, "荆门": 112.2043, "孝感": 113.9267,
    "荆州": 112.2381, "黄冈": 114.8794, "咸宁": 114.329, "随州": 113.3738, "恩施": 109.487,
    "仙桃": 113.454, "潜江": 112.8969, "天门": 113.1659, "神农架": 110.6715, "株洲": 113.1517,
    "湘潭": 112.9441, "衡阳": 112.6077, "邵阳": 111.4692, "岳阳": 113.1329, "常德": 111.6913,
    "张家界": 110.4799, "益阳": 112.355, "郴州": 113.0321, "永州": 111.608, "怀化": 109.9782,
    "娄底": 112.0085, "湘西": 109.7397, "韶关": 113.5915, "汕头": 116.7085, "江门": 113.0949,
    "湛江": 110.365, "茂名": 110.9192, "肇庆": 112.4725, "惠州": 114.4126, "梅州": 116.1176,
    "汕尾": 115.3642, "河源": 114.6978, "阳江": 111.9751, "清远": 113.0512, "中山": 113.3824,
    "潮州": 116.6323, "揭阳": 116.3557, "云浮": 112.0444, "柳州": 109.4117, "梧州": 111.2976,
    "北海": 109.1193, "防城港": 108.3455, "钦州": 108.6242, "贵港": 109.6021, "玉林": 110.1544,
    "百色": 106.6163, "贺州": 111.5521, "河池": 108.0621, "来宾": 109.2298, "崇左": 107.3539,
    "三沙": 112.3488, "儋州": 109.5768, "五指山": 109.5167, "琼海": 110.4668, "文昌": 110.754,
    "万宁": 110.3888, "东方": 108.6538, "定安": 110.3492, "屯昌": 110.1028, "澄迈": 110.0071,
    "临高": 109.6877, "白沙": 109.4526, "昌江": 109.0534, "乐东": 109.1754, "陵水": 110.0372,
    "保亭": 109.7024, "琼中": 109.84, "自贡": 104.7734, "攀枝花": 101.716, "泸州": 105.4433,
    "德阳": 104.3987, "绵阳": 104.7417, "广元": 105.8298, "遂宁": 105.5713, "内江": 105.0661,
    "乐山": 103.7613, "南充": 106.083, "眉山": 103.8318, "宜宾": 104.6308, "广安": 106.6334,
    "达州": 107.5023, "雅安": 103.001, "巴中": 106.7537, "资阳": 104.6419, "阿坝": 102.2214,
    "甘孜": 101.9638, "凉山": 102.2587, "六盘水": 104.8467, "遵义": 106.9373, "安顺": 105.9322,
    "毕节": 105.285, "铜仁": 109.1916, "黔西南": 104.898, "黔东南": 107.9775, "黔南": 107.5172,
    "曲靖": 103.7979, "玉溪": 102.5439, "保山": 99.1671, "昭通": 103.7172, "丽江": 100.233,
    "普洱": 100.9723, "临沧": 100.087, "楚雄": 101.546, "红河": 103.3842, "文山": 104.244,
    "西双版纳": 100.7979, "大理": 100.2257, "德宏": 98.5784, "怒江": 98.8543, "迪庆": 99.7065,
    "日喀则": 88.8851, "昌都": 97.1785, "林芝": 94.3623, "山南": 91.7665, "那曲": 92.0602,
    "阿里": 80.1055, "铜川": 108.9796, "宝鸡": 107.1449, "咸阳": 108.7051, "渭南": 109.5029,
    "延安": 109.4908, "汉中": 107.0286, "榆林": 109.7412, "安康": 109.0293, "商洛": 109.9398,
    "嘉峪关": 98.2773, "金昌": 102.1879, "白银": 104.1736, "天水": 105.725, "武威": 102.6347,
    "张掖": 100.4555, "平凉": 106.6847, "酒泉": 98.5108, "庆阳": 107.6384, "定西": 104.6263,
    "陇南": 104.9294, "临夏": 103.212, "甘南": 102.911, "海东": 102.1033, "海北": 100.9011,
    "黄南": 102.02, "海南州": 100.6195, "果洛": 100.2421, "玉树": 97.0085, "海西": 97.3708,
    "石嘴山": 106.3762, "吴忠": 106.1994, "固原": 106.2852, "中卫": 105.1896, "克拉玛依": 84.8739,
    "吐鲁番": 89.1841, "哈密": 93.5132, "昌吉": 87.304, "博尔塔拉": 82.0748, "巴音郭楞": 86.151,
    "阿克苏": 80.2651, "克孜勒苏": 76.1728, "喀什": 75.9891, "和田": 79.9253, "伊犁": 81.3179,
    "塔城": 82.9857, "阿勒泰": 88.1396, "石河子": 86.0411, "阿拉尔": 81.2859, "图木舒克": 79.078,
    "五家渠": 87.5269, "北屯": 87.8249, "铁门关": 85.5012, "双河": 82.3537, "可克达拉": 80.6358,
    "昆玉": 79.2874, "胡杨河": 84.8276, "兴安盟": 122.0703, "锡林郭勒盟": 116.091, "阿拉善盟": 105.7064,
    "延边朝鲜族自治州": 129.5132, "大兴安岭地区": 124.7115, "恩施土家族苗族自治州": 109.487, "神农架林区": 110.6715, "湘西土家族苗族自治州": 109.7397,
    "定安县": 110.3492, "屯昌县": 110.1028, "澄迈县": 110.0071, "临高县": 109.6877, "白沙黎族自治县": 109.4526,
    "昌江黎族自治县": 109.0534, "乐东黎族自治县": 109.1754, "陵水黎族自治县": 110.0372, "保亭黎族苗族自治县": 109.7024, "琼中黎族苗族自治县": 109.84,
    "阿坝藏族羌族自治州": 102.2214, "甘孜藏族自治州": 101.9638, "凉山彝族自治州": 102.2587, "黔西南布依族苗族自治州": 104.898, "黔东南苗族侗族自治州": 107.9775,
    "黔南布依族苗族自治州": 107.5172, "楚雄彝族自治州": 101.546, "红河哈尼族彝族自治州": 103.3842, "文山壮族苗族自治州": 104.244, "西双版纳傣族自治州": 100.7979,
    "大理白族自治州": 100.2257, "德宏傣族景颇族自治州": 98.5784, "怒江傈僳族自治州": 98.8543, "迪庆藏族自治州": 99.7065, "阿里地区": 80.1055,
    "临夏回族自治州": 103.212, "甘南藏族自治州": 102.911, "海北藏族自治州": 100.9011, "黄南藏族自治州": 102.02, "海南藏族自治州": 100.6195,
    "果洛藏族自治州": 100.2421, "玉树藏族自治州": 97.0085, "海西蒙古族藏族自治州": 97.3708, "昌吉回族自治州": 87.304, "博尔塔拉蒙古自治州": 82.0748,
    "巴音郭楞蒙古自治州": 86.151, "阿克苏地区": 80.2651, "克孜勒苏柯尔克孜自治州": 76.1728, "喀什地区": 75.9891, "和田地区": 79.9253,
    "伊犁哈萨克自治州": 81.3179, "塔城地区": 82.9857, "阿勒泰地区": 88.1396,
}


def resolve_birth_location(birth: dict) -> tuple[float | None, str | None, str | None]:
    """返回 (经度, 推定城市名, 推定级别)。

    - 用户给了 lon（精确经度）→ 原样返回，不做推定；
    - 否则若给 city 且命中城市表 → 城市中心经度（城市推定）；
    - 否则若给 province 且命中省会表 → 省会经度（省会粗校正）；
    - 都没有 → (None, None, None)。
    """
    lon = birth.get("lon")
    if lon not in (None, "") and not isinstance(lon, bool):
        try:
            lon_f = float(lon)
            if math.isfinite(lon_f) and -180.0 <= lon_f <= 180.0:
                return lon_f, None, None
        except (TypeError, ValueError):
            pass
    city = str(birth.get("city") or "").strip().rstrip("市")
    if city:
        if city in CITY_LONGITUDES:
            return CITY_LONGITUDES[city], city, "city"
        # 传入的是省份名也按省会处理
        prov_key = city[:3] if city[:3] in PROVINCE_CAPITALS else city[:2]
        if prov_key in PROVINCE_CAPITALS:
            cap, cap_lon = PROVINCE_CAPITALS[prov_key]
            return cap_lon, cap, "capital"
    prov = str(birth.get("province") or "").strip()
    for key in (prov, prov[:3], prov[:2], prov.rstrip("省市自治区")):
        if key and key in PROVINCE_CAPITALS:
            cap, cap_lon = PROVINCE_CAPITALS[key]
            return cap_lon, cap, "capital"
    return None, None, None


def _uniq_elements(seq: Any) -> list[str]:
    """保序去重，只保留合法五行字符。"""
    out: list[str] = []
    for e in seq or []:
        if e in ELEMENTS and e not in out:
            out.append(e)
    return out


class RefuseAnalysis(Exception):
    """CL4 等情形：拒出报告。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class Chart:
    name: str
    sex: str | None
    sex_assumed: bool
    birth: dict
    pillars: list[dict]           # [{gan,zhi}×4] 年月日时
    day_gan: str
    day_element: str
    yongshen: list[str]
    jishen: list[str]
    neutral: list[str]
    primary_wuxings: list[str]
    primary_gan: str | None
    tag: str
    wangshuai_meta: dict
    shares: dict[str, float]      # 比劫/食伤/财/官杀/印 占比（和=1）
    da_yun: list[dict]            # [{ganzhi, start_year, end_year, index}]
    cl: str
    cl_reasons: list[str]
    as_of_year: int
    upstream: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    element_shares: dict[str, float] = field(default_factory=dict)   # 上游气候/旺衰五行能量归一化占比（和=1）
    element_energy_raw: dict[str, float] = field(default_factory=dict)  # 上游 climate_energy_raw 原值
    element_share_source: str = ""                                  # upstream_climate_energy / legacy_char_weights

    # ---- 便捷属性 ----
    @property
    def is_strong(self) -> bool:
        return "旺" in self.tag and "弱" not in self.tag

    @property
    def is_weak(self) -> bool:
        return "弱" in self.tag

    @property
    def day_master_element(self) -> str:
        return self.day_element

    def category_of_element(self, element: str) -> str:
        """某五行相对日主属于哪类十神。"""
        de = self.day_element
        from .ten_gods import SHENG, KE, SHENG_BY, KE_BY
        if element == de:
            return "比劫"
        if element == SHENG[de]:
            return "食伤"
        if element == KE[de]:
            return "财"
        if element == KE_BY[de]:
            return "官杀"
        return "印"

    def gan_in_yongshen(self, gan: str) -> bool:
        return STEM_ELEMENT[gan] in self.yongshen

    def gan_in_jishen(self, gan: str) -> bool:
        return STEM_ELEMENT[gan] in self.jishen

    def element_in(self, element: str, group: list[str]) -> bool:
        return element in group


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
def compute_shares(pillars: list[dict], day_gan: str) -> dict[str, float]:
    """十神五类占比：除日干外三天干各 1.0 + 四支藏干 1.0/0.6/0.3 折入，归一。"""
    acc = {c: 0.0 for c in CATEGORIES}
    for i, p in enumerate(pillars):
        if i != 2:
            acc[tg_cat(day_gan, p["gan"])] += 1.0
        for k, hs in enumerate(HIDDEN_STEMS[p["zhi"]]):
            acc[tg_cat(day_gan, hs)] += STEM_WEIGHTS_SHARE[k]
    total = sum(acc.values())
    return {c: acc[c] / total for c in CATEGORIES}


def _parse_dt(s: str | None) -> _dt.datetime | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _hour_boundary_distance_minutes(dt: _dt.datetime) -> float:
    """距最近时辰边界（奇数整点 23:00、01:00、03:00…）的分钟数。"""
    minutes = dt.hour * 60 + dt.minute + dt.second / 60.0
    # 时辰边界位于 1:00,3:00,...,23:00
    shifted = (minutes - 60.0) % 120.0
    return min(shifted, 120.0 - shifted)


def _jieqi_distance_hours(dt: _dt.datetime) -> float | None:
    """距最近"节"（立春、惊蛰…非中气）的小时数，基于 lunar_python。"""
    try:
        from lunar_python import Solar
        solar = Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
        lunar = solar.getLunar()
        best = None
        for jq in (lunar.getPrevJie(), lunar.getNextJie()):
            if jq is None:
                continue
            js = jq.getSolar()
            jdt = _dt.datetime(js.getYear(), js.getMonth(), js.getDay(), js.getHour(), js.getMinute(), js.getSecond())
            best = abs((jdt - dt).total_seconds()) / 3600.0 if best is None else min(best, abs((jdt - dt).total_seconds()) / 3600.0)
        return best
    except Exception:
        return None


def compute_dayun(paipan_meta: dict, sex: str) -> list[dict]:
    """用 lunar_python 推大运（bazi_core 不提供大运）。sex: male/female。"""
    try:
        from lunar_python import Solar
        dt = _parse_dt(paipan_meta.get("公历")) or _parse_dt(paipan_meta.get("原始公历"))
        if dt is None:
            return []
        solar = Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)
        ec = solar.getLunar().getEightChar()
        yun = ec.getYun(1 if sex == "male" else 0)
        out = []
        for d in yun.getDaYun():
            gz = d.getGanZhi()
            if not gz or len(gz) < 2:
                continue
            out.append({
                "ganzhi": gz,
                "start_year": int(d.getStartYear()),
                "end_year": int(d.getEndYear()),
                "index": int(d.getIndex()),
            })
        return out
    except Exception:
        return []


# ---------------------------------------------------------------------------
# 输入解析校验（严格整数 / 布尔解析，避免非法日期被静默归一或异常外泄）
# ---------------------------------------------------------------------------
def _parse_exact_int(value: Any, lo: int, hi: int) -> int:
    """只接受整数、整值浮点或整数字符串；拒绝 bool / 非整数 / 越界。"""
    if isinstance(value, bool) or value is None:
        raise ValueError("invalid int")
    if isinstance(value, int):
        n = value
    elif isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError("invalid int")
        n = int(value)
    elif isinstance(value, str):
        s = value.strip()
        if not s:
            raise ValueError("invalid int")
        body = s[1:] if s[0] in "+-" else s
        if not body.isdigit():
            raise ValueError("invalid int")
        n = int(s)
    else:
        raise ValueError("invalid int")
    if not lo <= n <= hi:
        raise ValueError("out of range")
    return n


def _parse_bool_field(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        s = value.strip().lower()
        if s in ("1", "true", "yes", "on", "y"):
            return True
        if s in ("0", "false", "no", "off", "n", ""):
            return False
    return default


def _is_blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


# ---------------------------------------------------------------------------
# 主入口
# ---------------------------------------------------------------------------
def build_chart(person: dict, as_of_year: int = 2026, hour_override: int | None = None,
                skip_dayun: bool = False, require_sex: bool = True) -> Chart:
    if not isinstance(person, dict):
        raise RefuseAnalysis("CL4", "人员信息缺失")
    name = str(person.get("name") or "未命名")
    sex = person.get("sex")
    if sex not in ("male", "female"):
        sex = None
    birth = person.get("birth")
    if not isinstance(birth, dict):
        birth = {}
    raw_y, raw_m, raw_d = birth.get("y"), birth.get("m"), birth.get("d")
    missing_date = _is_blank(raw_y) or _is_blank(raw_m) or _is_blank(raw_d)
    y = m = d = None
    if not missing_date:
        try:
            y = _parse_exact_int(raw_y, 1, 9999)
            m = _parse_exact_int(raw_m, 1, 12)
            d = _parse_exact_int(raw_d, 1, 31)
        except ValueError as exc:
            raise RefuseAnalysis("CL4", f"{name}：排盘失败：出生日期非法（年 / 月 / 日须为整数）") from exc
    h = hour_override if hour_override is not None else birth.get("h")
    if not _is_blank(h):
        try:
            h = _parse_exact_int(h, 0, 23)
        except ValueError as exc:
            raise RefuseAnalysis("CL4", f"{name}：出生时辰非法（须为 0—23 的整数）") from exc
    else:
        h = None
    minute = birth.get("minute")
    if not _is_blank(minute):
        try:
            minute = _parse_exact_int(minute, 0, 59)
        except ValueError as exc:
            raise RefuseAnalysis("CL4", f"{name}：出生分钟非法（须为 0—59 的整数）") from exc
    else:
        minute = None
    truesun = _parse_bool_field(birth.get("truesun"), True)
    calendar = birth.get("calendar", "solar")
    cal_map = {"公历": "solar", "阳历": "solar", "solar": "solar", "农历": "lunar", "阴历": "lunar", "lunar": "lunar"}
    calendar = cal_map.get(str(calendar).strip(), "solar")
    leap_raw = birth.get("leap")
    if leap_raw is None:
        leap_raw = birth.get("is_leap_month")
    leap = _parse_bool_field(leap_raw, False)
    if not missing_date:
        try:
            if calendar == "lunar":
                from lunar_python import Lunar
                Lunar.fromYmd(y, -m if leap else m, d)
            else:
                _dt.date(y, m, d)
        except Exception as exc:
            kind = "农历" if calendar == "lunar" else "公历"
            raise RefuseAnalysis("CL4", f"{name}：排盘失败：出生日期非法（须为真实存在的{kind}日期）") from exc
    # 出生地：精确经度优先；否则城市坐标（城市推定）；否则省份省会（省会粗校正）
    lon, loc_city, loc_level = resolve_birth_location(birth)
    # 时区/夏令时口径：auto=真太阳时默认按历史民用钟表（含 1986—1991 夏令时回拨）；也可显式覆盖
    tb_raw = str(birth.get("time_basis") or birth.get("dst_mode") or "auto").strip()
    tb_map = {"auto": None, "自动": None, "civil": "china_civil", "china_civil": "china_civil",
              "历史民用": "china_civil", "standard": "china_standard", "china_standard": "china_standard",
              "北京标准时": "china_standard"}
    time_basis = tb_map.get(tb_raw, None)
    reasons: list[str] = []

    if missing_date:
        raise RefuseAnalysis("CL4", f"{name}：出生日期缺失，拒出报告")
    if h is None:
        raise RefuseAnalysis("CL3-RANGE", f"{name}：出生时辰未知，需三候选时辰区间评估")
    if sex is None and require_sex:
        # 性别缺失：不拒（是否拒由引擎按"股权关系是否成立"决定）；占位 male 仅用于调用上游
        reasons.append("性别缺失：以占位性别完成排盘，不计算大运；若股权关系成立则 CL4 拒出")

    h_minute_known = minute is not None
    kwargs: dict[str, Any] = dict(
        y=y, m=m, d=d, h=h, minute=minute if minute is not None else 0,
        sex=sex or "male", truesun=bool(truesun) and lon is not None,
        calendar=calendar, leap=leap,
    )
    if lon is not None:
        kwargs["lon"] = float(lon)
    if time_basis:
        kwargs["time_basis"] = time_basis

    try:
        raw = analyze_birth(**kwargs)
    except Exception as exc:  # 上游对非法输入可能抛异常
        raise RefuseAnalysis("CL4", f"{name}：排盘失败（{type(exc).__name__}: {exc}）") from exc
    if not raw.get("ok", True):
        raise RefuseAnalysis("CL4", f"{name}：排盘失败（{raw.get('message') or raw.get('error') or '上游返回 ok=False'}）")

    pm = raw.get("paipan_meta") or {}
    bazi_str = pm.get("八字") or ""
    parts = bazi_str.split()
    if len(parts) != 4:
        pil = (raw.get("wangshuai", {}).get("source_identity", {}) or {}).get("pillars")
        if not pil:
            raise RefuseAnalysis("CL4", f"{name}：无法解析四柱")
        pillars = [{"gan": p["gan"], "zhi": p["zhi"]} for p in pil]
    else:
        pillars = [{"gan": p[0], "zhi": p[1]} for p in parts]

    day_gan = pillars[2]["gan"]
    day_element = STEM_ELEMENT[day_gan]
    xw = raw.get("xiyong_wangshuai") or {}
    fx = raw.get("final_xiyong") or {}
    fused_favored = _uniq_elements(fx.get("favored"))
    fused_disliked = _uniq_elements(fx.get("disliked"))
    ws_favored = _uniq_elements(xw.get("favored"))
    ws_disliked = _uniq_elements(xw.get("disliked"))
    if fused_favored:
        yongshen = fused_favored
        jishen = [e for e in fused_disliked if e not in yongshen]
    else:
        # 极端兜底：上游未给 final_xiyong.favored 时，才退回单一旺衰维度
        yongshen = ws_favored
        jishen = [e for e in ws_disliked if e not in yongshen]
    if not yongshen:
        raise RefuseAnalysis("CL4", f"{name}：上游未给出喜用五行")
    neutral = [e for e in ELEMENTS if e not in yongshen and e not in jishen]

    ws = raw.get("wangshuai") or {}
    energy_raw = {e: float(ws.get("climate_energy_raw", {}).get(e) or 0.0) for e in ELEMENTS}
    energy_total = sum(v for v in energy_raw.values() if v > 0)
    element_shares = ({e: energy_raw[e] / energy_total for e in ELEMENTS} if energy_total > 0 else {})

    shares = compute_shares(pillars, day_gan)

    # ---- 置信度 CL ----
    corrected = _parse_dt(pm.get("公历"))
    cl = "CL1"
    if not h_minute_known:
        cl = "CL2"
        reasons.append("出生分钟不详（按 0 分计）")
    if lon is None:
        cl = "CL2"
        reasons.append("出生地经度缺失：未做真太阳时校正（CL2）")
    elif loc_level in ("city", "capital"):
        cl = "CL2"
        label = "城市推定" if loc_level == "city" else "省会粗校正"
        if loc_level == "city":
            reasons.append(f"出生地按城市「{loc_city}」中心经度 {lon:.2f}°E 估算真太阳时（{label}，CL2）")
        else:
            reasons.append(f"出生地未填城市：按{loc_city}中心经度 {lon:.2f}°E {label}（CL2）")
    if corrected is not None:
        hb = _hour_boundary_distance_minutes(corrected)
        if hb <= K.CL_BOUNDARY_MINUTES:
            cl = "CL2"
            reasons.append(f"距时辰边界 {hb:.1f} 分钟（≤15）：时柱双解提示，建议核对精确出生时间")
            near_23 = (corrected.hour == 23 and corrected.minute <= 15) or (corrected.hour == 22 and corrected.minute >= 45)
            if near_23:
                reasons.append("23 点前后：日柱可能换柱，请核对公历日期与出生时间")
        jq = _jieqi_distance_hours(corrected)
        if jq is not None and jq <= K.CL_JIEQI_HOURS:
            cl = "CL2"
            reasons.append(f"距节气边界 {jq:.1f} 小时（≤24）：年柱/月柱双解提示，建议复核交节时刻")
        # L0-04 真太阳时偏差 > 30 分钟：不降级，报告显示校正前后
        try:
            diff_min = float(pm.get("真太阳时校正分钟") or 0)
        except (TypeError, ValueError):
            diff_min = 0.0
        if abs(diff_min) > K.CL_TRUE_SOLAR_DIFF_MINUTES:
            reasons.append(f"真太阳时校正 {diff_min:+.1f} 分钟（>30），按校正后时间排盘：{pm.get('原始公历', '—')} → {pm.get('公历', '—')}（不降级）")
    if sex is None and require_sex:
        cl = "CL2"
        reasons.append("性别缺失：未计算大运")

    da_yun = [] if (skip_dayun or sex is None) else compute_dayun(pm, sex)

    upstream = {
        "engine_version": raw.get("engine_version"),
        "tag": raw.get("tag") or (raw.get("wangshuai") or {}).get("tag"),
        "geju": (raw.get("geju") or {}).get("main_ge_name"),
        "ge_status": (raw.get("geju") or {}).get("ge_status"),
        "clean_level": (raw.get("geju") or {}).get("clean_level"),
        "ge_note": (raw.get("geju") or {}).get("ge_note"),
        "tiaohou": (raw.get("tiaohou") or {}).get("summary") if isinstance(raw.get("tiaohou"), dict) else None,
        "xiyong_wangshuai": {k: xw.get(k) for k in ("favored", "disliked", "neutral", "category", "principle", "strength_of_preference")},
        "final_xiyong": {k: fx.get(k) for k in (
            "favored", "disliked", "avoid", "caution", "unselected", "neutral",
            "primary_wuxings", "primary_gan", "decision_status", "decision_scope",
            "effective_source", "disliked_source", "disliked_scope", "note",
        )},
        "element_energy_raw": energy_raw,
        "element_shares": {e: round(element_shares.get(e, 0.0), 6) for e in ELEMENTS},
        "paipan_meta": {k: pm.get(k) for k in ("八字", "日主", "性别", "公历", "原始公历", "农历", "真太阳时校正分钟", "夏令时回拨", "时辰来源", "节气参考公历", "time_convention") if k in pm},
    }

    return Chart(
        name=name,
        sex=sex,
        sex_assumed=sex is None,
        birth={"y": y, "m": m, "d": d, "h": h, "minute": minute, "lon": lon,
               "truesun": bool(truesun), "calendar": calendar, "leap": leap,
               "province": birth.get("province") or "", "city": birth.get("city") or "",
               "time_basis": tb_raw, "lon_assumed": loc_level is not None, "lon_city": loc_city,
               "lon_level": loc_level},
        pillars=pillars,
        day_gan=day_gan,
        day_element=day_element,
        yongshen=yongshen,
        jishen=jishen,
        neutral=neutral,
        primary_wuxings=list(fx.get("primary_wuxings") or []),
        primary_gan=fx.get("primary_gan"),
        tag=raw.get("tag") or (raw.get("wangshuai") or {}).get("tag") or "",
        wangshuai_meta={
            "tag": raw.get("tag") or (raw.get("wangshuai") or {}).get("tag"),
            "ratio_share_f_exact": (raw.get("wangshuai") or {}).get("ratio_share_f_exact"),
            "root_status": (raw.get("wangshuai") or {}).get("root_status"),
            "relation_energy": (raw.get("wangshuai") or {}).get("relation_energy"),
            "climate_energy": (raw.get("wangshuai") or {}).get("climate_energy"),
        },
        shares=shares,
        da_yun=da_yun,
        cl=cl,
        cl_reasons=reasons,
        as_of_year=as_of_year,
        upstream=upstream,
        warnings=list(raw.get("paipan_warnings") or []),
        element_shares=element_shares,
        element_energy_raw=energy_raw,
        element_share_source="upstream_climate_energy" if element_shares else "",
    )


def chart_for_hour(person: dict, hour: int, as_of_year: int = 2026, skip_dayun: bool = False,
                   require_sex: bool = True) -> Chart:
    return build_chart(person, as_of_year=as_of_year, hour_override=hour,
                       skip_dayun=skip_dayun, require_sex=require_sex)


def candidate_hours_for(person: dict | None = None) -> tuple[int, ...]:
    """未知时辰时的候选时辰 provider；群组不得在编排层硬编码 3^m。"""
    return CANDIDATE_HOURS