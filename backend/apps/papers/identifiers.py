"""Identifier normalization. Pure functions; unit-tested."""

import re

_DOI_PREFIXES = ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:")
_ARXIV_NEW = re.compile(r"^(\d{4}\.\d{4,5})(v\d+)?$")
_ARXIV_OLD = re.compile(r"^([a-z\-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?$", re.IGNORECASE)
_ARXIV_DOI = re.compile(r"^10\.48550/arxiv\.(.+)$", re.IGNORECASE)


def normalize_doi(value: str | None) -> str | None:
    if not value:
        return None
    v = value.strip()
    for p in _DOI_PREFIXES:
        if v.lower().startswith(p):
            v = v[len(p) :]
            break
    v = v.strip().lower()
    return v if v.startswith("10.") and "/" in v else None


def normalize_arxiv(value: str | None) -> str | None:
    """'https://arxiv.org/abs/2404.08189v2' -> '2404.08189' (version stripped)."""
    if not value:
        return None
    v = value.strip()
    for p in ("https://arxiv.org/abs/", "http://arxiv.org/abs/", "https://arxiv.org/pdf/", "arxiv:", "arXiv:"):
        if v.lower().startswith(p.lower()):
            v = v[len(p) :]
            break
    v = v.removesuffix(".pdf")
    for rx in (_ARXIV_NEW, _ARXIV_OLD):
        m = rx.match(v)
        if m:
            return m.group(1).lower()
    return None


def arxiv_from_doi(doi: str | None) -> str | None:
    m = _ARXIV_DOI.match(doi or "")
    return normalize_arxiv(m.group(1)) if m else None


def normalize_openalex(value: str | None) -> str | None:
    if not value:
        return None
    v = value.rsplit("/", 1)[-1].strip().upper()
    return v if re.fullmatch(r"W\d+", v) else None


def identifier_url(scheme: str, value: str) -> str:
    return {
        "doi": f"https://doi.org/{value}",
        "arxiv": f"https://arxiv.org/abs/{value}",
        "openalex": f"https://openalex.org/{value}",
        "pmid": f"https://pubmed.ncbi.nlm.nih.gov/{value}/",
    }[scheme]
