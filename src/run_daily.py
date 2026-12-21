#!/usr/bin/env python3
# 重要: 夜間実行とOllamaは固定テンプレートのindex.htmlを絶対に生成・編集しない。
"""Free local AI daily digest: RSS/JSON -> Ollama -> strict review -> Markdown."""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "sources.json"
STATE = ROOT / "state"
SEEN_PATH = STATE / "seen.json"
FACTS_PATH = STATE / "known_facts.json"
PROMPTS = ROOT / "prompts"
JST = dt.timezone(dt.timedelta(hours=9), "JST")
CATEGORIES = ("chatgpt", "gemini", "claude", "antigravity", "dia", "orca", "free_ai", "other_ai", "campaign")
CATEGORY_LABELS = {
    "chatgpt": "ChatGPT / OpenAI", "gemini": "Gemini / Google", "claude": "Claude / Anthropic",
    "antigravity": "Google Antigravity", "dia": "Dia / The Browser Company", "orca": "Orca / エージェントIDE", "free_ai": "無料・オープンAI",
    "other_ai": "その他のAI", "campaign": "キャンペーン"
}
UA = "ai-daily-summary/1.0 (local personal digest; RSS reader)"
PAGES_SITE_URL = os.environ.get("AI_DAILY_PAGES_URL", "https://kodamaaaaaa.github.io/ai-daily-summary/")
PAGES_VERIFY_ATTEMPTS = 12
PAGES_VERIFY_INTERVAL_SECONDS = 10

DEFAULT_SUMMARIZER_PROMPT = """You are the summarizer. Use only explicitly stated facts in the supplied source. Prioritize what a user can use now for free or cheaper: exact student/new-user/invite/all eligibility, free quota, concrete price or discount, referral reward, and deadline. Explain necessary jargon in plain language. A clearly labelled, non-factual analogy is allowed only to explain a supported concept and must never imply a new fact, number, price, or deadline. Return the requested JSON only, in Japanese and English. Never infer, embellish, or translate an unstated price, deadline, eligibility, availability, quota, referral reward, or result. Set pricing, deadline, and eligibility fields to null unless the source explicitly verifies them."""
DEFAULT_REVIEWER_PROMPT = """You are the reviewer. Compare only the draft with the supplied original source and deduplication context. Return pass, revise, or drop only as requested. Treat unsupported facts, unverified pricing/deadlines/eligibility, invalid HTTP(S) URLs, expired offers, and semantic duplicates as failures; never approve inferred claims. A clearly labelled explanatory analogy is allowed when it makes no factual, numerical, pricing, or deadline claim. A currently active student discount, promotion, referral, price, or free-tier item inside its configured 30-day offer window must not be dropped solely because it is older than 48 hours."""
DEFAULT_REVISER_PROMPT = """You are the reviser. Correct the draft using only the supplied source and reviewer feedback. Preserve explicitly verified, currently usable student discounts, free quotas, concrete prices, referral rewards, deadlines, and eligibility. Explain necessary jargon plainly; a clearly labelled non-factual analogy may explain a supported concept but must not add a fact. Return the requested JSON only, in Japanese and English. Remove every unsupported claim rather than guessing; keep pricing, deadlines, and eligibility only when explicitly verified."""


def load_prompt(role: str, fallback: str) -> str:
    """Load a maintained role prompt without making a missing file fatal to the nightly run."""
    path = PROMPTS / f"{role}.md"
    try:
        text = path.read_text(encoding="utf-8").strip()
        return text or fallback
    except OSError:
        return fallback


def now_jst() -> dt.datetime:
    return dt.datetime.now(JST)


def status(message: str) -> None:
    """Line-buffered progress for the detached local run log; never reader-facing."""
    print(f"[{now_jst().isoformat()}] {message}", flush=True)


def atomic_json(path: Path, value: Any) -> None:
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False, newline="\n") as f:
        f.write(text)
        name = f.name
    os.replace(name, path)


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def clean_text(value: str, limit: int = 5000) -> str:
    value = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    return re.sub(r"\s+", " ", value).strip()[:limit]


def clean_detail(value: str, limit: int = 8000) -> str:
    """Keep intentional paragraph breaks in reader-facing long-form details."""
    value = html.unescape(re.sub(r"<[^>]+>", " ", value or ""))
    paragraphs = [re.sub(r"[ \t\r\f\v]+", " ", part).strip() for part in re.split(r"\n\s*\n+", value)]
    return "\n\n".join(part for part in paragraphs if part)[:limit]


def normalize_url(url: str) -> str:
    try:
        p = urllib.parse.urlsplit(url.strip())
        if p.scheme not in ("http", "https") or not p.netloc:
            return ""
        kept = [(k, v) for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True)
                if not (k.lower().startswith("utm_") or k.lower() in {"fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source"})]
        return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urllib.parse.urlencode(kept), ""))
    except ValueError:
        return ""


def parse_date(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    value = value.strip()
    try:
        result = parsedate_to_datetime(value)
        return result.replace(tzinfo=dt.timezone.utc) if result.tzinfo is None else result
    except (TypeError, ValueError, IndexError):
        pass
    try:
        normalized = value.replace("Z", "+00:00")
        result = dt.datetime.fromisoformat(normalized)
        return result.replace(tzinfo=dt.timezone.utc) if result.tzinfo is None else result
    except ValueError:
        return None


def iso_date(value: str | None) -> str | None:
    parsed = parse_date(value)
    return parsed.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z") if parsed else None


def get_url(url: str, timeout: int) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/json, text/xml, */*"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if response.status >= 400:
            raise RuntimeError(f"HTTP {response.status}")
        return response.read()


class ImageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.images: list[str] = []
        self.text_parts: list[str] = []
        self._ignored_depth = 0
    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag.lower() in {"script", "style", "noscript", "template", "svg", "canvas"}:
            self._ignored_depth += 1
            return
        if tag.lower() == "meta" and a.get("property", "").lower() in {"og:image", "twitter:image"}:
            self.images.append(a.get("content", ""))
        elif tag.lower() == "meta" and a.get("name", "").lower() in {"twitter:image", "twitter:image:src"}:
            self.images.append(a.get("content", ""))
        elif tag.lower() == "img":
            self.images.append(a.get("src") or a.get("data-src") or "")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "template", "svg", "canvas"} and self._ignored_depth:
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self._ignored_depth and data.strip():
            self.text_parts.append(data)


def usable_image(url: str, page_url: str) -> str:
    value = urllib.parse.urljoin(page_url, (url or "").strip())
    normal = normalize_url(value)
    low = normal.lower()
    if not normal or any(x in low for x in ("pixel", "tracking", "favicon", "icon.", "logo.")):
        return ""
    return normal


def extract_article_details(item: dict[str, Any], timeout: int) -> tuple[list[str], str]:
    """Fetch source HTML once for usable images and concrete article text; failures stay non-fatal."""
    data = get_url(item["url"], timeout)
    # Do not parse arbitrary binary responses as HTML.
    text = data[:1_500_000].decode("utf-8", errors="replace")
    parser = ImageParser()
    parser.feed(text)
    images: list[str] = []
    for raw in parser.images:
        image = usable_image(raw, item["url"])
        if image and image not in images:
            images.append(image)
        if len(images) == 5:
            break
    # RSS and HN excerpts are commonly too short to support an actionable summary.
    # Keep only readable page text, bounded before it reaches the local model.
    article_text = clean_text(" ".join(parser.text_parts), 16_000)
    return images, article_text


def child_text(node: ET.Element, names: set[str]) -> str:
    for element in node.iter():
        if element is node:
            continue
        if element.tag.rsplit("}", 1)[-1].lower() in names:
            return "".join(element.itertext()).strip()
    return ""


def parse_feed(data: bytes, source: dict[str, Any]) -> list[dict[str, Any]]:
    root = ET.fromstring(data)
    result: list[dict[str, Any]] = []
    for node in root.iter():
        local = node.tag.rsplit("}", 1)[-1].lower()
        if local not in {"item", "entry"}:
            continue
        title = clean_text(child_text(node, {"title"}), 500)
        summary = clean_text(child_text(node, {"description", "summary", "content", "encoded"}))
        published = child_text(node, {"pubdate", "published", "updated", "date"})
        link = ""
        for child in node.iter():
            if child.tag.rsplit("}", 1)[-1].lower() == "link":
                link = child.attrib.get("href") or (child.text or "")
                if link:
                    break
        if title and normalize_url(link):
            result.append(make_item(source, title, summary or title, link, published))
    return result


def make_item(source: dict[str, Any], title: str, snippet: str, url: str, published: str | None) -> dict[str, Any]:
    normalized = normalize_url(url)
    return {
        "category": source["category"], "title": clean_text(title, 500), "snippet": clean_text(snippet, 5000),
        "url": normalized, "published_at": iso_date(published), "source_id": source["id"], "source_label": source.get("label", source["id"]),
        "recency_scope": source.get("recency_scope", ""), "priority": source.get("priority", "")
    }


def fetch_source(source: dict[str, Any], timeout: int) -> list[dict[str, Any]]:
    kind = source["kind"]
    if kind == "rss":
        return parse_feed(get_url(source["url"], timeout), source)
    if kind == "hn_algolia":
        query = urllib.parse.urlencode({"query": source["query"], "tags": "story", "hitsPerPage": 50})
        data = json.loads(get_url("https://hn.algolia.com/api/v1/search_by_date?" + query, timeout))
        return [make_item(source, hit.get("title") or hit.get("story_title") or "", hit.get("story_text") or hit.get("title") or "",
                          hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}", hit.get("created_at"))
                for hit in data.get("hits", []) if hit.get("title") or hit.get("story_title")]
    if kind == "github_releases":
        url = f"https://api.github.com/repos/{source['repo']}/releases?per_page=20"
        data = json.loads(get_url(url, timeout))
        return [make_item(source, r.get("name") or r.get("tag_name") or "", r.get("body") or "", r.get("html_url") or "", r.get("published_at")) for r in data]
    raise ValueError(f"unsupported source kind: {kind}")


def tokens(text: str) -> set[str]:
    return {x for x in re.findall(r"[\w\-]{2,}", text.lower(), flags=re.UNICODE) if x not in {"the", "and", "for", "with", "from", "this", "that"}}


def title_similar(a: str, b: str) -> bool:
    ratio = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
    at, bt = tokens(a), tokens(b)
    overlap = len(at & bt) / max(1, min(len(at), len(bt)))
    return ratio >= 0.86 or overlap >= 0.78


CAMPAIGN_TERMS = ("student", "education", "academic", "discount", "promo", "promotion", "campaign", "referral", "invite", "bonus", "free credit", "free trial", "学割", "学生", "キャンペーン", "招待", "特典", "無料クレジット", "期間限定")
PRICING_TERMS = ("pricing", "price", "free tier", "free plan", "quota", "credits", "値下げ", "料金", "無料枠", "価格")


def item_text(item: dict[str, Any]) -> str:
    return f"{item.get('title', '')} {item.get('snippet', '')}".lower()


def candidate_scope(item: dict[str, Any]) -> str:
    explicit = item.get("recency_scope")
    if explicit in {"campaign", "pricing", "model_release"}:
        return explicit
    text = item_text(item)
    if item.get("category") == "campaign" or any(term in text for term in CAMPAIGN_TERMS):
        return "campaign"
    if any(term in text for term in PRICING_TERMS):
        return "pricing"
    return "news"


def candidate_cutoff(item: dict[str, Any], news_cutoff: dt.datetime, campaign_window_days: int, pricing_window_days: int) -> tuple[str, dt.datetime]:
    scope = candidate_scope(item)
    if scope == "campaign":
        return scope, dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=campaign_window_days)
    if scope == "pricing":
        return scope, dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=pricing_window_days)
    return scope, news_cutoff


def offer_evidence_changed(item: dict[str, Any], prior: dict[str, Any]) -> bool:
    """Let the semantic layer examine an offer only when its source evidence changed."""
    if candidate_scope(item) not in {"campaign", "pricing"}:
        return False
    old = prior.get("offer_evidence")
    if not isinstance(old, str) or not old:
        return False
    new = clean_text(f"{item.get('title', '')} {item.get('snippet', '')}", 5000).lower()
    return new != old


def candidate_priority(item: dict[str, Any]) -> tuple[int, str]:
    scope = candidate_scope(item)
    rank = {"campaign": 0, "pricing": 1, "model_release": 2, "news": 3}[scope]
    return rank, item.get("published_at") or ""


def deterministic_dedupe(candidates: list[dict[str, Any]], seen: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    unique: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    references = list(seen)
    for item in candidates:
        reason = ""
        for prior in references:
            if item["url"] and item["url"] == prior.get("url"):
                reason = "normalized_url_match"
                break
            if title_similar(item["title"], prior.get("title", "")):
                reason = "title_similarity"
                break
        if reason:
            if offer_evidence_changed(item, prior):
                # Keep the URL/title dedupe intact for ordinary repeats. A changed offer
                # is only admitted to the later semantic checker, which must confirm a
                # changed price, quota, deadline, eligibility, or terms before publish.
                unique.append(item)
                references.append(item)
            else:
                skipped.append({"title": item["title"], "url": item["url"], "reason": reason})
        else:
            unique.append(item)
            references.append(item)
    return unique, skipped


SEMANTIC_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["unique", "duplicate", "follow_up"]},
        "reason": {"type": "string"},
    },
    "required": ["decision", "reason"],
    "additionalProperties": False,
}

REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "revise", "drop"]},
        "reasons": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 8},
    },
    "required": ["verdict", "reasons"],
    "additionalProperties": False,
}

SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "category": {"type": "string", "enum": list(CATEGORIES)},
        "title_ja": {"type": "string"}, "teaser_ja": {"type": "string"}, "detail_ja": {"type": "string"},
        "key_points": {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 8},
        "pricing_note": {"type": ["string", "null"]},
        "title_en": {"type": ["string", "null"]}, "teaser_en": {"type": ["string", "null"]},
        "detail_en": {"type": ["string", "null"]},
        "key_points_en": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
        "pricing_note_en": {"type": ["string", "null"]},
        "is_pricing_change": {"type": "boolean"}, "is_campaign": {"type": "boolean"},
        "deadline": {"type": ["string", "null"]},
        "eligibility": {"type": ["string", "null"], "enum": ["student", "new-user", "invite", "all", None]},
        "source_url": {"type": "string"}, "published_at": {"type": ["string", "null"]},
    },
    "required": ["category", "title_ja", "teaser_ja", "detail_ja", "key_points", "pricing_note",
                 "title_en", "teaser_en", "detail_en", "key_points_en", "pricing_note_en",
                 "is_pricing_change", "is_campaign", "deadline", "eligibility", "source_url", "published_at"],
    "additionalProperties": False,
}


class ModelOutputError(ValueError):
    """A local-model response that could not be parsed as the requested JSON."""

    def __init__(self, message: str, raw: str = "") -> None:
        super().__init__(message)
        self.raw = raw


def strip_think(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.I | re.S).strip()


def log_model_output(stage: str, error: Exception | str, raw: str) -> None:
    """Keep a bounded local-only model failure sample without polluting git history."""
    try:
        log_dir = ROOT / "logs"
        log_dir.mkdir(exist_ok=True)
        entry = {
            "timestamp": now_jst().isoformat(), "stage": stage,
            "error": str(error)[:500], "raw_output": strip_think(raw)[:4000],
        }
        with (log_dir / f"{now_jst().date().isoformat()}-model-errors.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        # Model diagnostics must never be the reason a digest process crashes.
        pass


def extract_json(text: str) -> dict[str, Any]:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.I | re.S).strip()
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    if start >= 0:
        depth, quoted, escaped = 0, False, False
        for i, char in enumerate(text[start:], start):
            if quoted:
                if char == '"' and not escaped:
                    quoted = False
                escaped = char == "\\" and not escaped
                continue
            if char == '"':
                quoted = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    value = json.loads(text[start:i + 1])
                    if isinstance(value, dict):
                        return value
    raise ValueError("model returned no JSON object")


def ollama(prompt: str, model: str, timeout: int, schema: dict[str, Any], stage: str) -> dict[str, Any]:
    """Call Ollama with native JSON Schema output and retry a malformed body once."""
    last_error: Exception | None = None
    raw = ""
    for attempt in range(2):
        status(f"ollama local call model={model} stage={stage} attempt={attempt + 1}")
        payload = json.dumps({"model": model, "stream": False, "think": False, "format": schema,
                              "options": {"num_predict": 4096}, "messages": [
            {"role": "system", "content": "You are a careful Japanese news editor. Return only the requested JSON object; do not use markdown or hidden reasoning."},
            {"role": "user", "content": prompt}
        ]}).encode()
        try:
            request = urllib.request.Request("http://127.0.0.1:11434/api/chat", data=payload, method="POST", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                data = json.loads(response.read())
            raw = str(data.get("message", {}).get("content", ""))
            result = extract_json(raw)
            # Retain the response only until each caller has validated it. It is never published.
            result["_raw_model_output"] = raw
            return result
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt == 0:
                status(f"ollama malformed JSON; retrying stage={stage}")
                continue
    error = ModelOutputError(f"model returned no valid JSON after retry: {last_error}", raw)
    log_model_output(stage, error, raw)
    raise error


def semantic_check(item: dict[str, Any], seen: list[dict[str, Any]], facts: list[dict[str, Any]], model: str, timeout: int) -> dict[str, Any]:
    context = [{"title": x.get("title", ""), "summary": x.get("summary", x.get("snippet", ""))[:350], "url": x.get("url", ""), "published_at": x.get("published_at")} for x in seen[-50:]]
    prompt = f"""{load_prompt("reviewer", DEFAULT_REVIEWER_PROMPT)}

Decide whether a candidate is genuinely new coverage. Compare it to recent reported items and evergreen known facts. A follow_up is allowed only if the candidate snippet explicitly states a changed price, quota, deadline, eligibility, or terms. Do not infer changes.
Return exactly {{\"decision\":\"unique|duplicate|follow_up\",\"reason\":\"short evidence-based reason\"}}.
CANDIDATE:\n{json.dumps(item, ensure_ascii=False)}\nRECENT:\n{json.dumps(context, ensure_ascii=False)}\nKNOWN_FACTS:\n{json.dumps(facts, ensure_ascii=False)}"""
    result = ollama(prompt, model, timeout, SEMANTIC_SCHEMA, "semantic_check")
    raw = result.pop("_raw_model_output", "")
    decision = result.get("decision")
    if isinstance(decision, str):
        result["decision"] = re.sub(r"\s+", "_", decision.strip().lower())
    if result.get("decision") not in {"unique", "duplicate", "follow_up"}:
        error = ModelOutputError("invalid semantic decision", raw)
        log_model_output("semantic_check", error, raw)
        raise error
    result["reason"] = clean_text(str(result.get("reason", "")), 500)
    return result


def summarize(item: dict[str, Any], model: str, timeout: int, revision_reason: str = "") -> dict[str, Any]:
    role = load_prompt("reviser", DEFAULT_REVISER_PROMPT) if revision_reason else load_prompt("summarizer", DEFAULT_SUMMARIZER_PROMPT)
    prompt = f"""{role}

Use ONLY the source excerpt and any fetched article_text below. Produce strict JSON with exactly these fields:
category (one of {list(CATEGORIES)}), title_ja, teaser_ja, detail_ja, key_points (array of 4 to 8 strings), pricing_note (string or null), title_en, teaser_en, detail_en, key_points_en (array of 4 to 8 strings), pricing_note_en (string or null), is_pricing_change (boolean), is_campaign (boolean), deadline (string or null), eligibility (one of student|new-user|invite|all|null), source_url, published_at.
Japanese: title_ja must be a faithful Japanese title; teaser_ja is one crisp Japanese line. When article_text has enough factual content, detail_ja must be a thorough, readable Japanese account targeting about 30 concrete sentences in paragraphs separated by blank lines; otherwise be as thorough as the source supports without padding. Cover background, exact new features/models/capabilities/commands/settings, what changed or improved versus before, concrete numbers/benchmarks, practical use/workflows, price/free quota/student-discount/promo terms, eligibility/how to claim/deadline, and caveats only when each is stated. Explain technical terms in plain language. Add at most two brief, clearly labelled non-factual analogies only when helpful, never as evidence or a new claim. English: title_en, teaser_en, detail_en, key_points_en, and pricing_note_en are faithful English equivalents with the same facts and the same thoroughness. Give 4–8 concrete key points. Reject vague or repetitive filler when the source has specifics. Every key point in either language must be grounded in the source. Never invent prices, dates, availability, or claims. pricing_note/pricing_note_en/deadline/eligibility must be null unless explicit in source. Keep source_url exactly as supplied. Revision feedback (if any): {revision_reason or 'none'}.
SOURCE:\n{json.dumps(item, ensure_ascii=False)}"""
    result = ollama(prompt, model, timeout, SUMMARY_SCHEMA, "reviser" if revision_reason else "summarizer")
    result.pop("_raw_model_output", None)
    result["source_url"] = item["url"]
    result["published_at"] = item["published_at"]
    result["source_name"] = item.get("source_label", item.get("source_id", ""))
    result["source_title"] = item.get("title", "")
    result["source_excerpt"] = item.get("snippet", "")
    result["source_article_text"] = item.get("article_text", "")
    result["images"] = item.get("images", [])
    result["image_url"] = item.get("image_url")
    result["category"] = item["category"] if result.get("category") not in CATEGORIES else result["category"]
    for key in ("title_ja", "teaser_ja", "detail_ja"):
        if not isinstance(result.get(key), str) or not result[key].strip():
            raise ValueError(f"missing {key}")
        result[key] = clean_detail(result[key], 8000) if key == "detail_ja" else clean_text(result[key], 500)
    if not isinstance(result.get("key_points"), list):
        raise ValueError("missing key_points")
    result["key_points"] = [clean_text(str(x), 300) for x in result["key_points"] if clean_text(str(x), 300)][:8]
    if len(result["key_points"]) < 4:
        raise ValueError("too few key_points")
    # English is generated in the same call for speed. Older/local models may omit it;
    # preserve the valid Japanese digest and let the web reader gracefully fall back.
    for key in ("title_en", "teaser_en", "detail_en", "pricing_note_en"):
        result[key] = clean_detail(result[key], 8000) if key == "detail_en" and isinstance(result.get(key), str) and result[key].strip() else (clean_text(result[key], 500) if isinstance(result.get(key), str) and result[key].strip() else None)
    if isinstance(result.get("key_points_en"), list):
        result["key_points_en"] = [clean_text(str(x), 300) for x in result["key_points_en"] if clean_text(str(x), 300)][:8]
    else:
        result["key_points_en"] = []
    result["summary_ja"] = result["teaser_ja"]
    result["is_pricing_change"] = bool(result.get("is_pricing_change", False))
    result["is_campaign"] = bool(result.get("is_campaign", False))
    for key in ("pricing_note", "deadline", "eligibility"):
        if result.get(key) is not None and not isinstance(result[key], str):
            result[key] = None
    return result


def review(item: dict[str, Any], draft: dict[str, Any], seen: list[dict[str, Any]], facts: list[dict[str, Any]], cutoff: dt.datetime, scope: str, model: str, timeout: int) -> dict[str, Any]:
    prompt = f"""{load_prompt("reviewer", DEFAULT_REVIEWER_PROMPT)}

Act as a strict fact checker. Check the DRAFT only against ORIGINAL SOURCE. Reject hallucinated claims/prices/deadlines, invalid URL, publication dates outside the stated candidate window, wrong category, unsupported detail_ja/key_points and English counterparts, and semantic duplicates against RECENT/KNOWN. A campaign or pricing/free-tier candidate within its 30-day candidate window is not stale merely because it is older than 48 hours. For such a candidate, drop only when it is clearly expired, unverified by the supplied source, missing a valid HTTP(S) URL, or duplicate. An explicitly verified active offer may have null deadline or null eligibility when the source does not state those fields; do not invent them. Allow a clearly labelled explanatory analogy only if it adds no factual, numerical, pricing, or deadline claim. Never let an invented field pass.
Return exactly {{\"verdict\":\"pass|revise|drop\",\"reasons\":[\"concrete reason\"]}}. Use revise when correction from the excerpt is possible, drop when it is duplicate/unsupported/unusable.
Candidate scope: {scope}\nCutoff UTC: {cutoff.astimezone(dt.timezone.utc).isoformat()}\nORIGINAL SOURCE:\n{json.dumps(item, ensure_ascii=False)}\nDRAFT:\n{json.dumps(draft, ensure_ascii=False)}\nRECENT:\n{json.dumps(seen[-40:], ensure_ascii=False)[:12000]}\nKNOWN:\n{json.dumps(facts, ensure_ascii=False)[:6000]}"""
    result = ollama(prompt, model, timeout, REVIEW_SCHEMA, "reviewer")
    raw = result.pop("_raw_model_output", "")
    if isinstance(result.get("verdict"), str):
        result["verdict"] = result["verdict"].strip().lower()
    if result.get("verdict") not in {"pass", "revise", "drop"}:
        error = ModelOutputError("invalid review verdict", raw)
        log_model_output("reviewer", error, raw)
        raise error
    reasons = result.get("reasons", [])
    result["reasons"] = [clean_text(str(x), 400) for x in reasons] if isinstance(reasons, list) else ["reviewer returned no reasons"]
    return result


def final_audit(item: dict[str, Any], draft: dict[str, Any], published: list[dict[str, Any]], seen: list[dict[str, Any]], facts: list[dict[str, Any]], model: str, timeout: int) -> dict[str, Any]:
    """The publish gate: every reader-visible record must pass this local-model audit."""
    other = [x for x in published + seen if x.get("source_url", x.get("url")) != item["url"]]
    prompt = f"""{load_prompt("reviewer", DEFAULT_REVIEWER_PROMPT)}

This is the final, mandatory publication audit. Check every claim, price, deadline, eligibility, free quota, and referral reward only against ORIGINAL SOURCE. Check zero semantic duplication against BATCH, SEEN, and KNOWN_FACTS. title_ja/title_en, teaser_ja/teaser_en, detail_ja/detail_en must all be concrete non-empty strings; both key-point arrays must contain 4--8 grounded specifics. When the source has enough facts, detail fields should be a thorough roughly 30-sentence account with readable paragraph breaks; never pad or invent facts to reach that target. Reject vague filler when the source provides specific features, models, capabilities, commands, settings, improvements, or numbers. A clearly labelled explanatory analogy is permitted only when it makes no unsupported factual, numerical, pricing, or deadline claim. source_url must be valid HTTP(S). image_url may be missing, but if present must be valid HTTP(S). Do not reject a current campaign or pricing/free-tier record merely for being older than 48 hours when it was admitted in the configured offer window; reject it if it is clearly expired, unsupported, invalid, or duplicate. Do not infer promotions or price changes: blank/null fields are correct when unverified.
Return exactly {{"verdict":"pass|revise|drop","reasons":["concrete evidence-based reason"]}}. Use revise only if the supplied excerpt permits a faithful correction; drop duplicates, invalid records, or records with unsupported facts.
ORIGINAL SOURCE:\n{json.dumps(item, ensure_ascii=False)}\nDRAFT:\n{json.dumps(draft, ensure_ascii=False)}\nBATCH:\n{json.dumps(other[-120:], ensure_ascii=False)[:18000]}\nSEEN:\n{json.dumps(seen[-200:], ensure_ascii=False)[:18000]}\nKNOWN_FACTS:\n{json.dumps(facts, ensure_ascii=False)[:8000]}"""
    result = ollama(prompt, model, timeout, REVIEW_SCHEMA, "final_audit")
    raw = result.pop("_raw_model_output", "")
    if isinstance(result.get("verdict"), str):
        result["verdict"] = result["verdict"].strip().lower()
    if result.get("verdict") not in {"pass", "revise", "drop"}:
        error = ModelOutputError("invalid final audit verdict", raw)
        log_model_output("final_audit", error, raw)
        raise error
    reasons = result.get("reasons", [])
    result["reasons"] = [clean_text(str(x), 400) for x in reasons] if isinstance(reasons, list) else ["final auditor returned no reasons"]
    return result


def md_escape(text: str) -> str:
    return text.replace("\n", " ").strip()


def render_digest(date: str, accepted: list[dict[str, Any]]) -> str:
    lines = [f"# AIデイリーまとめ — {date}", "", "公開ソースをもとに整理したAIの新着です。キャンペーンの条件は必ずリンク先で再確認してください。", ""]
    def section(icon: str, title: str, items: list[dict[str, Any]]) -> None:
        lines.extend([f"## {icon} {title}", ""])
        if not items:
            lines.extend(["該当する新着はありません。", ""])
        for x in items:
            extras = []
            if x.get("pricing_note"): extras.append(f"料金: {x['pricing_note']}")
            if x.get("deadline"): extras.append(f"期限: {x['deadline']}")
            eligibility = {"student": "学生", "new-user": "新規ユーザー", "invite": "招待", "all": "全員"}.get(x.get("eligibility"), x.get("eligibility"))
            if eligibility: extras.append(f"対象: {eligibility}")
            suffix = "（" + " / ".join(extras) + "）" if extras else ""
            lines.extend([f"- **{md_escape(x['title_ja'])}** — {md_escape(x['summary_ja'])}{suffix} [出典]({x['source_url']})", ""])
    section("🎁", "学割・無料キャンペーン・招待特典", [x for x in accepted if x["category"] == "campaign" or x.get("is_campaign")])
    section("💰", "料金・無料枠・プラン変更", [x for x in accepted if x.get("is_pricing_change")])
    for category in CATEGORIES:
        section("📰", CATEGORY_LABELS[category], [x for x in accepted if x["category"] == category and not (category == "campaign" or x.get("is_campaign") or x.get("is_pricing_change"))])
    return "\n".join(lines).rstrip() + "\n"


def update_readme(date: str, digest: str) -> None:
    path = ROOT / "README.md"
    marker_a, marker_b = "<!-- LATEST_DIGEST_START -->", "<!-- LATEST_DIGEST_END -->"
    archive_a, archive_b = "<!-- ARCHIVE_START -->", "<!-- ARCHIVE_END -->"
    if path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        text = """# AI Daily Summary

Windows PC 上の Ollama (`qwen3:8b`) だけで実行する、無料・ローカル完結のAIニュース日報です。外部の有料APIキーは使いません。

## 最新ダイジェスト

<!-- LATEST_DIGEST_START -->
<!-- LATEST_DIGEST_END -->

## アーカイブ

| 日付 | 要約 |
|---|---|
<!-- ARCHIVE_START -->
<!-- ARCHIVE_END -->

## 使い方

- 手動実行: `python src/run_daily.py --max-items 12`。push も行う場合は `powershell -ExecutionPolicy Bypass -File scripts/run_and_push.ps1`。
- 既知の恒久情報は `state/known_facts.json` の `facts` に `title`、`summary`、`urls`、`category` を追加してください。価格、期限、対象条件の明確な更新だけは新規候補になり得ます。
- 実行時刻は `scripts/register_task.ps1 -Time '00:00'` の `-Time` を変更して再登録します。既定では05:00 JSTを公開締切とし、04:45以降は新規モデル処理を始めません（`--deadline-hour`、`--reserve-minutes`、`--max-runtime-minutes`で変更可）。PCのローカル時刻がJSTであることを確認してください。
"""
    latest = f"{marker_a}\n{digest.rstrip()}\n{marker_b}"
    text = re.sub(re.escape(marker_a) + r".*?" + re.escape(marker_b), latest, text, flags=re.S)
    row = f"| {date} | [要約](summaries/{date}.md) |"
    archive_body = re.search(re.escape(archive_a) + r"(.*?)" + re.escape(archive_b), text, re.S)
    old_rows = archive_body.group(1).strip().splitlines() if archive_body else []
    rows = [r for r in old_rows if f"summaries/{date}.md" not in r]
    archive = archive_a + "\n" + "\n".join([row] + rows) + "\n" + archive_b
    text = re.sub(re.escape(archive_a) + r".*?" + re.escape(archive_b), archive, text, flags=re.S)
    atomic_write(path, text)


def parse_campaign_deadline(value: Any) -> dt.date | None:
    """Accept only an explicit calendar date; vague wording must not create a reminder."""
    if not isinstance(value, str) or not value.strip():
        return None
    match = re.search(r"(20\d{2})[/-](\d{1,2})[/-](\d{1,2})", value)
    if not match:
        match = re.search(r"(20\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", value)
    if match:
        try:
            return dt.date(*(int(part) for part in match.groups()))
        except ValueError:
            return None
    parsed = parse_date(value)
    return parsed.astimezone(JST).date() if parsed else None


def upcoming_deadlines(records: list[dict[str, Any]], today: dt.date | None = None) -> list[dict[str, Any]]:
    """Return at most one reader-safe reminder per campaign URL for the next three JST days."""
    today = today or now_jst().date()
    reminders: list[dict[str, Any]] = []
    by_url: dict[str, dict[str, Any]] = {}
    for record in records:
        if not isinstance(record, dict) or not record.get("is_campaign"):
            continue
        date_value = parse_campaign_deadline(record.get("deadline"))
        if date_value is None:
            continue
        days_left = (date_value - today).days
        url = record.get("source_url") or record.get("url")
        if not isinstance(url, str) or not normalize_url(url) or not 0 <= days_left <= 3:
            continue
        reminder = {
            "title_ja": record.get("title_ja") or record.get("title") or "キャンペーン",
            "title_en": record.get("title_en") or None,
            "deadline": record.get("deadline"),
            "deadline_date": date_value.isoformat(),
            "days_left": days_left,
            "source_url": url,
        }
        by_url[url] = reminder
    reminders = list(by_url.values())
    reminders.sort(key=lambda x: (x["days_left"], x["deadline_date"], x["title_ja"]))
    return reminders


def write_web_data(date: str, accepted: list[dict[str, Any]], seen: list[dict[str, Any]]) -> None:
    """Publish only reader-facing fields. Internal review detail remains in local logs."""
    # index.html is a fixed hand-authored reader template: nightly/Ollama runs only write JSON, Markdown, and state, never this HTML file.
    data_dir = ROOT / "data"
    safe_fields = ("title_ja", "teaser_ja", "detail_ja", "key_points", "pricing_note", "title_en", "teaser_en", "detail_en", "key_points_en", "pricing_note_en", "category", "image_url", "images", "is_pricing_change", "is_campaign", "deadline", "eligibility", "source_url", "published_at", "source_name", "source_title", "source_excerpt")
    items = [{key: x.get(key) for key in safe_fields} for x in accepted]
    document = {"date": date, "count": len(items), "items": items, "upcoming_deadlines": upcoming_deadlines(seen + accepted)}
    atomic_json(data_dir / f"{date}.json", document)
    atomic_json(data_dir / "latest.json", document)
    existing = load_json(data_dir / "index.json", {"dates": []})
    dates = existing.get("dates", []) if isinstance(existing, dict) else []
    dates = [x for x in dates if x.get("date") != date]
    dates.insert(0, {"date": date, "count": len(items)})
    dates.sort(key=lambda x: x.get("date", ""), reverse=True)
    atomic_json(data_dir / "index.json", {"dates": dates})


def backup_artifacts(destination: str | None) -> dict[str, Any]:
    """Best-effort mirror into the exact mounted Google Drive project directory."""
    if not destination:
        return {"status": "skipped", "reason": "backup_dir_not_configured"}
    target = Path(destination).expanduser()
    if not target.exists() and target.parent.is_dir():
        target.mkdir(parents=False, exist_ok=True)
    if not target.is_dir():
        return {"status": "skipped", "reason": "backup_dir_not_available", "path": str(target)}
    try:
        mirror = target
        copied: list[str] = []
        for name in ("config", "data", "prompts", "scripts", "src", "state", "summaries"):
            source = ROOT / name
            if source.is_dir():
                shutil.copytree(source, mirror / name, dirs_exist_ok=True, copy_function=shutil.copy2,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                copied.append(name)
        for name in ("AGENTS.md", "README.md", "index.html"):
            source = ROOT / name
            if source.is_file():
                shutil.copy2(source, mirror / name)
                copied.append(name)
        return {"status": "ok", "path": str(mirror), "directories": copied}
    except Exception as exc:
        return {"status": "error", "path": str(target), "error": f"{type(exc).__name__}: {str(exc)[:500]}"}


def run_cmd(args: list[str]) -> tuple[int, str]:
    completed = subprocess.run(args, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    return completed.returncode, completed.stdout.strip()


def git_action(result: dict[str, Any], name: str, code: int, output: str) -> bool:
    result["actions"].append({name: output[-2000:], "ok": code == 0})
    return code == 0


def safe_rebase_origin(result: dict[str, Any], phase: str) -> bool:
    """Bring local commits onto the newest remote tip without ever discarding them."""
    code, output = run_cmd(["git", "fetch", "origin", "main"])
    if not git_action(result, f"{phase}_fetch", code, output):
        return False
    code, output = run_cmd(["git", "rebase", "origin/main"])
    if git_action(result, f"{phase}_rebase", code, output):
        return True
    abort_code, abort_output = run_cmd(["git", "rebase", "--abort"])
    result["actions"].append({f"{phase}_rebase_abort": abort_output[-2000:], "ok": abort_code == 0})
    return False


def git_prepare() -> dict[str, Any]:
    result: dict[str, Any] = {"requested": True, "actions": [], "push": "not_attempted", "ready": False}
    if not (ROOT / ".git").exists():
        code, output = run_cmd(["git", "init", "-b", "main"])
        if not git_action(result, "init", code, output):
            return result
    code, remote = run_cmd(["git", "remote", "get-url", "origin"])
    if code != 0:
        code, output = run_cmd(["git", "remote", "add", "origin", "https://github.com/kodamaaaaaa/ai-daily-summary.git"])
        if not git_action(result, "remote_add", code, output):
            return result
    code, status = run_cmd(["git", "status", "--porcelain"])
    if code != 0 or status:
        result["actions"].append({"preflight": "worktree is not clean; preserving it without a rebase", "ok": False})
        return result
    if not safe_rebase_origin(result, "preflight"):
        return result
    result["ready"] = True
    return result


def pages_url(path: str) -> str:
    return urllib.parse.urljoin(PAGES_SITE_URL.rstrip("/") + "/", path.lstrip("/"))


def fetch_public_text(url: str) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={"User-Agent": UA, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.getcode(), response.read().decode("utf-8", errors="replace")


def verify_pages_publication(date: str) -> dict[str, Any]:
    """Confirm the deployed HTML and JSON by requesting the public Pages URLs."""
    result: dict[str, Any] = {"site_url": PAGES_SITE_URL, "date": date, "attempts": [], "status": "pending"}
    for attempt in range(1, PAGES_VERIFY_ATTEMPTS + 1):
        suffix = f"?v={int(time.time())}"
        record: dict[str, Any] = {"attempt": attempt}
        try:
            html_status, document_html = fetch_public_text(pages_url("index.html") + suffix)
            record["html_status"] = html_status
            if html_status != 200 or "<html" not in document_html.lower() or "data/index.json" not in document_html:
                raise ValueError("public Pages HTML is incomplete")
            data_status, date_text = fetch_public_text(pages_url(f"data/{date}.json") + suffix)
            record["date_data_status"] = data_status
            date_data = json.loads(date_text)
            if date_data.get("date") != date or not isinstance(date_data.get("items"), list):
                raise ValueError("public target-date JSON does not match the generated date")
            index_status, index_text = fetch_public_text(pages_url("data/index.json") + suffix)
            record["index_status"] = index_status
            index_data = json.loads(index_text)
            dates = index_data.get("dates", []) if isinstance(index_data, dict) else []
            if date not in {entry.get("date") for entry in dates if isinstance(entry, dict)}:
                raise ValueError("public date index does not contain the generated date")
            record["item_count"] = len(date_data["items"])
            result["attempts"].append(record)
            result["status"] = "verified"
            return result
        except (OSError, ValueError, json.JSONDecodeError, urllib.error.URLError) as exc:
            record["error"] = f"{type(exc).__name__}: {str(exc)[:500]}"
            result["attempts"].append(record)
            if attempt < PAGES_VERIFY_ATTEMPTS:
                time.sleep(PAGES_VERIFY_INTERVAL_SECONDS)
    result["status"] = "failed"
    return result


def git_commit_push(date: str, gitlog: dict[str, Any]) -> bool:
    # The reader template is deliberately frozen; nightly automation never stages it.
    code, output = run_cmd(["git", "add", "README.md", "summaries", "data", "state", "AGENTS.md", "prompts", "config", "scripts", "src"])
    gitlog["add"] = output
    if code:
        gitlog["push"] = "add_failed"
        return False
    code, output = run_cmd(["git", "status", "--porcelain"])
    if code:
        gitlog["push"] = "status_failed"
        return False
    if output:
        code, output = run_cmd(["git", "commit", "-m", f"chore: daily AI summary {date}"])
        gitlog["commit"] = output
        if code:
            gitlog["push"] = "commit_failed"
            return False
    else:
        gitlog["commit"] = "nothing_to_commit"
    if not safe_rebase_origin(gitlog, "pre_push"):
        gitlog["push"] = "rebase_failed"
        return False
    code, output = run_cmd(["git", "push", "origin", "main"])
    gitlog["push"] = "succeeded" if code == 0 else "push_failed"
    gitlog["push_output"] = output[-2000:]
    if code:
        return False
    gitlog["pages"] = verify_pages_publication(date)
    if gitlog["pages"].get("status") != "verified":
        gitlog["push"] = "pages_verification_failed"
        return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-items", type=int, default=120, help="Initial candidate queue size; another batch is pulled when min-items is not met (0 means all candidates)")
    parser.add_argument("--min-items", type=int, default=None, help="Target number of strictly reviewed cards; defaults to config min_items")
    parser.add_argument("--window-hours", type=int, default=None)
    parser.add_argument("--campaign-window-days", type=int, default=None, help="Recency window for active campaigns; defaults to config")
    parser.add_argument("--pricing-window-days", type=int, default=None, help="Recency window for pricing and free-tier candidates; defaults to config")
    parser.add_argument("--model", default=os.environ.get("OLLAMA_MODEL", "qwen3:8b"))
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--ollama-timeout", type=int, default=180)
    parser.add_argument("--deadline-hour", type=float, default=5.0, help="JST publish deadline hour (00:00–23:59); use 5 for 05:00")
    parser.add_argument("--reserve-minutes", type=int, default=15, help="Stop new model work this many minutes before the deadline")
    parser.add_argument("--max-runtime-minutes", type=int, default=290, help="Hard runtime cap; 290 leaves 10 minutes in a 00:00–05:00 run")
    parser.add_argument("--draft-minutes", "--research-minutes", dest="draft_minutes", type=int, default=None, help="Phase 1 collection/drafting budget from start; Phase 2 is reserved for final audit")
    parser.add_argument("--total-minutes", type=int, default=None, help="Total two-phase budget from start; use 300 with --draft-minutes 270")
    parser.add_argument("--backup-dir", default=None, help="Optional mounted directory to mirror summaries/data/state/logs; unavailable paths never fail the run")
    args = parser.parse_args()
    config = load_json(CONFIG, {})
    min_items = max(0, args.min_items if args.min_items is not None else int(config.get("min_items", 15)))
    campaign_window_days = max(1, args.campaign_window_days if args.campaign_window_days is not None else int(config.get("campaign_window_days", 30)))
    pricing_window_days = max(1, args.pricing_window_days if args.pricing_window_days is not None else int(config.get("pricing_window_days", 30)))
    backup_dir = args.backup_dir or os.environ.get("GOOGLE_DRIVE_BACKUP_DIR") or config.get("backup_dir")
    sources = config.get("sources", [])
    seen = load_json(SEEN_PATH, [])
    if not isinstance(seen, list): seen = []
    facts_doc = load_json(FACTS_PATH, {"facts": []})
    facts = facts_doc.get("facts", []) if isinstance(facts_doc, dict) else []
    date = now_jst().date().isoformat()
    run_started = now_jst()
    scheduled_deadline = dt.datetime.combine(run_started.date(), dt.time.min, tzinfo=JST) + dt.timedelta(hours=args.deadline_hour)
    if scheduled_deadline <= run_started:
        scheduled_deadline += dt.timedelta(days=1)
    # Explicit flags make the nightly 00:00--05:00 job a 270m research phase plus
    # a 30m publish audit. Legacy deadline/reserve flags remain usable for callers.
    if args.draft_minutes is not None or args.total_minutes is not None:
        draft_minutes = max(1, args.draft_minutes if args.draft_minutes is not None else 270)
        total_minutes = max(draft_minutes, args.total_minutes if args.total_minutes is not None else 300)
        stop_new_work_at = run_started + dt.timedelta(minutes=draft_minutes)
        deadline = run_started + dt.timedelta(minutes=total_minutes)
    else:
        deadline = min(scheduled_deadline, run_started + dt.timedelta(minutes=max(1, args.max_runtime_minutes)))
        stop_new_work_at = deadline - dt.timedelta(minutes=max(0, args.reserve_minutes))
        draft_minutes = int((stop_new_work_at - run_started).total_seconds() // 60)
        total_minutes = int((deadline - run_started).total_seconds() // 60)
    status(f"run started model={args.model} phase1_minutes={draft_minutes} total_minutes={total_minutes} min_items={min_items} campaign_window_days={campaign_window_days} pricing_window_days={pricing_window_days}")
    first_run = not seen
    hours = args.window_hours if args.window_hours is not None else (168 if first_run else 48)
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    gitlog = git_prepare() if args.push else {"requested": False}
    if args.push and not gitlog.get("ready"):
        print("ERROR: git preflight/rebase failed; preserving the worktree without processing or pushing.", file=sys.stderr)
        return 3
    feed_errors: list[dict[str, str]] = []
    raw: list[dict[str, Any]] = []
    for source in sources:
        try:
            status(f"collecting feed source={source.get('id')} category={source.get('category')}")
            items = fetch_source(source, int(config.get("request_timeout_seconds", 20)))
            raw.extend(items)
            status(f"collected source={source.get('id')} items={len(items)}")
        except Exception as exc:  # independent feeds must never terminate the digest
            status(f"feed failed source={source.get('id')} error={type(exc).__name__}")
            feed_errors.append({"source_id": source.get("id", "unknown"), "error": f"{type(exc).__name__}: {str(exc)[:500]}"})
    fresh: list[dict[str, Any]] = []
    for item in raw:
        published = parse_date(item.get("published_at"))
        if not published:
            continue
        scope, item_cutoff = candidate_cutoff(item, cutoff, campaign_window_days, pricing_window_days)
        if published.astimezone(dt.timezone.utc) >= item_cutoff:
            item["candidate_scope"] = scope
            fresh.append(item)
    fresh.sort(key=lambda x: x["published_at"] or "", reverse=True)
    fresh.sort(key=lambda x: candidate_priority(x)[0])
    candidate_pool, l1_skipped = deterministic_dedupe(fresh, seen)
    batch_size = len(candidate_pool) if args.max_items == 0 else max(1, args.max_items)
    queue_limit = min(len(candidate_pool), batch_size)
    image_errors: list[dict[str, str]] = []
    decisions: list[dict[str, Any]] = []
    accepted: list[dict[str, Any]] = []
    newly_seen: list[dict[str, Any]] = []
    time_budget_exhausted = False
    candidate_index = 0
    while candidate_index < len(candidate_pool):
        if candidate_index >= queue_limit:
            if len(accepted) >= min_items:
                break
            old_limit = queue_limit
            queue_limit = min(len(candidate_pool), queue_limit + batch_size)
            if queue_limit == old_limit:
                break
            status(f"min_items not met ({len(accepted)}/{min_items}); expanding candidate queue to {queue_limit}")
        item = candidate_pool[candidate_index]
        candidate_index += 1
        if now_jst() >= stop_new_work_at:
            time_budget_exhausted = True
            break
        try:
            images, article_text = extract_article_details(item, int(config.get("request_timeout_seconds", 20)))
            item["images"] = images
            item["image_url"] = images[0] if images else None
            # The original feed snippet remains separately available for attribution;
            # the bounded HTML text supplies the detail that RSS/HN often omits.
            item["article_text"] = article_text
        except Exception as exc:
            item["images"], item["image_url"], item["article_text"] = [], None, ""
            image_errors.append({"url": item["url"], "error": f"{type(exc).__name__}: {str(exc)[:300]}"})
        record: dict[str, Any] = {"item": item, "semantic": None, "rounds": []}
        try:
            sem = semantic_check(item, seen + newly_seen, facts, args.model, args.ollama_timeout)
            record["semantic"] = sem
            if sem["decision"] == "duplicate":
                record["final"] = "drop"
                record["reasons"] = ["semantic_duplicate: " + sem.get("reason", "")]
                newly_seen.append(seen_record(item, "semantic_drop"))
                decisions.append(record)
                continue
            draft = summarize(item, args.model, args.ollama_timeout)
            for round_num in range(3):
                if now_jst() >= stop_new_work_at:
                    record["final"] = "error"
                    record["reasons"] = ["time_budget_reached_before_review"]
                    time_budget_exhausted = True
                    break
                scope, item_cutoff = candidate_cutoff(item, cutoff, campaign_window_days, pricing_window_days)
                verdict = review(item, draft, seen + newly_seen, facts, item_cutoff, scope, args.model, args.ollama_timeout)
                record["rounds"].append({"round": round_num + 1, "draft": draft, "review": verdict})
                if verdict["verdict"] == "pass":
                    draft["semantic_decision"] = sem["decision"]
                    accepted.append(draft)
                    record["final"] = "pass"
                    record["reasons"] = verdict["reasons"]
                    newly_seen.append(seen_record(item, "pass", draft))
                    break
                if verdict["verdict"] == "drop" or round_num == 2:
                    record["final"] = "drop"
                    record["reasons"] = verdict["reasons"] + (["revision_limit_reached"] if round_num == 2 and verdict["verdict"] == "revise" else [])
                    newly_seen.append(seen_record(item, "review_drop"))
                    break
                draft = summarize(item, args.model, args.ollama_timeout, "; ".join(verdict["reasons"]))
            if time_budget_exhausted:
                decisions.append(record)
                break
        except Exception as exc:
            record["final"] = "error"
            record["reasons"] = [f"{type(exc).__name__}: {str(exc)[:500]}"]
        decisions.append(record)
    candidates = candidate_pool[:candidate_index]
    # Phase 2 is a distinct, strict final gate. A draft that did not pass this
    # pass is never written to reader-facing JSON/Markdown, even if time runs out.
    final_audits: list[dict[str, Any]] = []
    publishable: list[dict[str, Any]] = []
    for draft in accepted:
        item = {"url": draft.get("source_url", ""), "title": draft.get("source_title", ""), "snippet": draft.get("source_excerpt", ""), "article_text": draft.get("source_article_text", ""), "category": draft.get("category", "other_ai"), "published_at": draft.get("published_at"), "source_id": draft.get("source_name", ""), "source_label": draft.get("source_name", "")}
        audit: dict[str, Any] = {"source_url": item["url"], "title": item["title"], "rounds": []}
        if now_jst() >= deadline:
            audit.update({"final": "drop", "reasons": ["final_audit_budget_reached"]})
            final_audits.append(audit)
            continue
        try:
            status(f"final audit source={item['url']}")
            verdict = final_audit(item, draft, publishable, seen, facts, args.model, args.ollama_timeout)
            audit["rounds"].append({"draft": draft, "review": verdict})
            if verdict["verdict"] == "revise" and now_jst() < deadline:
                revised = summarize(item, args.model, args.ollama_timeout, "; ".join(verdict["reasons"]))
                verdict = final_audit(item, revised, publishable, seen, facts, args.model, args.ollama_timeout)
                audit["rounds"].append({"draft": revised, "review": verdict})
                if verdict["verdict"] == "pass":
                    draft = revised
            if verdict["verdict"] == "pass":
                publishable.append(draft)
                audit.update({"final": "pass", "reasons": verdict["reasons"]})
            else:
                audit.update({"final": "drop", "reasons": verdict["reasons"]})
        except Exception as exc:
            audit.update({"final": "drop", "reasons": [f"{type(exc).__name__}: {str(exc)[:500]}"]})
        final_audits.append(audit)
    accepted = publishable
    # Preserve latest record per normalized URL, bounded so state remains manageable.
    by_url = {x.get("url"): x for x in seen if x.get("url")}
    for entry in newly_seen: by_url[entry["url"]] = entry
    combined = sorted(by_url.values(), key=lambda x: x.get("first_seen", ""))[-5000:]
    atomic_json(SEEN_PATH, combined)
    log = {
        "date": date, "generated_at": now_jst().isoformat(), "window_hours": hours, "model": args.model,
        "time_budget": {"started_at": run_started.isoformat(), "deadline": deadline.isoformat(), "stop_new_work_at": stop_new_work_at.isoformat(), "draft_minutes": draft_minutes, "total_minutes": total_minutes, "exhausted": time_budget_exhausted},
        "counts": {"sources": len(sources), "raw": len(raw), "fresh": len(fresh), "candidates": len(candidates), "phase1_pass": sum(x.get("final") == "pass" for x in decisions), "final_pass": len(accepted), "revise": sum(max(0, len(x.get("rounds", [])) - 1) for x in decisions), "drop": sum(x.get("final") == "drop" for x in decisions), "errors": sum(x.get("final") == "error" for x in decisions), "dedup_layer1": len(l1_skipped)},
        "feed_errors": feed_errors, "image_errors": image_errors, "dedup_layer1_skipped": l1_skipped, "decisions": decisions, "final_audits": final_audits, "git": gitlog
    }
    digest_path = ROOT / "summaries" / f"{date}.md"
    log_path = ROOT / "logs" / f"{date}-review.json"
    if accepted:
        digest = render_digest(date, accepted)
        atomic_write(digest_path, digest)
        update_readme(date, digest)
        write_web_data(date, accepted, combined)
    atomic_json(log_path, log)
    backup_status = backup_artifacts(backup_dir)
    log["backup"] = backup_status
    atomic_json(log_path, log)
    push_succeeded = True
    if args.push:
        push_succeeded = git_commit_push(date, gitlog)
        log["git"] = gitlog
        atomic_json(log_path, log)
    counts = log["counts"]
    print(json.dumps({"date": date, "summary_written": bool(accepted), "summary_path": str(digest_path), "log_path": str(log_path), "counts": counts, "feed_errors": len(feed_errors), "backup": backup_status, "git": gitlog}, ensure_ascii=False, indent=2))
    processing_errors = counts["errors"]
    all_candidates_failed = bool(candidates) and processing_errors == len(candidates)
    no_output_with_errors = bool(candidates) and not accepted and processing_errors > 0
    if all_candidates_failed or no_output_with_errors:
        print(f"ERROR: model processing failed (candidates={len(candidates)}, accepted={len(accepted)}, errors={processing_errors}); refusing a silent success.", file=sys.stderr)
        return 2
    if args.push and not push_succeeded:
        print(f"ERROR: publication failed at {gitlog.get('push', 'unknown')}; refusing a silent success.", file=sys.stderr)
        return 3
    return 0


def seen_record(item: dict[str, Any], disposition: str, draft: dict[str, Any] | None = None) -> dict[str, Any]:
    title = (draft or {}).get("title_ja") or item["title"]
    summary = (draft or {}).get("summary_ja") or item["snippet"][:1000]
    record = {"url": item["url"], "title": title, "summary": summary, "category": item["category"], "first_seen": now_jst().isoformat(), "published_at": item.get("published_at"), "fingerprint": hashlib.sha256((item["url"] + "\n" + item["title"]).encode()).hexdigest(), "disposition": disposition}
    if draft:
        for key in ("title_ja", "title_en", "pricing_note", "deadline", "eligibility", "is_campaign", "source_url"):
            if key in draft:
                record[key] = draft[key]
    if candidate_scope(item) in {"campaign", "pricing"}:
        record["offer_evidence"] = clean_text(f"{item.get('title', '')} {item.get('snippet', '')}", 5000).lower()
    return record


if __name__ == "__main__":
    raise SystemExit(main())
