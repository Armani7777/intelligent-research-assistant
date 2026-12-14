# Test fixtures (clearly labelled)

| File | What it is | Licence |
|---|---|---|
| `openalex_search_rag.json` | **Recorded** OpenAlex `/works?search=` response from 2026-12-13 (stage-6 source pilot), trimmed to 5 results and selected fields. Used by contract tests via `httpx.MockTransport`. | OpenAlex data CC0 |
| `corpus_sample.jsonl` | First 60 cs.IR / cs.DL records of the owner's May-2026 arXiv corpus (`Armani7777/arxiv-similar-paper-retrieval`). Used by e2e/CI as a small local corpus. | Repo MIT; arXiv metadata CC0 |
| `corpus_graph_seed.jsonl` | One record: the DPR paper (arXiv 2004.04906), title and authors taken from the recorded OpenAlex seed in `openalex_graph_dpr.json`; abstract left empty. Lets the citation-map screenshots use the paper whose neighbourhood is recorded. | arXiv metadata CC0; OpenAlex CC0 |
