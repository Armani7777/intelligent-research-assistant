"""Citation formatting with citeproc-py and the official CSL styles (D-008, D-034).

The styles in ./csl are unmodified copies from citation-style-language/styles (CC BY-SA 3.0).
"""

import re
import warnings
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

import nh3
from citeproc import Citation, CitationItem, CitationStylesBibliography, CitationStylesStyle, formatter
from citeproc.source import Locator
from citeproc.source.json import CiteProcJSON

CSL_DIR = Path(__file__).parent / "csl"
STYLES = {"apa": "apa.csl", "ieee": "ieee.csl"}
CSL_TYPES = ("article-journal", "article", "paper-conference", "book", "chapter", "report", "thesis", "webpage")
FIELDS = ("type", "title", "authors", "year", "container_title", "volume", "issue", "page", "publisher", "doi", "url")
ENGINE = f"citeproc-py {version('citeproc-py')}"

_PAPER_TYPES = {
    "article": "article-journal",
    "journal-article": "article-journal",
    "preprint": "article",
    "posted-content": "article",
    "proceedings-article": "paper-conference",
    "conference-paper": "paper-conference",
    "book": "book",
    "book-chapter": "chapter",
    "report": "report",
    "dissertation": "thesis",
}


@lru_cache(maxsize=4)
def style(name: str) -> CitationStylesStyle:
    return CitationStylesStyle(str(CSL_DIR / STYLES[name]), validate=False)


def style_title(name: str) -> str:
    m = re.search(r"<title>(.*?)</title>", (CSL_DIR / STYLES[name]).read_text(encoding="utf-8"))
    return m.group(1) if m else name


def split_name(name: str) -> dict:
    name = " ".join(name.split())
    if not name:
        return {"literal": "Unknown"}
    if "," in name:
        family, given = (x.strip() for x in name.split(",", 1))
        return {"family": family, "given": given} if given else {"family": family}
    parts = name.split(" ")
    if len(parts) == 1:
        return {"family": parts[0]}
    # Keep lowercase particles with the family name: "Ludwig van Beethoven" -> family "van Beethoven".
    i = len(parts) - 1
    while i > 1 and parts[i - 1][:1].islower():
        i -= 1
    return {"family": " ".join(parts[i:]), "given": " ".join(parts[:i])}


def paper_fields(item) -> dict:
    """Citation fields derived from the shared paper record (before the owner's corrections)."""
    p = item.paper
    ids = dict(p.private_identifiers) if p.owner_workspace_id else {i.scheme: i.value for i in p.identifiers.all()}
    arxiv = ids.get("arxiv")
    ctype = _PAPER_TYPES.get(p.type or "", "article-journal" if p.venue else "article")
    out = {
        "type": ctype,
        "title": p.title,
        "authors": [split_name(a.name) for a in p.authorships.all()],
        "year": p.publication_year,
        "container_title": p.venue or "",
        "volume": "",
        "issue": "",
        "page": "",
        "publisher": "arXiv" if arxiv and not p.venue else "",
        "doi": ids.get("doi") or "",
        "url": p.oa_url or (f"https://arxiv.org/abs/{arxiv}" if arxiv else ""),
    }
    return out


def effective(item) -> tuple[dict, dict, dict]:
    base = paper_fields(item)
    meta = getattr(item, "citation_metadata", None)
    overrides = dict(meta.overrides) if meta else {}
    eff = {**base, **overrides}
    source = {k: ("override" if k in overrides else "paper") for k in FIELDS}
    return eff, overrides, source


def to_csl(key: str, f: dict) -> dict:
    out = {"id": key, "type": f.get("type") or "article", "title": f.get("title") or "Untitled"}
    authors = [a for a in f.get("authors") or [] if a]
    if authors:
        out["author"] = authors
    if f.get("year"):
        out["issued"] = {"date-parts": [[int(f["year"])]]}
    for src, dst in (
        ("container_title", "container-title"),
        ("volume", "volume"),
        ("issue", "issue"),
        ("page", "page"),
        ("publisher", "publisher"),
        ("doi", "DOI"),
        ("url", "URL"),
    ):
        if f.get(src):
            out[dst] = str(f[src])
    return out


def _clean_html(s: str) -> str:
    return nh3.clean(s, tags={"i", "b", "span", "sup", "sub"}, attributes={})


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", nh3.clean(s, tags=set())).replace("&amp;", "&").strip()


def _fix_label(s: str) -> str:
    # IEEE entries come back as "[1]P. Lewis"; the CSL style aligns the number in a column, we add a space.
    return re.sub(r"^\[(\d+)\](?=\S)", r"[\1] ", s)


def render(style_name: str, citations: list[dict], items: dict) -> dict:
    """citations: [{"id", "items": [{"item_id", "locator"}]}] in document order. items: item_id -> fields."""
    keys = {iid: f"k{n}" for n, iid in enumerate(items)}
    source = CiteProcJSON([to_csl(keys[iid], f) for iid, f in items.items()])
    st = style(style_name)
    out_cites = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bib = CitationStylesBibliography(st, source, formatter.html)
        objs = []
        for c in citations:
            present = [it for it in c["items"] if it["item_id"] in items]
            missing = [it["item_id"] for it in c["items"] if it["item_id"] not in items]
            cit = None
            if present:
                cit = Citation(
                    [
                        CitationItem(keys[it["item_id"]], locator=Locator("page", page_locator(it["locator"])))
                        if page_locator(it["locator"])
                        else CitationItem(keys[it["item_id"]])
                        for it in present
                    ]
                )
                bib.register(cit)
            objs.append((c["id"], cit, missing))
        bib.sort()
        for cid, cit, missing in objs:
            text = "".join(str(x) for x in _flatten(bib.cite(cit, lambda _i: None))) if cit else ""
            if missing:
                text = (text + " " if text else "") + "[missing source]"
            out_cites.append({"id": cid, "text": _plain(text), "missing_item_ids": missing})
        by_key = {v: k for k, v in keys.items()}
        entries = []
        seen = set()
        for key, entry in zip(bib.keys, bib.bibliography(), strict=False):
            iid = by_key[key]
            seen.add(iid)
            h = _fix_label(_clean_html(str(entry)))
            entries.append({"item_id": iid, "html": h, "text": _plain(h)})
    for iid, f in items.items():  # never drop an item that could not be formatted
        if iid not in seen and any(iid in [i["item_id"] for i in c["items"]] for c in citations):
            entries.append({"item_id": iid, "html": "", "text": f.get("title") or "Untitled"})
    return {"citations": out_cites, "entries": entries}


def page_locator(s: str) -> str:
    """Users type "4", "p. 4" or "pp. 4-6"; the style adds its own label."""
    return re.sub(r"^(pp?\.?|pages?)\s*", "", (s or "").strip(), flags=re.I)


def _flatten(x):
    if isinstance(x, list | tuple):
        for y in x:
            yield from _flatten(y)
    else:
        yield x
