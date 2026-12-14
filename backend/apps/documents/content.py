"""Validation and rendering of ProseMirror JSON document content.

Content is never stored as HTML. Every save is checked against a fixed allow-list; unknown attributes are
dropped, unknown node or mark types are rejected. Rendering to Markdown/HTML escapes all text.
"""

import html
import json
import re
import uuid
from dataclasses import dataclass, field

MAX_BYTES = 2 * 1024 * 1024
MAX_DEPTH = 40
MAX_CITATIONS = 2000
MAX_CITATION_ITEMS = 20
MAX_LOCATOR = 40

BLOCK = {"paragraph", "heading", "bulletList", "orderedList", "listItem", "blockquote", "codeBlock", "horizontalRule"}
INLINE = {"text", "hardBreak", "citation"}
NODES = BLOCK | INLINE | {"doc"}
MARKS = {"bold", "italic", "strike", "code", "link"}
SAFE_HREF = re.compile(r"^(https?:|mailto:)", re.I)


class ContentError(ValueError):
    pass


@dataclass
class Checked:
    doc: dict
    item_refs: dict[str, int] = field(default_factory=dict)  # library item id -> times cited
    citation_ids: list[str] = field(default_factory=list)
    word_count: int = 0


def _uuid(v) -> str:
    try:
        return str(uuid.UUID(str(v)))
    except (ValueError, TypeError, AttributeError):
        raise ContentError("Citation ids and item ids must be UUIDs.") from None


def _marks(marks) -> list[dict]:
    if marks is None:
        return []
    if not isinstance(marks, list):
        raise ContentError("Marks must be a list.")
    out = []
    for m in marks:
        t = m.get("type") if isinstance(m, dict) else None
        if t not in MARKS:
            raise ContentError(f"Unsupported mark: {t!r}.")
        if t == "link":
            href = str((m.get("attrs") or {}).get("href") or "").strip()
            if not SAFE_HREF.match(href) or len(href) > 2000:
                raise ContentError("Links must use http, https or mailto.")
            out.append({"type": "link", "attrs": {"href": href}})
        else:
            out.append({"type": t})
    return out


def validate(doc) -> Checked:
    try:
        size = len(json.dumps(doc, ensure_ascii=False).encode())
    except (TypeError, ValueError):
        raise ContentError("Content is not valid JSON.") from None
    if size > MAX_BYTES:
        raise ContentError("Document is larger than 2 MB.")
    if not isinstance(doc, dict) or doc.get("type") != "doc":
        raise ContentError("Content must be a ProseMirror document.")
    res = Checked(doc={})
    words = 0

    def walk(n, depth):
        nonlocal words
        if depth > MAX_DEPTH:
            raise ContentError("Document is nested too deeply.")
        if not isinstance(n, dict):
            raise ContentError("Every node must be an object.")
        t = n.get("type")
        if t not in NODES or (t == "doc" and depth):
            raise ContentError(f"Unsupported node: {t!r}.")
        attrs = n.get("attrs") or {}
        if not isinstance(attrs, dict):
            raise ContentError("Node attributes must be an object.")
        out: dict = {"type": t}
        if t == "text":
            text = n.get("text")
            if not isinstance(text, str) or not text:
                raise ContentError("Text nodes need text.")
            out["text"] = text
            words += len(re.findall(r"\w+", text))
            marks = _marks(n.get("marks"))
            if marks:
                out["marks"] = marks
            return out
        if t == "heading":
            level = attrs.get("level")
            if level not in (1, 2, 3):
                raise ContentError("Heading level must be 1, 2 or 3.")
            out["attrs"] = {"level": level}
        elif t == "orderedList":
            start = attrs.get("start", 1)
            if not isinstance(start, int) or start < 1:
                raise ContentError("List start must be a positive integer.")
            out["attrs"] = {"start": start}
        elif t == "citation":
            cid = _uuid(attrs.get("id"))
            items = attrs.get("items")
            if not isinstance(items, list) or not 1 <= len(items) <= MAX_CITATION_ITEMS:
                raise ContentError("A citation needs 1 to 20 sources.")
            clean = []
            for it in items:
                if not isinstance(it, dict):
                    raise ContentError("Citation sources must be objects.")
                iid = _uuid(it.get("item_id"))
                loc = it.get("locator") or ""
                if not isinstance(loc, str) or len(loc) > MAX_LOCATOR:
                    raise ContentError("Locator must be text of at most 40 characters.")
                clean.append({"item_id": iid, "locator": loc.strip()})
                res.item_refs[iid] = res.item_refs.get(iid, 0) + 1
            res.citation_ids.append(cid)
            if len(res.citation_ids) > MAX_CITATIONS:
                raise ContentError("Too many citations.")
            out["attrs"] = {"id": cid, "items": clean}
            return out
        children = n.get("content")
        if children is not None:
            if not isinstance(children, list):
                raise ContentError("Node content must be a list.")
            if t in INLINE or t == "horizontalRule":
                raise ContentError(f"{t} cannot have content.")
            out["content"] = [walk(c, depth + 1) for c in children]
        return out

    res.doc = walk(doc, 0)
    if not res.doc.get("content"):
        res.doc["content"] = [{"type": "paragraph"}]
    if len(set(res.citation_ids)) != len(res.citation_ids):
        raise ContentError("Citation ids must be unique.")
    res.word_count = words
    return res


# ---------------------------------------------------------------- rendering

CiteText = dict[str, str]  # citation node id -> rendered in-text citation


def _md_escape(s: str) -> str:
    return re.sub(r"([\\`*_\[\]<>#|])", r"\\\1", s)


def _inline_md(nodes, cites: CiteText) -> str:
    out = []
    for n in nodes or []:
        t = n["type"]
        if t == "hardBreak":
            out.append("  \n")
        elif t == "citation":
            out.append(_md_escape(cites.get(n["attrs"]["id"], "[missing citation]")))
        else:
            s = n["text"]
            marks = {m["type"]: m for m in n.get("marks", [])}
            s = f"`{s.replace('`', '')}`" if "code" in marks else _md_escape(s)
            if "bold" in marks:
                s = f"**{s}**"
            if "italic" in marks:
                s = f"*{s}*"
            if "strike" in marks:
                s = f"~~{s}~~"
            if "link" in marks:
                href = marks["link"]["attrs"]["href"].replace(")", "%29").replace(" ", "%20")
                s = f"[{s}]({href})"
            out.append(s)
    return "".join(out)


def to_markdown(doc: dict, cites: CiteText) -> str:
    def block(n, prefix="") -> list[str]:
        t = n["type"]
        c = n.get("content", [])
        if t == "paragraph":
            return [prefix + _inline_md(c, cites)]
        if t == "heading":
            return ["#" * (n["attrs"]["level"] + 1) + " " + _inline_md(c, cites)]
        if t == "horizontalRule":
            return ["---"]
        if t == "codeBlock":
            code = "".join(x.get("text", "") for x in c).replace("```", "` ` `")
            return ["```", *code.split("\n"), "```"]
        if t == "blockquote":
            return [("> " + line) if line else ">" for b in c for line in block(b) + [""]][:-1]
        if t in ("bulletList", "orderedList"):
            lines = []
            start = n.get("attrs", {}).get("start", 1)
            for i, li in enumerate(c):
                marker = "- " if t == "bulletList" else f"{start + i}. "
                sub = [line for b in li.get("content", []) for line in block(b)]
                for j, line in enumerate(sub or [""]):
                    lines.append((marker if j == 0 else " " * len(marker)) + line)
            return lines
        return []

    parts = []
    for b in doc.get("content", []):
        lines = block(b)
        if lines and any(x.strip() for x in lines):
            parts.append("\n".join(lines))
    return "\n\n".join(parts)


def _inline_html(nodes, cites: CiteText) -> str:
    out = []
    for n in nodes or []:
        t = n["type"]
        if t == "hardBreak":
            out.append("<br>")
        elif t == "citation":
            out.append(
                f'<span class="citation">{html.escape(cites.get(n["attrs"]["id"], "[missing citation]"))}</span>'
            )
        else:
            s = html.escape(n["text"])
            for m in n.get("marks", []):
                mt = m["type"]
                if mt == "link":
                    s = f'<a href="{html.escape(m["attrs"]["href"], quote=True)}" rel="noopener noreferrer">{s}</a>'
                else:
                    tag = {"bold": "strong", "italic": "em", "strike": "s", "code": "code"}[mt]
                    s = f"<{tag}>{s}</{tag}>"
            out.append(s)
    return "".join(out)


def to_html_body(doc: dict, cites: CiteText) -> str:
    def block(n) -> str:
        t = n["type"]
        c = n.get("content", [])
        if t == "paragraph":
            return f"<p>{_inline_html(c, cites)}</p>"
        if t == "heading":
            lv = n["attrs"]["level"] + 1
            return f"<h{lv}>{_inline_html(c, cites)}</h{lv}>"
        if t == "horizontalRule":
            return "<hr>"
        if t == "codeBlock":
            return "<pre><code>" + html.escape("".join(x.get("text", "") for x in c)) + "</code></pre>"
        if t == "blockquote":
            return "<blockquote>" + "".join(block(b) for b in c) + "</blockquote>"
        if t == "bulletList":
            return "<ul>" + "".join(block(b) for b in c) + "</ul>"
        if t == "orderedList":
            start = n.get("attrs", {}).get("start", 1)
            return f'<ol start="{int(start)}">' + "".join(block(b) for b in c) + "</ol>"
        if t == "listItem":
            return "<li>" + "".join(block(b) for b in c) + "</li>"
        return ""

    return "\n".join(block(b) for b in doc.get("content", []))
