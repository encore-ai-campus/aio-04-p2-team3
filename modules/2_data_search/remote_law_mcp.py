"""Bounded, read-only fallback to the public Korean Law MCP server.

Only curated law names, article numbers and the reference date leave the app.
The public server's response is evidence only when it identifies the requested
law, article and an effective date no later than the reference date.
"""
from __future__ import annotations

from datetime import date
import json
import os
import re
from urllib.parse import quote

import httpx

from . import law_api as drf
from . import statutes

ENDPOINT = "https://mcp.gomdori.app/law"
_LAW = re.compile(r"^법령명:\s*(.+)$", re.MULTILINE)
_EFFECTIVE = re.compile(r"^시행일:\s*(\d{4})[.\-]?(\d{2})[.\-]?(\d{2})", re.MULTILINE)
_ARTICLE = re.compile(r"^제\s*(\d+)\s*조(?:의\s*(\d+))?(?=\D|$)", re.MULTILINE)
_REQUEST = re.compile(r"^(제\d+조(?:의\d+)?)(?:\s*제(\d+)항)?$")


def _message(response: httpx.Response) -> dict:
    """Decode one bounded JSON or SSE response from stateless MCP HTTP."""
    response.raise_for_status()
    if len(response.content) > 100_000:
        raise ValueError("MCP response too large")
    if "text/event-stream" in response.headers.get("content-type", ""):
        for line in response.text.splitlines():
            if line.startswith("data: "):
                value = json.loads(line[6:])
                if isinstance(value, dict) and "result" in value:
                    return value
        raise ValueError("MCP result missing")
    value = response.json()
    if not isinstance(value, dict):
        raise ValueError("MCP response invalid")
    return value


def _call(client: httpx.Client, method: str, params: dict, request_id: int,
          session_id: str | None = None) -> tuple[dict, str | None]:
    headers = {"Accept": "application/json, text/event-stream",
               "Content-Type": "application/json",
               "MCP-Protocol-Version": "2025-06-18"}
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    result = client.post(ENDPOINT, headers=headers,
                         json={"jsonrpc": "2.0", "id": request_id,
                               "method": method, "params": params})
    message = _message(result)
    if "error" in message or not isinstance(message.get("result"), dict):
        raise ValueError("MCP request failed")
    return message["result"], result.headers.get("mcp-session-id") or session_id


def _article(text: str, law: str, article: str, as_of: date) -> dict | None:
    name = _LAW.search(text)
    effective = _EFFECTIVE.search(text)
    requested = _REQUEST.fullmatch(article)
    key = statutes.article_key(requested[1]) if requested else None
    if not (name and effective and key):
        return None
    if re.sub(r"\s+", "", name[1]) != re.sub(r"\s+", "", law):
        return None
    try:
        effective_date = date(*map(int, effective.groups()))
    except ValueError:
        return None
    if effective_date > as_of:
        return None
    match = next((item for item in _ARTICLE.finditer(text) if
                  (int(item[1]), int(item[2] or 0)) == key), None)
    if match is None:
        return None
    body = text[match.start():].split("\n\n", 1)[0].strip()
    if len(body) < len(article) + 5:
        return None
    if requested[2]:
        paragraph = int(requested[2])
        mark = chr(0x2460 + paragraph - 1) if 1 <= paragraph <= 20 else ""
        if not mark or mark not in body:
            return None
    label = article
    return {"law": law, "article": label, "summary": body[:350],
            "effective_date": effective_date.isoformat(),
            "url": "https://www.law.go.kr/법령/" + quote(law.replace(" ", "")) + "/" + quote(requested[1]),
            "verified": "verified", "title": "", "text": body, "snippet": body[:350]}


def fetch_articles(candidates: list[tuple[str, str]], as_of: date, limit: int = 8) -> list[dict]:
    """Fetch at most eight exact candidates; never forward the user's question."""
    if os.getenv("M2_REMOTE_LAW_MCP", "on").lower() in {"0", "false", "off"}:
        return []
    found = []
    with httpx.Client(timeout=httpx.Timeout(8.0, connect=3.0), follow_redirects=False) as client:
        _, session = _call(client, "initialize", {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "labor-law-m2", "version": "1.0"}}, 1)
        # This server uses stateless HTTP; notifications are not required for calls.
        for index, (law, article) in enumerate(dict.fromkeys(candidates[:8]), 2):
            requested = _REQUEST.fullmatch(article)
            key = statutes.article_key(requested[1]) if requested else None
            if len(found) >= limit or not key:
                continue
            try:
                result, session = _call(client, "tools/call", {
                    "name": "get_law_text", "arguments": {"lawName": law,
                    "jo": statutes.article_label(key),
                    "efYd": as_of.strftime("%Y%m%d")}}, index, session)
                if result.get("isError"):
                    continue
                text = "\n".join(item.get("text", "") for item in result.get("content", [])
                                 if isinstance(item, dict) and item.get("type") == "text")
                parsed = _article(text, law, article, as_of)
                if parsed:
                    found.append(parsed)
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                continue
    return found
