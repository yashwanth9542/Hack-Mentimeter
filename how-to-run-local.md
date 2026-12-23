# Run locally

## 1. Set up

Extract the ZIP and open a terminal in the folder containing agent.py. For a Git bundle use `git clone Hackathon-Menti-BT.bundle Hackathon-Menti-BT` and enter that folder. Use 64-bit Python 3.12, a network connection for installation, and a fresh virtual environment.

### Linux or macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium
```

On Ubuntu with missing browser libraries use `python -m playwright install --with-deps chromium` with system package installation privileges. To use an existing compatible Chromium binary instead, set `export CHROMIUM=/usr/bin/chromium` to its actual path.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m playwright install chromium
```

If activation is disabled, replace python in each subsequent command with `.\.venv\Scripts\python.exe`.

## 2. Rehearse without credentials

```bash
python -m unittest -v
python agent.py --demo --headless
python agent.py --demo --docs sources --headless
python agent.py --demo --auto --docs quiz_docs --headless
python retrieval.py
```

Expect 16 tests, then five lines per rehearsal ending in `confirmed ok` and a summary. Remove --headless to watch. The fixture shows three choice and two text items and advances after a vote or simulated timeout. Use the bundled sources and defaults for this demo. Fixture responses are scripted, not live Groq answers.

## 3. Connect Groq

Create a key in [Groq Console](https://console.groq.com/keys). Set it in the current terminal. No .env loader is used. Never commit keys.

Bash

```bash
read -rs -p 'Groq key ' GROQ_API_KEY
export GROQ_API_KEY
```

PowerShell 7

```powershell
$env:GROQ_API_KEY = Read-Host 'Groq key' -MaskInput
```

The default is openai/gpt-oss-20b with low reasoning effort. The published free plan listed 10 requests/minute, 100/day, 8,000 tokens/minute and 200,000/day when checked. Verify [models](https://console.groq.com/docs/models), [rate limits](https://console.groq.com/docs/rate-limits) and your account quota before running. Set GROQ_MODEL to override with a chat model supporting JSON object output. Rapid sessions and retries can exhaust quota.

Verify the real API before starting a session:

```powershell
.\.venv\Scripts\python.exe agent.py --check-groq
```

Expect `{"groq":"ok", ...}`. This sends a synthetic arithmetic question only; never paste the key into logs or chat.

## 4. Join an authorized session

Use a practice presentation with permission to send questions and, in docs mode, matching source excerpts to Groq. Replace 12345678 with the current participant code. Choose one command. Each can cast real votes.

```bash
python agent.py --code 12345678 --seconds 25 --log general.jsonl
python agent.py --code 12345678 --docs sources --chunk 12 --k 1 --seconds 25 --log docs.jsonl
```

Start headed to inspect the UI. Use a 30-second host timer and a 25-second agent cap; the shorter visible timer takes precedence. Present three Select Answer and two Type Answer slides. The code is supplied at the command line; spaces in a quoted code are removed. The agent can fill a clearly labelled nickname field; use `--nickname "Practice Agent"` to change it. Unknown or ambiguous join screens stop rather than resubmit. The public entry screen's code placeholder is supported; live question and acknowledgement selectors still require testing against your own session.

For correctness, optionally save a host-owned key in `private/answers.json` (ignored by Git) and pass `--answer-key private/answers.json`. Format:

```json
{
  "What is 12 × 8?": ["96"],
  "What is the chemical symbol for oxygen?": ["O"]
}
```

Use exact question text and all acceptable variants, including choice labels. The key is not sent to Groq. Correctness is null for unconfirmed votes or missing keys. An end summary reports confirmed/abstained/unverified counts and graded accuracy. Use the host results to reconcile unknown correctness.  Compare the host's received votes with the log. Keep the same browser open until the end message appears or press Ctrl+C. To use your own material put UTF-8 .txt files directly in private/ and pass --docs private. The index rebuilds on launch. For image text install Tesseract with English data, verify `tesseract --version` and add --ocr. Only a visible figure image or question-image in main is captured. OCR runs locally and the extracted text joins the prompt.

### Mixed rehearsal using the four sample documents

Create a fresh Quiz Competition with the five questions in [examples/auto-answers.json](examples/auto-answers.json), three Select Answer and two Type Answer. Suggested options for the first three: Silverbrook/Tokyo/Oakvale; four hours/two hours/one hour; Orbit/Helix/Nova. The final two are typed. Run:

```powershell
.\.venv\Scripts\python.exe agent.py --code 12345678 --docs quiz_docs --auto --seconds 25 --answer-key examples/auto-answers.json --log mixed.jsonl
```

A question with relevant source passages goes to the separate RAG node. A clearly independent general-knowledge question without evidence can go to the general answer node if classified with high confidence. Ambiguity stays in docs mode; no evidence means abstain. The generated index exists in memory. To test strict docs-only mode omit `--auto`. To test strict general mode omit both flags. Use only a host-approved session.

## 5. Compare retrieval settings

```bash
python retrieval.py > offline.jsonl
python retrieval.py --live > live.jsonl
```

The second command makes real Groq calls spaced by 6.2 seconds. Allow about two minutes. It uses the same five cases with 12 and 32 words per chunk and k of 1 and 2. Inspect errors before comparing answer_accuracy. Errors count as misses. tokens_sent sums reported prompt tokens from successful responses. For another evaluation change CASES and the source directory in retrieval.py together. Use None for expected abstention.

## 6. Diagnose a run

* Logs append one JSON object per observed item. Check status first, then reason, attempts, elapsed_ms, model, tokens and any scores. An answer field may contain a rejected proposal.
* If join stalls, check the code, visible prompts and English Join button. If a question is missed, compare its rendered controls with OPTIONS, FIELD and READ in participant.py. Update those selectors and acknowledgement phrases against your own participant UI. Reads retry on timeout/page errors (default 3 × 30 seconds); a still-unresponsive session ends with an incomplete status. Override using --idle-seconds and --read-attempts. After clicking Join, the browser waits up to 60 seconds for the lobby or first quiz question. Change this with --join-wait-seconds (for example, 90); it is independent of --seconds, the per-question answer budget. Do not start the host countdown until your participant has joined. An ambiguous post-join screen is never resubmitted. Join attempts default to 3 and can be adjusted using --join-attempts.
* For unverified votes inspect the host results before taking another action. For rate_limit wait for quota reset. For AuthenticationError check the shell variable and key. For no_evidence review the matched vocabulary and threshold. Run the offline tests after changes.
