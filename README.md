# Hack-Mentimeter
Hackathon Project


A Python participant agent for authorized Mentimeter rehearsals. Start with the [local guide](how-to-run-local.md). The offline demo uses Chromium and scripted model output. Live selectors and Groq calls still need validation in a hosted session.

## One item at a time

Playwright joins once. LangGraph observes the rendered question and visible index, classifies the controls, optionally retrieves sources, requests JSON from Groq, validates it, submits and waits for visible confirmation. Each outcome goes to JSONL before waiting for another unseen question/index pair. No participant API, interception or model tools. The system prompt treats delimited question and source text as untrusted data.

* The shorter of the visible countdown and 12 seconds sets the budget. The model yields one second to the browser. A changed question, reordered choices or expired timer blocks submission. Missing acknowledgements produce `unverified` and never trigger a second click.
* Invalid JSON or a bad option gets one correction attempt. A 429 gets one backoff per attempt if Retry-After fits. Otherwise the item is skipped. General mode accepts medium or high confidence. Low confidence means skip.
* Docs mode requires cosine similarity ≥ 0.24, high confidence, valid citation IDs and the literal answer in at least one cited chunk. A logged abstention counts as the agent's response to that item. No vote is sent. This conservative rule can miss paraphrases and cannot prove a cited statement entails the answer.
* Local TF-IDF vectors and an in-memory FAISS inner-product index need no embedding service. Use small English corpora. Dense storage scales with vocabulary times chunk count. The score cutoff is a starting heuristic.

## Reproducible comparison

[Offline results](results.ndjson) cover five fixed questions including an absent fact, against fictional ferry documents. Evidence accuracy tests answer-string presence or correct empty retrieval. Latency excludes indexing. Estimates divide prompt characters by four, rounded up per message. No tokens were sent in this run.

|Words|Top k|Evidence accuracy|Mean search ms|Estimated input tokens total|
|---:|---:|---:|---:|---:|
|12|1|100%|0.954|453|
|12|2|100%|0.358|453|
|32|1|80%|0.423|439|
|32|2|80%|0.401|439|

Defaults are 12 words and k=1 because a second hit added no coverage after filtering. This small sample cannot establish general accuracy. Use the live comparison for exact-match answer accuracy and reported input tokens.

## Limits

English, single-select and short text only. Identical questions without distinct visible indices are deduplicated. A host must advance skipped items. Optional OCR reads printed text in question images with a visible heading. Purely visual reasoning, login and nickname screens require separate handling. Logs contain question text and model output. Keep them private.
