# Hack-Mentimeter
Hackathon Project


A Python participant agent for authorized Mentimeter rehearsals. Start with the [local guide](how-to-run-local.md). The five-item offline demo uses Chromium and scripted model output. Live mode uses the real Groq API and the authorized Mentimeter participant UI; its selectors still need validation in a host-created live session. No live session is claimed to have been run.

## One item at a time

Playwright joins through the visible code form, with bounded retries for explicitly failed joins or slow pre-submit page loads. It can fill a visible nickname field. If the post-join page is ambiguous, it stops rather than creating duplicate participants. LangGraph observes the rendered question and visible index, classifies the controls, optionally retrieves sources, requests JSON from Groq, validates it, submits and waits for visible confirmation. Each outcome goes to JSONL before waiting for another unseen question/index pair. A bounded read retry recovers from slow pages; a terminal idle/page failure is summarized separately from normal session completion. No participant API, interception or model tools. The system prompt treats delimited question and source text as untrusted data.

* The shorter of the visible countdown and 12 seconds sets the budget. The model yields one second to the browser. A changed question, reordered choices or expired timer blocks submission. Missing acknowledgements produce `unverified` and never trigger a second click.
* Invalid JSON or a bad option gets one correction attempt. A 429 gets one backoff per attempt if Retry-After fits. Otherwise the item is skipped. General mode accepts medium or high confidence. Low confidence means skip.
* Docs mode requires cosine similarity ≥ 0.24, high confidence, valid citation IDs and the literal answer in at least one cited chunk. A logged abstention counts as the agent's response to that item. No vote is sent. This conservative rule can miss paraphrases and cannot prove a cited statement entails the answer.
* Local TF-IDF vectors and an in-memory FAISS inner-product index need no embedding service. Use small English corpora. Dense storage scales with vocabulary times chunk count. The score cutoff is a starting heuristic.

## Live verification checklist

1. Run the five-item offline demo in both modes. All five should be confirmed.
2. Set `GROQ_API_KEY` in the local terminal and run `python agent.py --check-groq`. This sends one synthetic arithmetic question only; an OK means the real model responded in the expected format.
3. Create an authorized **Quiz Competition** presentation with three Select Answer and two Type Answer slides. Choose a generous timer (e.g. 30 seconds), start from your phone, then enter its current numeric code on your laptop. Do not join anyone else's presentation.
4. Run general mode and separately docs mode. Compare the participant log against the host's answers; use `--answer-key` for an optional offline scoring key (exact question text to acceptable strings).
5. Run `python retrieval.py --live` to compare answer accuracy and reported input tokens on the same cases.

Each item log has a run ID, item number, type, status, confidence, proposed answer, confirmed response (null for unverified/abstained), time, model and correctness. Correctness is calculated from a matching host-provided key for **confirmed** responses only; without one it is unknown, never inferred from the LLM confidence. The summary includes counts, graded accuracy and input tokens. An idle/error stop is not a successful completed session. The host-created scoring key is kept separate from model context.

The two required modes remain explicit. General mode uses the LLM's own knowledge; docs mode always retrieves before answering and never falls back to general knowledge. The agent decides per item whether to submit or abstain.

Optional experimental **auto mode** (`--auto --docs quiz_docs`) classifies each question. First probe the corpus. Relevant evidence or explicit document wording routes to `retrieve → rag_answer`; otherwise a deadline-limited JSON classifier may route to the general `answer` node only with high confidence. Uncertain/failed classifications stay in docs mode and abstain without evidence. The routing reason and actual selected mode are logged. This is a conservative heuristic, not proof of intent; test classification errors separately, and use strict docs mode for a document-only evaluation.

Four fictional Aurora Labs documents live in `quiz_docs/`. See [mixed host questions and answers](examples/auto-answers.json). `python agent.py --demo --auto --docs quiz_docs --headless` exercises scripted mixed routing with 3 document questions and 2 general questions. Live auto routing can consume an additional Groq request per no-evidence question, so watch request/minute limits.

Public UI reference: [Mentimeter quiz participation](https://help.mentimeter.com/en/articles/2968253-participating-in-a-quiz-competition). The visible entry point is [menti.com](https://www.menti.com/). [Groq JSON object mode](https://console.groq.com/docs/structured-outputs) and [reasoning controls](https://console.groq.com/docs/reasoning) are used; a real API key and quota are required to validate.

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

English, single-select and short text only. Identical questions without distinct visible indices are deduplicated. A host must advance skipped items. Optional OCR reads printed text in question images with a visible heading. Purely visual reasoning and login screens require separate handling. Nickname controls use conservative visible-label matching; undiscovered controls need verification in a hosted session. Logs contain question text and model output. Keep them private.
