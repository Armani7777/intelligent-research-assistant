"""Tiny stand-in for api.openalex.org used by the end-to-end tests (never by production).

- `/works?filter=...` is answered from the recorded graph fixture (real OpenAlex data, CC0, recorded 2026-12-14).
  A seed lookup answers only for the recorded DPR paper (its ACL DOI, its arXiv DOI or its OpenAlex id) and returns
  the recorded work unchanged; any other seed gets no results, as OpenAlex does for an unknown paper. The fake never
  rewrites a record to match the request, so it cannot merge DPR's identifiers into another paper.
- Every other GET (keyword search) gets 503, so the Discover outage path stays covered.
- `POST /v1/messages` is a stand-in for the Claude Messages API, so e2e runs the real SDK adapter over HTTP with no
  key and no spend. It does not read or summarise anything: it returns one fixed sentence that cites the first PDF
  source sent (else the first source), marked as coming from the test provider, and fixed token counts.
"""

import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

GRAPH = json.loads((Path(__file__).parent / "openalex_graph_dpr.json").read_text())
SEED_KEY = "doi:10.18653/v1/2020.emnlp-main.550"
DPR_LOOKUPS = {SEED_KEY, "doi:10.48550/arxiv.2004.04906", "openalex:w3015883388"}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        f = q.get("filter")
        if url.path != "/works" or not f:
            return self._send(503, {"error": "fake provider: search is offline in e2e"})
        n = int(q.get("per_page", 25))
        if f.startswith(("doi:", "openalex:")):
            known = f.lower() in DPR_LOOKUPS
            results = [GRAPH[SEED_KEY]["results"][0]] if known else []
            data = {"meta": {"count": len(results), "cost_usd": 0.0001}, "results": results}
        elif f in GRAPH:
            data = {**GRAPH[f], "results": GRAPH[f]["results"][:n]}
        else:
            data = {"meta": {"count": 0, "cost_usd": 0.0001}, "results": []}
        return self._send(200, data)

    def do_POST(self):  # noqa: N802
        url = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        req = json.loads(self.rfile.read(n) or b"{}")
        if url.path != "/v1/messages":
            return self._send(404, {"type": "error", "error": {"type": "not_found_error", "message": "fake"}})
        user = req["messages"][0]["content"]
        keys = re.findall(r'<source id="(S\d+)" kind="pdf"', user) or re.findall(r'<source id="(S\d+)"', user)
        cites = keys[:1]
        answer = {
            "insufficient_evidence": not cites,
            "sentences": [{"text": "Test provider answer: see the first retrieved passage.", "sources": cites}],
        }
        return self._send(
            200,
            {
                "id": "msg_fake",
                "type": "message",
                "role": "assistant",
                "model": req["model"],
                "content": [{"type": "text", "text": json.dumps(answer)}],
                "stop_reason": "end_turn",
                "stop_sequence": None,
                "usage": {"input_tokens": 1200, "output_tokens": 150},
            },
        )

    def _send(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8799), Handler).serve_forever()
