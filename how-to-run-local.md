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
python retrieval.py
```

Expect four tests, then two lines per rehearsal ending in `confirmed ok`. Remove --headless to watch. The fixture shows one choice and one text item and advances after each acknowledgement. Use the bundled sources and defaults for this demo. If a custom corpus causes abstention the fixture will wait for a vote. Stop with Ctrl+C.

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

## 4. Join an authorized session

Use a practice presentation with permission to send questions and, in docs mode, matching source excerpts to Groq. Replace 12345678 with the current participant code. Choose one command. Each can cast real votes.

```bash
python agent.py --code 12345678 --seconds 12 --log general.jsonl
python agent.py --code 12345678 --docs sources --chunk 12 --k 1 --log docs.jsonl
```

Start headed so you can complete any extra join prompts. Present one radio question and one text question. Compare the host's received votes with the log. Keep the same browser open until the end message appears or press Ctrl+C. To use your own material put UTF-8 .txt files directly in private/ and pass --docs private. The index rebuilds on launch. For image text install Tesseract with English data, verify `tesseract --version` and add --ocr. Only a visible figure image or question-image in main is captured. OCR runs locally and the extracted text joins the prompt.

## 5. Compare retrieval settings

```bash
python retrieval.py > offline.jsonl
python retrieval.py --live > live.jsonl
```

The second command makes real Groq calls spaced by 6.2 seconds. Allow about two minutes. It uses the same five cases with 12 and 32 words per chunk and k of 1 and 2. Inspect errors before comparing answer_accuracy. Errors count as misses. tokens_sent sums reported prompt tokens from successful responses. For another evaluation change CASES and the source directory in retrieval.py together. Use None for expected abstention.

## 6. Diagnose a run

* Logs append one JSON object per observed item. Check status first, then reason, attempts, elapsed_ms, model, tokens and any scores. An answer field may contain a rejected proposal.
* If join stalls, check the code, visible prompts and English Join button. If a question is missed, compare its rendered controls with OPTIONS, FIELD and READ in participant.py. Update those selectors and acknowledgement phrases against your own participant UI. The wait deliberately has no idle timeout.
* For unverified votes inspect the host results before taking another action. For rate_limit wait for quota reset. For AuthenticationError check the shell variable and key. For no_evidence review the matched vocabulary and threshold. Run the offline tests after changes.
