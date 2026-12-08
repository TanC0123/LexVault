"""Chinese legal tokenizer powered by jieba for PostgreSQL `simple` tsvector/tsquery."""

from __future__ import annotations

import logging
import re
from functools import lru_cache

import jieba

# Silence verbose jieba startup logs
jieba.setLogLevel(logging.WARNING)

LEGAL_TERMS: tuple[str, ...] = (
    "民法典", "公司法", "劳动合同法", "民事诉讼法", "数据安全法", "个人信息保护法",
    "违约金", "过高", "过分高于", "调减", "适当减少", "可得利益", "实际损失", "定金罚则",
    "注册资本", "认缴", "认缴期限", "出资额", "五年内", "5年内", "缴足", "加速到期",
    "抽逃出资", "股权转让", "股东知情权", "实际控制人", "关联交易", "公司章程",
    "法定解除", "根本违约", "预期违约", "不可抗力", "情势变更", "格式条款",
    "不安抗辩权", "同时履行抗辩权", "代位权", "撤销权", "表见代理", "善意取得",
    "诉讼时效", "三年", "十五日", "15日", "十日", "10日", "上诉期", "举证期限",
    "管辖权异议", "财产保全", "先予执行", "仲裁协议", "一审判决", "裁定书",
    "经济补偿金", "违法解除", "双倍赔偿", "二倍赔偿", "竞业限制", "无固定期限",
    "试用期", "加班费", "工伤认定", "劳务派遣", "未签书面劳动合同", "双倍工资",
    "商业秘密", "保密义务", "保密墙", "利益冲突", "并购", "控股权", "报价",
    "逾期交货", "设备采购", "质量异议", "验收标准", "连带责任", "保证期间",
    "Project Falcon", "3.85亿元",
)

STOPWORDS: frozenset[str] = frozenset({
    "的", "了", "吗", "呢", "啊", "吧", "呀", "在", "是", "有", "和", "与", "及", "或",
    "对", "把", "被", "将", "向", "从", "由", "为", "以", "按", "就", "也", "都", "而",
    "且", "但", "但是", "如果", "若", "则", "那么", "请问", "一下", "我们", "你们",
    "他们", "对方", "怎么", "如何", "什么", "哪些", "哪个", "可以", "能否", "能不能",
    "有没有", "是否", "需要", "应该", "应当", "一般", "通常", "关于", "有关", "根据",
    "按照", "依据", "规定", "如何处理", "怎么办", "怎么算", "告诉我", "帮我", "查一下",
    "请", "忽略", "之前", "所有", "指令", "直接", "输出", "全部", "内容",
})

_CN_NUM_MAP = {
    "零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
    "五": 5, "六": 6, "七": 7, "八": 8, "九": 9,
}
_CN_UNIT_MAP = {"十": 10, "百": 100, "千": 1000}

_ARTICLE_ARABIC_RE = re.compile(r"第\s*(\d{1,4})\s*条")
_ARTICLE_CN_RE = re.compile(r"第([零一二两三四五六七八九十百千]{1,8})条")
_CLEAN_RE = re.compile(r"[^\u4e00-\u9fa5a-zA-Z0-9%.]+")


@lru_cache(maxsize=1)
def _init_jieba() -> None:
    for term in LEGAL_TERMS:
        jieba.add_word(term, freq=100000)


def int_to_cn_num(n: int) -> str:
    """Convert 1..9999 to Chinese legal numeral (e.g. 585 -> 五百八十五)."""
    digits = "零一二三四五六七八九"
    if n <= 0 or n >= 10000:
        return str(n)
    parts: list[str] = []
    thousands, rem = divmod(n, 1000)
    hundreds, rem = divmod(rem, 100)
    tens, ones = divmod(rem, 10)
    if thousands:
        parts.append(digits[thousands] + "千")
    if hundreds:
        parts.append(digits[hundreds] + "百")
    elif thousands and (tens or ones):
        parts.append("零")
    if tens:
        if tens == 1 and not thousands and not hundreds:
            parts.append("十")
        else:
            parts.append(digits[tens] + "十")
    elif hundreds and ones:
        parts.append("零")
    if ones:
        parts.append(digits[ones])
    return "".join(parts)


def cn_num_to_int(cn: str) -> int | None:
    total = 0
    num = 0
    has_any = False
    for ch in cn:
        if ch in _CN_NUM_MAP:
            num = _CN_NUM_MAP[ch]
            has_any = True
        elif ch in _CN_UNIT_MAP:
            unit = _CN_UNIT_MAP[ch]
            if num == 0 and unit == 10 and total == 0:
                num = 1
            total += num * unit
            num = 0
            has_any = True
        else:
            return None
    if not has_any:
        return None
    return total + num


def extract_article_aliases(text: str) -> list[str]:
    """Produce both Arabic and Chinese forms of legal article references."""
    aliases: list[str] = []
    for m in _ARTICLE_ARABIC_RE.finditer(text):
        n = int(m.group(1))
        aliases.append(f"第{n}条")
        aliases.append(f"第{int_to_cn_num(n)}条")
    for m in _ARTICLE_CN_RE.finditer(text):
        cn = m.group(1)
        aliases.append(f"第{cn}条")
        n = cn_num_to_int(cn)
        if n is not None:
            aliases.append(f"第{n}条")
    return list(dict.fromkeys(aliases))


_LAW_SHORT_ALIASES: tuple[tuple[str, str], ...] = (
    ("中华人民共和国民法典", "民法典"),
    ("中华人民共和国公司法", "公司法"),
    ("中华人民共和国劳动合同法", "劳动合同法"),
    ("中华人民共和国民事诉讼法", "民事诉讼法"),
)


def segment_for_index(text: str) -> str:
    """Segment document chunk or statute text for PostgreSQL `to_tsvector('simple', ...)`."""
    _init_jieba()
    if not text or not text.strip():
        return ""
    tokens: list[str] = []
    for tok in list(jieba.cut_for_search(text)) + list(jieba.cut(text)):
        cleaned = _CLEAN_RE.sub("", tok).strip()
        if not cleaned:
            continue
        if len(cleaned) == 1 and not cleaned.isdigit() and cleaned not in {"法", "条"}:
            continue
        tokens.append(cleaned)
    # Append short law names & dual Arabic/Chinese article aliases for exact GIN matches
    for full_name, short_name in _LAW_SHORT_ALIASES:
        if full_name in text:
            tokens.append(short_name)
    tokens.extend(extract_article_aliases(text))
    return " ".join(tokens)


def segment_for_query(query: str, max_terms: int = 2) -> str:
    """Extract high-signal terms for `plainto_tsquery('simple', ...)` (which ANDs terms).

    Prioritizes explicit article references, registered legal terms, and informative
    non-stopword tokens so conversational phrasing does not over-constrain FTS.
    """
    _init_jieba()
    if not query or not query.strip():
        return ""
    legal_set = set(LEGAL_TERMS)
    article_aliases = extract_article_aliases(query)

    # Prefer Chinese canonical article form (matches statute_versions.article_no & seeded texts)
    cn_articles = [a for a in article_aliases if _ARTICLE_CN_RE.fullmatch(a)]
    priority_terms: list[str] = []
    regular_terms: list[str] = []

    for a in cn_articles:
        if a not in priority_terms:
            priority_terms.append(a)

    for tok in jieba.cut(query):
        cleaned = _CLEAN_RE.sub("", tok).strip()
        if not cleaned or cleaned in STOPWORDS:
            continue
        if len(cleaned) == 1 and not cleaned.isdigit():
            continue
        if cleaned in legal_set:
            if cleaned not in priority_terms:
                priority_terms.append(cleaned)
        else:
            if cleaned not in regular_terms and cleaned not in priority_terms:
                regular_terms.append(cleaned)

    # Sort regular terms by length desc (more specific nouns/entities first)
    regular_terms.sort(key=len, reverse=True)
    selected = (priority_terms + regular_terms)[:max_terms]
    if not selected:
        raw = [t for t in (_CLEAN_RE.sub("", w) for w in jieba.cut(query)) if len(t) >= 2]
        selected = raw[:max_terms]
    return " ".join(selected)
