from time import perf_counter

import faiss
import numpy as np
from groq import APIError
from sklearn.feature_extraction.text import TfidfVectorizer

THRESHOLD = 0.24


class Index:
    def __init__(self, path, size):
        self.chunks = {}
        for file in sorted(path.glob("*.txt")):
            words = file.read_text(encoding="utf8").split()
            for pos in range(0, len(words), size):
                self.chunks[f"{file.name}#{pos}"] = " ".join(words[pos : pos + size])
        if not self.chunks:
            raise ValueError("Supply nonempty UTF-8 .txt files")
        self.keys = list(self.chunks)
        self.encoder = TfidfVectorizer(stop_words="english", dtype=np.float32)
        matrix = self.encoder.fit_transform(self.chunks.values())
        self.db = faiss.IndexFlatIP(matrix.shape[1])
        self.db.add(matrix.toarray())

    def search(self, q, k):
        scores, ids = self.db.search(
            self.encoder.transform([q]).toarray(), min(k, len(self.keys))
        )
        ranks = {self.keys[i]: float(score) for i, score in zip(ids[0], scores[0])}
        return {
            key: self.chunks[key] for key, v in ranks.items() if v >= THRESHOLD
        }, ranks


CASES = [
    ("Which port serves Aurora?", "North"),
    ("What is the Beacon password hint?", "Moon"),
    ("When does the harbor close?", "midnight"),
    ("What day does Aurora service operate?", "Tuesdays"),
    ("Who manages payroll?", None),
]
if __name__ == "__main__":
    import json
    import sys
    import time
    from pathlib import Path

    from agent import MODEL, ChatGroq, Response, guard, prompt

    live = "--live" in sys.argv
    if live:
        model = ChatGroq(
            model=MODEL, max_retries=0, timeout=8, temperature=0, max_tokens=768
        ).bind(
            **(
                {"reasoning_effort": "low", "include_reasoning": False}
                if MODEL.startswith("openai/gpt-oss")
                else {}
            ),
            response_format={"type": "json_object"},
        )
    for size in [12, 32]:
        idx = Index(Path("sources"), size)
        for k in [1, 2]:
            hits = correct = tokens = ms = errors = 0
            for q, gold in CASES:
                start = perf_counter()
                docs, _ = idx.search(q, k)
                ms += 1000 * (perf_counter() - start)
                hits += any(gold in d for d in docs.values()) if gold else not docs
                if not docs:
                    correct += gold is None
                    continue
                item = {"question": q, "labels": []}
                messages = prompt(item, docs)
                if not live:
                    tokens += sum((len(m) + 3) // 4 for _, m in messages)
                    continue
                try:
                    time.sleep(6.2)
                    result = model.invoke(messages)
                    tokens += result.usage_metadata["input_tokens"]
                    response = Response.model_validate_json(result.content)
                    value = (
                        response.text if guard(item, response, docs) == "ok" else None
                    )
                    correct += (value or "").casefold() == (gold or "").casefold()
                except (APIError, ValueError, TypeError, KeyError) as exc:
                    errors += 1
                    print(type(exc).__name__, file=sys.stderr)
            n = len(CASES)
            print(
                json.dumps(
                    dict(
                        words=size,
                        k=k,
                        evidence_accuracy=hits / n,
                        mean_ms=round(ms / n, 3),
                        answer_accuracy=correct / n if live else None,
                        errors=errors,
                        **{("tokens_sent" if live else "estimated_tokens"): tokens},
                    )
                )
            )
