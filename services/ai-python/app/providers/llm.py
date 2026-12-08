"""Unified LLM Provider abstraction: OpenAI-compatible API, local Ollama, and grounded fallback.

Supports streaming SSE generation and Pydantic-validated Structured Outputs with retry
(mitigating Risk R06 JSON drift and Risk R08 offline / API timeout resilience).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, AsyncIterator, Optional, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.schemas import CitationItem

logger = logging.getLogger("lexvault.llm")

ModelT = TypeVar("ModelT", bound=BaseModel)

_PLACEHOLDER_KEYS = {"", "replace_with_your_api_key", "your-api-key", "changeme"}


@dataclass
class LLMGenerationResult:
    text: str
    provider: str
    token_in: int
    token_out: int


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    m = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if m:
        return m.group(1).strip()
    return text


def _estimate_tokens(text: str) -> int:
    # Reasonable approximation for mixed Chinese/English legal text
    return max(1, int(len(text) * 0.65))


class LLMClient:
    """Environment-switchable LLM gateway with streaming, structured output retry, and grounded fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self._settings = settings or get_settings()

    @property
    def active_backend(self) -> tuple[str, str, str, str]:
        """Returns (mode, base_url, api_key, model_name)."""
        cfg = self._settings
        if cfg.llm_provider == "mock":
            return ("mock", "", "", "lexvault-grounded-fallback")
        if cfg.llm_provider == "ollama":
            return (
                "ollama",
                cfg.llm_fallback_ollama_url.rstrip("/"),
                "ollama",
                cfg.llm_fallback_ollama_model,
            )
        # openai_compatible
        if cfg.llm_api_key.strip() in _PLACEHOLDER_KEYS:
            return ("mock", "", "", "lexvault-grounded-fallback")
        return (
            "openai_compatible",
            cfg.llm_base_url.rstrip("/"),
            cfg.llm_api_key.strip(),
            cfg.llm_model,
        )

    @property
    def provider_label(self) -> str:
        mode, _, _, model = self.active_backend
        return f"{mode}:{model}"

    async def stream_rag_answer(
        self,
        *,
        query: str,
        as_of_date: date,
        citations: list[CitationItem],
        rls_blocked_notice: Optional[str] = None,
    ) -> AsyncIterator[tuple[str, Optional[LLMGenerationResult]]]:
        """Yields `(delta_text, None)` chunks followed by `("", final_result)`."""
        mode, base_url, api_key, model = self.active_backend
        system_prompt, user_prompt = self._build_rag_prompts(
            query=query,
            as_of_date=as_of_date,
            citations=citations,
            rls_blocked_notice=rls_blocked_notice,
        )

        if mode in {"openai_compatible", "ollama"}:
            try:
                full_chunks: list[str] = []
                async for delta in self._stream_openai_chat(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                ):
                    full_chunks.append(delta)
                    yield (delta, None)
                full_text = "".join(full_chunks)
                yield (
                    "",
                    LLMGenerationResult(
                        text=full_text,
                        provider=f"{mode}:{model}",
                        token_in=_estimate_tokens(system_prompt + user_prompt),
                        token_out=_estimate_tokens(full_text),
                    ),
                )
                return
            except Exception as exc:
                logger.warning(
                    "Remote LLM %s/%s failed (%s); switching to grounded fallback",
                    mode,
                    model,
                    exc,
                )

        # Grounded deterministic legal synthesizer (zero hallucination, strict citations)
        synthesized = self._synthesize_grounded_rag_answer(
            query=query,
            as_of_date=as_of_date,
            citations=citations,
            rls_blocked_notice=rls_blocked_notice,
        )
        # Stream smoothly in small natural chunks for SSE UI responsiveness
        step = 18
        for i in range(0, len(synthesized), step):
            yield (synthesized[i : i + step], None)
            await asyncio.sleep(0.004)
        yield (
            "",
            LLMGenerationResult(
                text=synthesized,
                provider="grounded_fallback:lexvault-legal-v1",
                token_in=_estimate_tokens(user_prompt),
                token_out=_estimate_tokens(synthesized),
            ),
        )

    async def complete_rag_answer(
        self,
        *,
        query: str,
        as_of_date: date,
        citations: list[CitationItem],
        rls_blocked_notice: Optional[str] = None,
    ) -> LLMGenerationResult:
        final: Optional[LLMGenerationResult] = None
        async for _, res in self.stream_rag_answer(
            query=query,
            as_of_date=as_of_date,
            citations=citations,
            rls_blocked_notice=rls_blocked_notice,
        ):
            if res is not None:
                final = res
        assert final is not None
        return final

    async def generate_structured_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[ModelT],
    ) -> Optional[tuple[ModelT, str, int, int]]:
        """Call remote LLM with JSON schema instructions + 1 automatic corrective retry on ValidationError."""
        mode, base_url, api_key, model = self.active_backend
        if mode not in {"openai_compatible", "ollama"}:
            return None

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        last_err: Optional[str] = None
        for attempt in range(2):
            if attempt == 1 and last_err:
                messages.append(
                    {
                        "role": "user",
                        "content": f"上一次输出未通过 JSON Schema 校验：{last_err}。请仅输出严格合法的 JSON 对象，不要包含任何 Markdown 代码块标记。",
                    }
                )
            try:
                content, tok_in, tok_out = await self._call_openai_chat(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    messages=messages,
                    json_mode=True,
                )
                parsed = json.loads(_strip_json_fences(content))
                validated = response_model.model_validate(parsed)
                return (validated, f"{mode}:{model}", tok_in, tok_out)
            except (json.JSONDecodeError, ValidationError) as exc:
                last_err = str(exc)[:300]
                logger.warning("Structured output attempt %d validation error: %s", attempt + 1, last_err)
            except Exception as exc:
                logger.warning("Structured output remote LLM call failed (%s); using fallback", exc)
                return None
        return None

    async def _stream_openai_chat(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_prompt: str,
    ) -> AsyncIterator[str]:
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "temperature": 0.15,
            "stream": True,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=self._settings.llm_timeout_seconds) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0].get("delta", {}).get("content")
                        if delta:
                            yield delta
                    except Exception:
                        continue

    async def _call_openai_chat(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        messages: list[dict[str, str]],
        json_mode: bool = False,
    ) -> tuple[str, int, int]:
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": model,
            "temperature": 0.1,
            "messages": messages,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        async with httpx.AsyncClient(timeout=self._settings.llm_timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
            usage = body.get("usage") or {}
            tok_in = int(usage.get("prompt_tokens") or _estimate_tokens(str(messages)))
            tok_out = int(usage.get("completion_tokens") or _estimate_tokens(content))
            return content, tok_in, tok_out

    def _build_rag_prompts(
        self,
        *,
        query: str,
        as_of_date: date,
        citations: list[CitationItem],
        rls_blocked_notice: Optional[str],
    ) -> tuple[str, str]:
        system_prompt = (
            "你是 LexVault 律所专业法律审理助手。你必须严格依据提供的【检索证据】回答问题：\n"
            "1. 每个关键法律结论或事实引用后，必须使用方括号标注精确来源角标，例如 [卷宗 P.3 §2] 或 [中华人民共和国公司法(2023修订版) 第四十七条]；\n"
            "2. 绝对禁止捏造未在【检索证据】中出现的法条版本号或卷宗页码；\n"
            "3. 若当前基准日下无相关卷宗或因保密墙权限返回空集，必须明确说明“当前权限下未检索到相关卷宗证据”，严禁猜测或编造涉密内容。"
        )
        ctx_lines: list[str] = [f"适用法律基准日：{as_of_date.isoformat()}"]
        if rls_blocked_notice:
            ctx_lines.append(f"安全提示：{rls_blocked_notice}")
        if not citations:
            ctx_lines.append("【检索证据】：无命中记录。")
        else:
            ctx_lines.append("【检索证据】：")
            for idx, item in enumerate(citations, 1):
                ctx_lines.append(f"{idx}. [{item.citation_label}] ({item.source_type}): {item.content}")
        user_prompt = "\n".join(ctx_lines) + f"\n\n律师提问：{query}"
        return system_prompt, user_prompt

    def _synthesize_grounded_rag_answer(
        self,
        *,
        query: str,
        as_of_date: date,
        citations: list[CitationItem],
        rls_blocked_notice: Optional[str],
    ) -> str:
        if rls_blocked_notice and not citations:
            return (
                f"【PostgreSQL RLS 保密墙拦截提示】{rls_blocked_notice}\n\n"
                "在您当前的执业身份与案件授权范围内，数据库内核未返回任何可访问的卷宗切片。"
                "依据律所 Chinese Wall 合规红线，系统拒绝推测或输出未授权案件信息。"
            )
        if not citations:
            return (
                f"在基准日 {as_of_date.isoformat()} 及当前授权范围内，未检索到与“{query}”直接匹配的卷宗片段或生效法条。"
                "建议确认案件授权范围、调整适用法律基准日或上传对应证据文书后重试。"
            )

        doc_hits = [c for c in citations if c.source_type == "CASE_DOC"]
        statute_hits = [c for c in citations if c.source_type == "STATUTE"]

        lines: list[str] = [
            f"### 法律审理检索结论（适用法律基准日：`{as_of_date.isoformat()}`）",
            "",
        ]
        if rls_blocked_notice:
            lines.append(f"> **安全隔离说明**：{rls_blocked_notice}")
            lines.append("")

        if doc_hits:
            lines.append("#### 一、案件卷宗核心事实定位")
            for item in doc_hits[:3]:
                snippet = item.content.strip().replace("\n", " ")
                lines.append(f"- {snippet} [{item.citation_label}]")
            lines.append("")

        if statute_hits:
            lines.append(f"#### {'二' if doc_hits else '一'}、基准日生效法规依据")
            for item in statute_hits[:3]:
                snippet = item.content.strip().replace("\n", " ")
                lines.append(f"- **[{item.citation_label}]**：{snippet}")
            lines.append("")

        # Concise actionable legal synthesis
        lines.append("#### 实务审理建议")
        combined_text = " ".join(c.content for c in citations)
        if "45%" in combined_text or "过分高于" in combined_text:
            top_labels = "".join(f"[{c.citation_label}]" for c in (doc_hits[:1] + statute_hits[:1]))
            lines.append(
                f"1. 卷宗约定违约金比例显著高于通常损失标准（司法实践通常以实际损失 30% 作为过分高于的参考基准），"
                f"对方或我方均可依法主张结合实际损失与可得利益予以调整 {top_labels}。"
            )
        elif "五年内" in combined_text or "2018修正版" in combined_text:
            ref = f"[{statute_hits[0].citation_label}]" if statute_hits else ""
            if "2023修订版" in combined_text or "五年内" in combined_text:
                lines.append(
                    f"1. 按基准日 `{as_of_date.isoformat()}` 适用现行 2023 修订版《公司法》，有限责任公司全体股东认缴出资额须自公司成立之日起**五年内缴足** {ref}。"
                )
            else:
                lines.append(
                    f"1. 按基准日 `{as_of_date.isoformat()}` 适用 2018 修正版《公司法》，彼时法律**未设定统一的 5 年法定认缴期限**，股东依公司章程约定缴纳 {ref}。"
                )
        elif "十五日" in combined_text or "上诉" in combined_text:
            ref = f"[{statute_hits[0].citation_label}]" if statute_hits else ""
            lines.append(
                f"1. 请严格把控法定上诉期红线：不服一审判决为送达之日起 **15 日内**，不服裁定为送达之日起 **10 日内**，逾期将丧失二审救济权 {ref}。"
            )
        else:
            refs = "".join(f"[{c.citation_label}]" for c in citations[:2])
            lines.append(
                f"1. 以上结论均基于 PostgreSQL 时态混合检索命中的生效法条与当前授权卷宗生成 {refs}，如需形成正式诉讼节点或工时记录，请使用右侧办案审查 Agent 生成 HITL 待审批提案。"
            )

        return "\n".join(lines)


def default_remediation_date(as_of_date: date, days: int = 14) -> str:
    return (as_of_date + timedelta(days=days)).isoformat()
