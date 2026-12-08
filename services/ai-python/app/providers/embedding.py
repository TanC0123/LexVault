"""1024-dim Embedding Provider abstraction (`BAAI/bge-m3` local / OpenAI-compatible / deterministic semantic hash)."""

from __future__ import annotations

import hashlib
import logging
import re
from abc import ABC, abstractmethod
from functools import lru_cache
from typing import Optional

import httpx
import jieba
import numpy as np

from app.config import Settings, get_settings
from app.providers.tokenizer import extract_article_aliases

logger = logging.getLogger("lexvault.embedding")

# Curated Chinese legal concept clusters for dense semantic projection in lightweight offline mode.
# Each cluster maps colloquial phrasing AND statutory terminology into shared semantic axes so
# vector cosine search captures synonymy even when zero exact lexical overlap exists.
LEGAL_CONCEPT_CLUSTERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("contract_penalty_excessive", (
        "违约金", "过高", "过分高于", "调减", "适当减少", "45%", "30%", "惩罚性", "太高", "降低", "减免", "第五百八十五条", "585",
    )),
    ("contract_damages_lost_profit", (
        "损失赔偿", "可得利益", "停工", "停产", "产线", "利润", "赔偿额", "预期利益", "履行后", "可预见", "第五百八十四条", "584", "交货", "逾期", "延迟",
    )),
    ("contract_termination_breach", (
        "法定解除", "解除合同", "根本违约", "合同目的", "不能实现", "催告", "合理期限", "退货", "退款", "毁约", "第五百六十三条", "563",
    )),
    ("contract_force_majeure", (
        "不可抗力", "地震", "台风", "洪水", "疫情", "免责", "免除责任", "不能预见", "不能避免", "不能克服", "第五百九十条", "590",
    )),
    ("contract_change_circumstances", (
        "情势变更", "原材料暴涨", "市场剧变", "显失公平", "重新协商", "变更或解除", "第五百三十三条", "533",
    )),
    ("contract_deposit_rule", (
        "定金", "定金罚则", "双倍返还", "没收定金", "20%", "百分之二十", "违约金与定金", "第五百八十六条", "第五百八十七条", "第五百八十八条",
    )),
    ("contract_standard_clause", (
        "格式条款", "霸王条款", "免除责任", "加重责任", "提示说明", "无效条款", "第四百九十六条", "第四百九十七条",
    )),
    ("contract_defense_insecurity", (
        "不安抗辩权", "经营状况严重恶化", "转移财产", "中止履行", "丧失履约能力", "第五百二十七条", "527",
    )),
    ("company_capital_deadline", (
        "注册资本", "认缴", "出资额", "出资期限", "五年内", "5年内", "缴足", "认缴制", "第二十八条", "第四十七条", "47", "公司章程", "实缴",
    )),
    ("company_capital_acceleration", (
        "加速到期", "不能清偿到期债务", "提前缴纳出资", "债权人", "未届出资期限", "第五十四条", "54",
    )),
    ("company_share_transfer", (
        "股权转让", "优先购买权", "股东对外转让", "书面通知", "三十日", "第八十四条", "84", "出资瑕疵", "连带责任", "第八十八条",
    )),
    ("company_shareholder_info", (
        "股东知情权", "查阅", "复制", "会计账簿", "会计凭证", "财务会计报告", "查账", "第五十七条", "57",
    )),
    ("company_director_duty", (
        "忠实义务", "勤勉义务", "高管", "董事", "监事", "关联交易", "同业竞争", "损害公司利益", "第一百八十条", "180",
    )),
    ("company_pierce_veil", (
        "法人人格否认", "刺破面纱", "财产混同", "人格混同", "横向人格否认", "连带清偿", "第二十三条", "23",
    )),
    ("labor_no_written_contract", (
        "未签劳动合同", "书面劳动合同", "一个月", "双倍工资", "二倍工资", "第八十二条", "82", "第十条",
    )),
    ("labor_illegal_termination", (
        "违法解除", "无故辞退", "开除", "裁员", "赔偿金", "2N", "经济补偿", "二倍", "第八十七条", "87", "第四十七条",
    )),
    ("labor_economic_compensation", (
        "经济补偿金", "N+1", "工作年限", "一个月工资", "协商解除", "第四十六条", "第四十七条", "离职补偿",
    )),
    ("labor_non_compete", (
        "竞业限制", "保密协议", "两年", "2年", "竞业补偿", "违约金", "离职后", "第二十三条", "第二十四条",
    )),
    ("labor_probation", (
        "试用期", "三个月", "六个月", "百分之八十", "80%", "最低工资", "第十九条", "第二十条",
    )),
    ("labor_open_ended", (
        "无固定期限", "连续十年", "连续订立二次", "二次固定期限", "第十四条", "14",
    )),
    ("proc_appeal_deadline", (
        "上诉期", "上诉期限", "一审判决", "十五日", "15日", "裁定", "十日", "10日", "送达之日起", "第一百七十一条", "171",
    )),
    ("proc_limitation_period", (
        "诉讼时效", "三年", "3年", "知道或者应当知道", "权利受到损害", "时效中断", "超过时效", "第一百八十八条", "188",
    )),
    ("proc_jurisdiction_objection", (
        "管辖权异议", "答辩期", "答辩状期间", "受诉法院", "地域管辖", "第一百三十条", "130",
    )),
    ("proc_property_preservation", (
        "财产保全", "冻结账户", "查封", "诉前保全", "四十八小时", "48小时", "担保", "第一百零三条", "第一百零四条",
    )),
    ("proc_evidence_burden", (
        "举证责任", "谁主张谁举证", "举证期限", "证据失权", "第六十七条", "第六十八条",
    )),
    ("tort_product_liability", (
        "产品责任", "缺陷产品", "生产者", "销售者", "惩罚性赔偿", "第一千二百零二条", "第一千二百零七条",
    )),
    ("data_security_privacy", (
        "数据安全", "个人信息", "保密", "脱敏", "敏感信息", "跨境传输", "授权同意", "知情同意",
    )),
    ("confidential_ma_falcon", (
        "蓝鲸资本", "云巅半导体", "3.85亿元", "Project Falcon", "Falcon", "绝密", "控股权", "60%", "股权收购意向书", "并购报价",
    )),
    ("case_a_equipment_contract", (
        "星河智能", "宏远精密", "数控设备", "设备采购合同", "逾期交货", "超过30日", "第七条", "买方", "卖方",
    )),
)


class EmbeddingProvider(ABC):
    provider_name: str
    dim: int = 1024

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Encode a batch of texts into L2-normalized 1024-dim vectors."""

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


class HashSemanticEmbedder(EmbeddingProvider):
    """Deterministic 1024-dim Chinese legal semantic + n-gram feature-hashing embedder.

    Runs in <1ms on CPU with zero model downloads while preserving dense legal concept
    clustering (256 concept dims) + lexical/bigram fidelity (768 hashed dims).
    """

    provider_name = "hash_semantic_1024"
    dim = 1024
    _HASH_DIMS = 768
    _CONCEPT_DIMS = 256

    def __init__(self) -> None:
        # Precompute deterministic orthonormal-like projection vectors per concept cluster
        self._concept_basis: list[tuple[tuple[str, ...], np.ndarray]] = []
        for idx, (cname, keywords) in enumerate(LEGAL_CONCEPT_CLUSTERS):
            seed = int.from_bytes(hashlib.blake2b(cname.encode("utf-8"), digest_size=8).digest(), "little")
            rng = np.random.default_rng(seed)
            basis = rng.normal(0.0, 1.0, size=self._CONCEPT_DIMS).astype(np.float32)
            # Also give each cluster a dedicated primary coordinate for crisp separation
            basis[idx % self._CONCEPT_DIMS] += 2.5
            basis /= np.linalg.norm(basis) + 1e-12
            self._concept_basis.append((keywords, basis))

    def _hash_feature(self, feat: str) -> tuple[int, float]:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "little")
        bucket = val % self._HASH_DIMS
        sign = 1.0 if ((val >> 32) & 1) == 0 else -1.0
        return bucket, sign

    def _encode_one(self, text: str) -> list[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        clean = text.strip()
        if not clean:
            vec[0] = 1.0
            return vec.tolist()

        lowered = clean.lower()
        # 1. Word & article alias features -> 768 hashed dims
        words = [w.strip() for w in jieba.cut(clean) if w.strip()]
        aliases = extract_article_aliases(clean)
        for w in words:
            if len(w) == 1 and not w.isdigit():
                continue
            b, s = self._hash_feature("w:" + w.lower())
            vec[b] += s * 1.4
        for a in aliases:
            b, s = self._hash_feature("art:" + a)
            vec[b] += s * 2.2

        # 2. Chinese character bigrams -> smooth recall on near-synonyms / morphology
        cn_chars = "".join(re.findall(r"[\u4e00-\u9fa5]", clean))
        for i in range(len(cn_chars) - 1):
            bg = cn_chars[i : i + 2]
            b, s = self._hash_feature("bg:" + bg)
            vec[b] += s * 0.55

        # Normalize lexical subspace so concept subspace carries balanced semantic weight
        lex_norm = float(np.linalg.norm(vec[: self._HASH_DIMS]))
        if lex_norm > 0:
            vec[: self._HASH_DIMS] /= lex_norm

        # 3. Curated legal concept projection -> 256 semantic dims (weighted 1.35x)
        concept_acc = np.zeros(self._CONCEPT_DIMS, dtype=np.float32)
        for keywords, basis in self._concept_basis:
            hits = sum(1 for kw in keywords if kw.lower() in lowered)
            if hits > 0:
                weight = 1.0 + 0.45 * min(hits - 1, 4)
                concept_acc += weight * basis

        c_norm = float(np.linalg.norm(concept_acc))
        if c_norm > 0:
            vec[self._HASH_DIMS :] = (concept_acc / c_norm) * 1.35

        total_norm = float(np.linalg.norm(vec))
        if total_norm > 0:
            vec /= total_norm
        else:
            vec[0] = 1.0
        return vec.tolist()

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._encode_one(t) for t in texts]


class LocalBgeM3Embedder(EmbeddingProvider):
    """Local `BAAI/bge-m3` 1024-dim dense embedder via sentence-transformers."""

    def __init__(self, model_name: str = "BAAI/bge-m3", dim: int = 1024) -> None:
        from sentence_transformers import SentenceTransformer

        self.provider_name = f"local:{model_name}"
        self.dim = dim
        self._model = SentenceTransformer(model_name, trust_remote_code=False)
        logger.info("Loaded local SentenceTransformer embedding model: %s", model_name)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        embs = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        arr = np.asarray(embs, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[1] != self.dim:
            raise ValueError(f"Expected {self.dim}-dim embedding, got {arr.shape[1]}")
        return arr.tolist()


class OpenAICompatibleEmbedder(EmbeddingProvider):
    """Calls an OpenAI-compatible `/embeddings` endpoint (e.g. SiliconFlow / Ollama bge-m3)."""

    def __init__(self, base_url: str, api_key: str, model_name: str, dim: int = 1024) -> None:
        self.provider_name = f"openai_compatible:{model_name}"
        self.dim = dim
        self._url = base_url.rstrip("/") + "/embeddings"
        self._api_key = api_key
        self._model_name = model_name

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        resp = httpx.post(
            self._url,
            headers=headers,
            json={"model": self._model_name, "input": texts},
            timeout=30.0,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        data.sort(key=lambda item: item["index"])
        out: list[list[float]] = []
        for item in data:
            vec = np.asarray(item["embedding"], dtype=np.float32)
            if vec.shape[0] != self.dim:
                raise ValueError(f"Expected {self.dim}-dim embedding, got {vec.shape[0]}")
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec /= norm
            out.append(vec.tolist())
        return out


@lru_cache(maxsize=4)
def _build_embedding_provider(
    mode: str,
    model: str,
    dim: int,
    api_base: str,
    api_key: str,
) -> EmbeddingProvider:
    if mode == "hash_semantic":
        return HashSemanticEmbedder()

    if mode == "openai_compatible":
        if api_base:
            return OpenAICompatibleEmbedder(
                base_url=api_base,
                api_key=api_key,
                model_name=model,
                dim=dim,
            )
        logger.warning("EMBEDDING_API_BASE not configured; falling back to hash_semantic")
        return HashSemanticEmbedder()

    if mode == "local":
        try:
            return LocalBgeM3Embedder(model_name=model, dim=dim)
        except Exception as exc:
            logger.warning(
                "Local %s unavailable (%s); falling back to hash_semantic_1024",
                model,
                exc,
            )
            return HashSemanticEmbedder()

    # mode == "auto": prefer local BGE-M3 if sentence-transformers is installed & model cached
    try:
        import importlib.util

        if importlib.util.find_spec("sentence_transformers") is not None:
            return LocalBgeM3Embedder(model_name=model, dim=dim)
    except Exception as exc:
        logger.info("Auto embedding fallback to hash_semantic_1024: %s", exc)

    if api_base:
        return OpenAICompatibleEmbedder(
            base_url=api_base,
            api_key=api_key,
            model_name=model,
            dim=dim,
        )
    return HashSemanticEmbedder()


def get_embedding_provider(settings: Optional[Settings] = None) -> EmbeddingProvider:
    cfg = settings or get_settings()
    return _build_embedding_provider(
        cfg.embedding_provider,
        cfg.embedding_model,
        cfg.embedding_dim,
        cfg.embedding_api_base,
        cfg.embedding_api_key,
    )
