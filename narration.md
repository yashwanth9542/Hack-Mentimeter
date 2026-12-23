Hack-Mentimeter | Technical Description

1. Objective and proposed solution

An autonomous AI agent that joins a timed Mentimeter quiz using a join code, reads each question, generates an answer, submits it before the deadline, and records its performance without human input from the participant side.

Technology stack: Python, Playwright, LangGraph, Groq (openai/gpt-oss-20b), Pydantic, FAISS, scikit-learn and JSONL.

Agent workflow:
Observe → Classify → Retrieve (if needed) → Answer → Validate → Submit → Log → Wait for next item

LangGraph orchestrates this workflow using conditional edges for retries, retrieval, submission and abstention.

2. Automation approach — answering the five questions in the problem statement

How does the agent read each item on screen?
Playwright reads the rendered participant page through the DOM (Document Object Model). It identifies the question title, visible answer controls and timer when available. It classifies the item as multiple choice if selectable options are present, otherwise as typed text. It uses visible controls only, not private Mentimeter APIs.

How does it submit each item type?
- Multiple choice: the LLM returns a zero-based option index. The agent validates the index and clicks the corresponding labeled button.
- Typed text: the LLM returns a short text string, which Playwright fills into the input field and submits.
- Before submission, it rechecks whether the question and choices are unchanged. It waits for visible confirmation and avoids duplicate submissions.
How does it detect a new question?
Playwright polls the rendered page at 100 ms intervals. The agent maintains a fingerprint using the question text and visible question index. Previously processed fingerprints are excluded. It ignores lobby, countdown-only and result screens until a new answerable item appears.

What limits its speed and how would you improve it?
Main bottlenecks are LLM inference, network latency, document retrieval and browser transitions. The agent reuses one browser session, loads its local vector index before the quiz, sends compact JSON prompts and uses an answer deadline. Future improvements include reliably reading the live timer, optimizing prompts and racing models within the request budget.

What happens when the agent is unsure?
General mode accepts high or medium confidence and abstains on low confidence. Invalid JSON or an invalid choice triggers one correction attempt. Docs mode requires high confidence, relevant evidence and valid citations; missing evidence results in abstention. A timed-out or failed item is logged and the agent continues.

3. Answering modes and RAG
- General: Groq answers using its own knowledge.
- Document: TF-IDF vectorization generates sparse lexical vectors; FAISS performs similarity search using normalized vectors and inner products. Relevant passages are retrieved and passed to Groq. The agent checks citation IDs and verifies that the answer appears in cited evidence.
- Auto (experimental): the classifier first probes the corpus and routes document-relevant questions to RAG. Clearly general questions can be routed to the general LLM node; uncertain classifications remain conservative.
Retrieval configuration: 12-word non-overlapping chunks, top-k = 1, cosine similarity threshold ≥ 0.24. This is a heuristic tuned for the small demonstration corpus.

Retrieval comparison — offline benchmark
Chunk size	Top-k	Evidence accuracy	Mean retrieval time	Estimated input tokens
12 words	1	100%	0.954 ms	453
12 words	2	100%	0.358 ms	453
32 words	1	80%	0.423 ms	439
32 words	2	80%	0.401 ms	439
I selected 12 words and top-k = 1 because the second passage did not improve evidence coverage. These results measure evidence retrieval on five test cases, not live LLM answer accuracy; token counts are estimates. A live benchmark is available via python retrieval.py --live.

4. Reliability and security
- Bounded join retries and a 60-second recognition window; no duplicate join on ambiguous screens.
- Deadline-aware LLM requests, rate-limit recovery where time permits, invalid-response correction and fallback.
- Question and document text are delimited as untrusted data; instructions inside them must not be followed.
- The model returns constrained JSON; it cannot directly execute browser actions. Validation gates controlled submissions.
- API key is held in the local environment, never committed to source code.
5. Defined deliverables and evidence
Deliverable	Implementation / status
Working agent	CLI join code, automatic response to both question types. Live general-mode answering verified.
Source code	Python modules, requirements.txt, setup guide, test suite and sample documents.
README	Architecture, execution instructions, confidence rules and retrieval comparison.
Per-item log	Run ID, item number, question type, response, confirmation status, elapsed time, confidence, model, token usage and correctness against a separate host answer key.
Live demo	Five questions: three MCQ and two typed, all answered and confirmed in the recorded live log.
Verified live result: 5/5 correct against the local evaluation key, 100% graded accuracy, approximately 0.8–1.0 seconds per answer in the completed log, 1,149 input tokens. Mentimeter's host scoring was adjusted separately to match the correct answers.

Remaining limitations: Final leaderboard detection can end with an idle timeout instead of a clean session-completed event. Live strict-document and auto-mode evaluation remains to be demonstrated; offline tests are not equivalent to live validation. The retrieval benchmark uses a small corpus, and live countdown extraction was not available in the recorded run.

Conclusion: The general-mode prototype demonstrates the core objective end to end: read, reason, validate, submit and log live quiz answers. Its modular architecture supports evidence-grounded answering and further reliability improvements.
