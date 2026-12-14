# -*- coding: utf-8 -*-
"""B2B Enterprise Lead 4-Dimensional 100-Point Scorer

评分模型（100 分）：
  A 规模/坐席潜力 30  企业 SaaS 按坐席计费，规模直接决定客单价
  B 行业画像 25      对齐目标企业行业画像分级
  C 岗位信号 30      在招 AI/算法岗 = 真实预算投入
  D 痛点信号 15      对齐高频自动化与交付痛点

用法：
  python score_boss_leads.py --input-dir <company-result目录> --out-dir <产出目录>
"""
import argparse
import csv
import glob
import html
import json
import os
import re
from collections import Counter

# ---------- A 规模/坐席潜力（30）----------
# 取值来自 BOSS 官方规模目录，档位名称固定
SCALE_SCORE = {
    "500-999人": 30,
    "1000-9999人": 30,
    "100-499人": 26,
    "10000人以上": 18,
    "20-99人": 8,
    "0-20人": 0,
}
SCALE_DEFAULT = 12

# ---------- B 行业画像（25）----------
# 取值来自 BOSS 官方行业目录，用包含匹配兜住不同写法
INDUSTRY_HIGH = [  # 25
    "计算机软件", "人工智能", "大数据", "半导体/芯片", "电子/半导体/集成电路",
]
INDUSTRY_MID = [  # 22
    "医疗健康", "医疗器械", "生物/制药", "医疗研发外包", "IVD", "游戏",
    "基金", "证券/期货", "铁路/船舶/航空/航天制造", "检测/认证/知识产权",
    "物流/仓储", "交通/运输", "云计算", "物联网", "信息安全",
]
INDUSTRY_LOW = [  # 18
    "仪器仪表/工业自动化", "机械设备/机电/重工", "自动化设备", "汽车研发/制造",
    "新能源汽车", "汽车智能网联", "汽车零部件", "通信/网络设备",
    "计算机/通信/其他电子设备", "智能硬件/消费电子", "电子/硬件开发",
    "进出口贸易", "广告/公关/会展", "文化艺术/娱乐", "企业服务", "互联网",
]
INDUSTRY_BASE = [  # 10
    "银行", "保险", "投资/融资", "互联网金融", "房地产开发经营", "咨询",
    "财务/审计/税务", "化工", "批发/零售", "石油/石化", "电力/热力/燃气/水利",
]
INDUSTRY_EXCLUDE = [  # 剔除
    "人力资源服务", "培训/辅导机构", "职业培训", "学前教育", "学校/学历教育",
    "翻译", "家政服务", "婚庆/摄影", "美容", "美发", "保健/养生",
]

# ---------- C 岗位信号（30）----------
# C1 真 AI 岗：能区分「真做 AI」和「挂羊头卖狗肉」
AI_STRONG = [
    "算法", "机器学习", "深度学习", "大模型", "llm", "nlp", "自然语言",
    "计算机视觉", "视觉算法", "图像算法", "语音识别", "语音算法", "推荐算法",
    "aigc", "多模态", "数据科学家", "人工智能", "强化学习", "模型训练",
    "模型推理", "prompt", "rag", "知识图谱",
]
# C2 研发规模岗
DEV_JOBS = [
    "java", "python", "c++", "前端", "后端", "全栈", "嵌入式", "fpga",
    "ic验证", "数字ic", "模拟ic", "测试开发", "架构师", "golang", "go开发",
    "php", "android", "ios", "运维", "devops", "研发工程师", "软件开发",
    "系统工程师", "数据开发", "大数据开发", "安全工程师", "云原生", "k8s",
]

# ---------- D 痛点信号（15，可叠加封顶）----------
PAIN_RULES = [
    (5, ["erp", "实施顾问", "信息化", "mes", "系统集成", "it运维", "运维工程师", "sap"]),
    (5, ["亚马逊", "跨境", "tiktok", "独立站", "海外运营", "外贸", "shopify"]),
    (5, ["芯片", "fpga", "eda", "ic设计", "ic验证", "半导体", "嵌入式", "集成电路"]),
    (4, ["报告", "标书", "专利", "文案", "内容运营", "编辑", "文档", "写作"]),
    (4, ["数据分析", "bi", "数据工程", "大数据", "报表", "数据仓库", "数仓"]),
    (3, ["售前", "解决方案", "fae", "技术支持", "技术文档", "交付"]),
]

EXCLUDE_NAME_KEYWORDS = [
    "人力", "人才", "外包", "派遣", "培训", "教育", "学校", "学院",
]

# 已知 IT 外包/人力服务商：规模大、招人多，容易被误判为高意向。
# 不直接剔除，改为行业降分 + 备注标注，交给人判断是否为自研团队。
OUTSOURCE_HINTS = [
    "柯莱特", "佰钧成", "思芮", "中软国际", "软通动力", "文思海辉", "博彦",
    "京北方", "法本", "慧博", "微创软件", "润和软件", "诚迈", "拓维",
    "东软", "浪潮", "海辉", "纬创", "埃森哲", "Infosys", "塔塔",
    "中电金信", "中电文思海辉", "软维",
]

# 招聘岗位本身是外包/驻场 → 说明招人去做甲方项目，不是自研团队
EXCLUDE_JOB_KEYWORDS = ["外包", "驻场", "外派", "人力外包", "驻场开发"]

# 互联网大厂：自建 AI 能力强、决策链极长，198 元/坐席的产品很难打进去
BIG_TECH_HINTS = [
    "京东", "小红书", "百度", "阿里", "腾讯", "字节", "美团", "拼多多",
    "小米", "网易", "快手", "滴滴", "蚂蚁", "哔哩哔哩", "B站", "携程",
    "贝壳", "搜狐", "新浪", "360", "完美世界", "微博", "去哪儿", "爱奇艺",
]
BIG_TECH_PENALTY = 12

HIGH_THRESHOLD = 72
MID_THRESHOLD = 55


def norm_company(name: str) -> str:
    """公司名归一化，用于无 brand_id 时的合并。"""
    text = str(name or "").strip()
    text = re.sub(r"[（(].*?[)）]", "", text)
    for word in ("北京", "市", "有限公司", "股份", "科技", "技术", "公司", " "):
        text = text.replace(word, "")
    return text


def parse_scale(scale_name: str, business_items: dict) -> tuple[int, str]:
    """返回 (分值, 说明)。规模缺失时用工商信息参保人数折算。"""
    scale = str(scale_name or "").strip()
    if scale in SCALE_SCORE:
        value = SCALE_SCORE[scale]
        note = scale
        if value == 0:
            note = f"{scale}（规模过小，坐席撑不起来）"
        return value, note
    count = None
    for key, val in (business_items or {}).items():
        if "参保人数" in str(key):
            digits = re.sub(r"[^\d]", "", str(val))
            if digits:
                count = int(digits)
                break
    if count is None:
        return SCALE_DEFAULT, f"规模未知（{scale or '缺'}），按默认计"
    if count >= 10000:
        return 18, f"参保 {count} 人"
    if count >= 500:
        return 30, f"参保 {count} 人"
    if count >= 100:
        return 26, f"参保 {count} 人"
    if count >= 20:
        return 8, f"参保 {count} 人"
    return 0, f"参保 {count} 人（过小）"


def score_industry(industry: str, product_intro: str, company_intro: str) -> tuple[int, str]:
    text = str(industry or "").strip()
    for rule in INDUSTRY_EXCLUDE:
        if rule in text:
            return -1, f"{text}（非目标行业）"
    for rule in INDUSTRY_HIGH:
        if rule in text:
            return 25, text
    for rule in INDUSTRY_MID:
        if rule in text:
            return 22, text
    for rule in INDUSTRY_LOW:
        if rule in text:
            return 18, text
    for rule in INDUSTRY_BASE:
        if rule in text:
            return 10, text
    # 行业缺失时用介绍文本兜底
    blob = f"{product_intro} {company_intro}"
    if any(word in blob for word in ("软件开发", "系统", "平台", "SaaS", "saas")):
        return 18, f"{text or '行业缺失'}（按软件类兜底）"
    if any(word in blob for word in ("制造", "工厂", "生产", "产线")):
        return 16, f"{text or '行业缺失'}（按制造类兜底）"
    return 10, text or "行业缺失"


def score_jobs(job_names: list[str]) -> tuple[int, str, bool]:
    """返回 (分值, 说明, 是否有技术岗)。"""
    blob = " | ".join(str(x) for x in job_names if x)
    low = blob.lower()
    ai_hits = [k for k in AI_STRONG if k in low]
    dev_hits = [k for k in DEV_JOBS if k in low]

    ai_count = len({name for name in job_names for k in AI_STRONG if k in str(name).lower()})
    dev_count = len({name for name in job_names for k in DEV_JOBS if k in str(name).lower()})

    if ai_count >= 3:
        c1, ai_note = 20, f"{ai_count} 个真 AI 岗在招"
    elif ai_count >= 1:
        c1, ai_note = 14, f"{ai_count} 个真 AI 岗在招"
    elif any(k in low for k in ("数据", "bi", "数据分析", "大数据", "报表")):
        c1, ai_note = 8, "数据/BI 岗在招，无明确算法岗"
    else:
        c1, ai_note = 0, "未见 AI/算法岗"

    if dev_count >= 5:
        c2, dev_note = 10, f"研发岗 {dev_count} 类，研发盘子大"
    elif dev_count >= 2:
        c2, dev_note = 7, f"研发岗 {dev_count} 类"
    elif dev_count >= 1:
        c2, dev_note = 4, f"研发岗 {dev_count} 类"
    else:
        c2, dev_note = 0, "未见研发岗"

    has_tech = bool(ai_hits or dev_hits)
    note = "；".join(x for x in (ai_note, dev_note) if x)
    return c1 + c2, note, has_tech


def score_pain(job_names: list[str]) -> tuple[int, str]:
    blob = " | ".join(str(x) for x in job_names if x).lower()
    total = 0
    notes = []
    for weight, keywords in PAIN_RULES:
        if any(k in blob for k in keywords):
            total += weight
            notes.append(keywords[0])
    return min(total, 15), ("+".join(notes) if notes else "无显性痛点信号")


def load_json_files(input_dir: str) -> list[dict]:
    pattern = os.path.join(input_dir, "boss_companies_*.json")
    files = sorted(glob.glob(pattern))
    return files


def merge_companies(files: list[dict]) -> tuple[list[dict], list[str]]:
    merged: dict[str, dict] = {}
    order: list[str] = []
    sources: list[str] = []
    for path in files:
        try:
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue
        sources.append(os.path.basename(path))
        for company in data.get("companies") or []:
            key = str(company.get("encrypt_brand_id") or "").strip()
            if not key:
                key = "name:" + norm_company(company.get("brand_name"))
            if key in merged:
                old = merged[key]
                names = list(
                    dict.fromkeys(
                        [*old.get("matched_job_names", []), *company.get("matched_job_names", [])]
                    )
                )
                old["matched_job_names"] = names
                old["matched_job_count"] = int(old.get("matched_job_count", 0)) + int(
                    company.get("matched_job_count", 0)
                )
                for field in ("brand_industry", "brand_scale_name", "company_url"):
                    if not old.get(field) and company.get(field):
                        old[field] = company.get(field)
                for field in ("company_intro", "product_intro", "business_info", "company_addresses",
                              "business_info_items", "executive_intro"):
                    if not old.get(field) and company.get(field):
                        old[field] = company.get(field)
            else:
                merged[key] = dict(company)
                order.append(key)
    return [merged[k] for k in order], sources


def flatten_address(company: dict) -> str:
    addresses = company.get("company_addresses") or []
    if isinstance(addresses, list):
        return "；".join(str(x).strip() for x in addresses if str(x).strip())
    return str(addresses or "").strip()


def flatten_business(company: dict) -> str:
    items = company.get("business_info_items") or {}
    if isinstance(items, dict) and items:
        return "；".join(f"{k}: {v}" for k, v in items.items() if str(v).strip())
    return str(company.get("business_info") or "").strip()


def load_history_names(history_paths: list[str]) -> set[str]:
    names = set()
    for path in history_paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path, encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    for field in ("公司名称", "company", "公司"):
                        value = row.get(field)
                        if value:
                            names.add(norm_company(value))
                            names.add(str(value).strip())
                            break
        except (OSError, UnicodeDecodeError):
            continue
    return names


def build_reason(parts: list[tuple[str, int, str]]) -> str:
    return "；".join(f"{label}{'+' if value >= 0 else ''}{value}：{note}" for label, value, note in parts)


def evaluate(company: dict, history: set[str]) -> tuple[dict | None, str]:
    name = str(company.get("brand_name") or "").strip()
    if not name:
        return None, "缺少公司名"

    # 剔除：历史名单重复
    if norm_company(name) in history or name in history:
        return None, "已在历史名单中，避免重复触达"
    # 剔除：公司名含外包/培训等
    for word in EXCLUDE_NAME_KEYWORDS:
        if word in name:
            return None, f"公司名含「{word}」，非目标客户"

    jobs = [str(x).strip() for x in (company.get("matched_job_names") or []) if str(x).strip()]
    business_items = company.get("business_info_items") or {}
    if not isinstance(business_items, dict):
        business_items = {}

    scale_value, scale_note = parse_scale(company.get("brand_scale_name"), business_items)
    if scale_value == 0:
        return None, f"规模过小：{scale_note}"

    # 地域过滤：招聘城市是北京，不代表公司在北京。用户要地缘可拜访的客户。
    address = flatten_address(company)
    if address and "北京" not in address:
        return None, f"公司不在北京（{address[:30]}）"

    industry_value, industry_note = score_industry(
        company.get("brand_industry"),
        str(company.get("product_intro") or ""),
        str(company.get("company_intro") or ""),
    )
    if industry_value < 0:
        return None, f"行业不符：{industry_note}"

    # 招聘岗位本身是外包/驻场 → 说明在给甲方堆人头，不是自研团队
    if any(word in " ".join(jobs) for word in EXCLUDE_JOB_KEYWORDS):
        return None, "招聘的是外包/驻场岗，非自研团队"

    # IT 外包/人力服务商：规模大、招人多，容易刷高分数，降行业分并标注。
    # 注意：BOSS 品牌名常不暴露「外包」字样（如「纬致芯创」实为纬创软件、「Centific」实为文思海辉），
    # 因此同时扫描工商信息里的曾用名/经营范围来兜底识别。
    caution = ""
    biz_blob = " ".join([
        name,
        str(company.get("business_info") or ""),
        str(company.get("company_intro") or ""),
        str(company.get("product_intro") or ""),
    ])
    if any(hint in biz_blob for hint in OUTSOURCE_HINTS):
        industry_value = min(industry_value, 10)
        industry_note += "（疑似 IT 外包/人力服务，需确认自研团队）"
        caution = "疑似 IT 外包/人力服务，需确认是否为自研团队"

    job_value, job_note, has_tech = score_jobs(jobs)
    if not has_tech:
        return None, "命中的岗位无技术岗，疑似销售/职能岗"

    pain_value, pain_note = score_pain(jobs)

    # 互联网大厂：自建 AI 能力强、决策链极长，198 元/坐席的产品很难打进去
    is_big_tech = any(hint in name for hint in BIG_TECH_HINTS)
    if is_big_tech:
        caution = "；".join(
            x for x in (caution, "互联网大厂，自建 AI 能力强、决策链长，建议走集团采购") if x
        )

    total = scale_value + industry_value + job_value + pain_value - (
        BIG_TECH_PENALTY if is_big_tech else 0
    )
    parts = [
        ("规模", scale_value, scale_note),
        ("行业", industry_value, industry_note),
        ("岗位", job_value, job_note),
        ("痛点", pain_value, pain_note),
    ]
    if is_big_tech:
        parts.append(("大厂", -BIG_TECH_PENALTY, "自建 AI 能力强、决策链长"))
    reason = build_reason(parts)

    if total >= HIGH_THRESHOLD:
        level, action = "高意向", "本周重点跟进：电话+微信直连，约 10 分钟演示"
    elif total >= MID_THRESHOLD:
        level, action = "中意向", "发资料 + 加微信培育，两周后二次触达"
    else:
        level, action = "低意向", "暂不主动触达，留档观察"

    return {
        "意向级别": level,
        "总分": total,
        "公司名称": name,
        "规模": str(company.get("brand_scale_name") or "").strip(),
        "BOSS行业": str(company.get("brand_industry") or "").strip(),
        "命中岗位数": len(jobs),
        "命中岗位名": "、".join(jobs[:12]),
        "评分理由": reason,
        "建议动作": action,
        "官网": "",
        "BOSS公司链接": str(company.get("company_url") or "").strip(),
        "地址": flatten_address(company),
        "工商信息": flatten_business(company),
        "公开邮箱": "",
        "总机电话": "",
        "联系人": "",
        "职务": "",
        "信息来源": f"BOSS 直聘（{str(company.get('brand_stage_name') or '').strip() or '未标注融资阶段'}）",
        "备注": "；".join(x for x in (caution, "地址未抓取到，所属地待确认" if not address else "") if x),
    }, ""


FIELDS = [
    "意向级别", "总分", "公司名称", "规模", "BOSS行业", "命中岗位数", "命中岗位名",
    "评分理由", "建议动作", "官网", "BOSS公司链接", "地址", "工商信息",
    "公开邮箱", "总机电话", "联系人", "职务", "信息来源", "备注",
]

LEVEL_COLOR = {"高意向": "#e23e3e", "中意向": "#f5a623", "低意向": "#9aa5b1"}


def render_html(items: list[dict], sources: list[str], out_path: str) -> None:
    esc = html.escape
    groups: dict[str, list[dict]] = {"高意向": [], "中意向": [], "低意向": []}
    for item in items:
        groups.setdefault(item["意向级别"], []).append(item)

    cards = ""
    for level in ("高意向", "中意向", "低意向"):
        lst = groups.get(level) or []
        if not lst:
            continue
        color = LEVEL_COLOR[level]
        tip = {"高意向": "优先电话+演示", "中意向": "培育跟进", "低意向": "月度触达"}[level]
        cards += f'''
    <div style="margin:28px 0 10px;font-size:19px;font-weight:700;color:{color};display:flex;align-items:center;gap:10px;">
      <span style="background:{color};color:#fff;border-radius:6px;padding:2px 12px;font-size:15px;">{level}</span>
      <span style="font-size:14px;color:#666;font-weight:400;">{len(lst)} 家 · {tip}</span>
    </div>'''
        for it in lst:
            score = int(it["总分"])
            score_color = "#e23e3e" if score >= 78 else "#f5a623" if score >= 60 else "#9aa5b1"
            jobs = esc(str(it["命中岗位名"])[:120])
            cards += f'''
    <div style="background:#fff;border:1px solid #e6e9ef;border-radius:12px;padding:16px 18px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.04);">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
        <div style="min-width:280px;flex:1;">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span style="font-size:16px;font-weight:700;color:#1a2333;">{esc(it["公司名称"])}</span>
            <span style="font-size:12px;color:#8892a6;background:#f2f4f7;border-radius:10px;padding:1px 10px;">{esc(it["BOSS行业"])}</span>
            <span style="font-size:12px;color:#8892a6;background:#f2f4f7;border-radius:10px;padding:1px 10px;">{esc(it["规模"])}</span>
          </div>
          <div style="margin-top:6px;font-size:12px;color:#8892a6;">在招岗位（{it["命中岗位数"]}）：{jobs}</div>
          <div style="margin-top:8px;font-size:13px;color:#4a5568;line-height:1.6;">{esc(it["评分理由"])}</div>
          <div style="margin-top:8px;font-size:13px;color:#1a66ff;font-weight:600;">▶ {esc(it["建议动作"])}</div>
        </div>
        <div style="text-align:right;min-width:150px;">
          <div style="font-size:26px;font-weight:800;color:{score_color};">{score}<span style="font-size:13px;color:#8892a6;font-weight:400;">/100</span></div>
          <div style="height:6px;width:140px;background:#eef1f5;border-radius:3px;margin:4px 0 6px auto;">
            <div style="height:6px;width:{score}%;background:{score_color};border-radius:3px;"></div>
          </div>
          <div style="font-size:13px;">{esc(it["总机电话"] or "电话待补")}</div>
          <div style="font-size:12px;color:#666;word-break:break-all;">{esc(it["公开邮箱"] or "邮箱待补")}</div>
          <button onclick="navigator.clipboard.writeText('{esc(it["公司名称"])}');this.textContent='已复制✓';setTimeout(()=>this.textContent='复制公司名',1200)"
            style="margin-top:8px;background:#1a66ff;color:#fff;border:none;border-radius:6px;padding:4px 12px;font-size:12px;cursor:pointer;">复制公司名</button>
        </div>
      </div>
    </div>'''

    doc = f'''<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EnterpriseAI 企业版 · 北京高意向名单</title></head>
<body style="margin:0;background:#f5f7fa;font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;">
<div style="max-width:980px;margin:0 auto;padding:24px 16px 60px;">
  <div style="background:linear-gradient(135deg,#1a2333,#2d3a55);border-radius:16px;padding:28px 28px 22px;color:#fff;">
    <div style="font-size:24px;font-weight:800;">EnterpriseAI 企业版 · 北京高意向客户</div>
    <div style="margin-top:8px;font-size:14px;color:#b8c4d8;">共 {len(items)} 家 · 按「规模30 + 行业25 + 岗位30 + 痛点15」打分 · 数据源 BOSS 直聘在招岗位</div>
    <div style="display:flex;gap:24px;margin-top:18px;flex-wrap:wrap;">
      <div><div style="font-size:30px;font-weight:800;color:#ff8a8a;">{len(groups["高意向"])}</div><div style="font-size:12px;color:#b8c4d8;">高意向</div></div>
      <div><div style="font-size:30px;font-weight:800;color:#ffc069;">{len(groups["中意向"])}</div><div style="font-size:12px;color:#b8c4d8;">中意向</div></div>
      <div><div style="font-size:30px;font-weight:800;color:#9fb0c8;">{len(groups["低意向"])}</div><div style="font-size:12px;color:#b8c4d8;">低意向</div></div>
    </div>
  </div>
  {cards}
</div></body></html>'''
    with open(out_path, "w", encoding="utf-8") as handle:
        handle.write(doc)


def main() -> None:
    parser = argparse.ArgumentParser(description="BOSS 直聘高意向客户打分")
    parser.add_argument("--input-dir", required=True, help="company-result 目录")
    parser.add_argument("--out-dir", required=True, help="产出目录")
    parser.add_argument("--history", nargs="*", default=[], help="历史名单 CSV，用于去重")
    parser.add_argument("--top", type=int, default=30, help="最多输出多少家")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    files = load_json_files(args.input_dir)
    if not files:
        raise SystemExit(f"未在 {args.input_dir} 找到 boss_companies_*.json")

    companies, sources = merge_companies(files)
    history = load_history_names(args.history)

    scored: list[dict] = []
    excluded: list[dict] = []
    for company in companies:
        item, reason = evaluate(company, history)
        if item is None:
            excluded.append({
                "公司名称": str(company.get("brand_name") or "").strip(),
                "BOSS行业": str(company.get("brand_industry") or "").strip(),
                "规模": str(company.get("brand_scale_name") or "").strip(),
                "命中岗位名": "、".join(str(x) for x in (company.get("matched_job_names") or [])[:8]),
                "剔除原因": reason,
            })
        else:
            scored.append(item)

    scored.sort(key=lambda x: (-int(x["总分"]), -int(x["命中岗位数"])))
    top = scored[: args.top]

    stamp = "2026-08-31"
    csv_path = os.path.join(args.out_dir, f"{stamp}_B2B高意向企业名单.csv")
    html_path = os.path.join(args.out_dir, f"{stamp}_B2B高意向企业名单.html")
    raw_path = os.path.join(args.out_dir, "boss_raw_merged.csv")
    exclude_path = os.path.join(args.out_dir, "排除名单.csv")

    with open(csv_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(top)

    with open(exclude_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["公司名称", "BOSS行业", "规模", "命中岗位名", "剔除原因"]
        )
        writer.writeheader()
        writer.writerows(excluded)

    with open(raw_path, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["公司名称", "BOSS行业", "规模", "命中岗位数", "命中岗位名", "BOSS公司链接", "地址"])
        for company in companies:
            writer.writerow([
                str(company.get("brand_name") or "").strip(),
                str(company.get("brand_industry") or "").strip(),
                str(company.get("brand_scale_name") or "").strip(),
                len(company.get("matched_job_names") or []),
                "、".join(str(x) for x in (company.get("matched_job_names") or [])),
                str(company.get("company_url") or "").strip(),
                flatten_address(company),
            ])

    render_html(top, sources, html_path)

    print(f"读取文件：{len(files)} 个 → {', '.join(sources)}")
    print(f"合并后公司：{len(companies)} 家")
    print(f"通过筛选：{len(scored)} 家（其中 {len(top)} 家入名单）")
    print(f"剔除：{len(excluded)} 家")
    print("分级：", dict(Counter(it["意向级别"] for it in top)))
    print("\nTOP 榜单：")
    for it in top[:15]:
        print(f"  {it['总分']:>3}  {it['意向级别']}  {it['公司名称']}  [{it['BOSS行业']}/{it['规模']}]")
        print(f"       {it['评分理由']}")
    print(f"\nCSV : {csv_path}")
    print(f"HTML: {html_path}")


if __name__ == "__main__":
    main()
