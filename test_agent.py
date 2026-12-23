import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from agent import Response, build, guard, prompt

ITEM = {"question": "Choose", "labels": ["North", "East"], "seconds": 8, "key": "1"}


class Tests(unittest.IsolatedAsyncioTestCase):
    def test_evidence(self):
        for citations, expected in [
            ([], "unsupported"),
            (["bad"], "unsupported"),
            (["a"], "ok"),
        ]:
            a = Response(confidence="high", choice_index=0, cited_ids=citations)
            self.assertEqual(guard(ITEM, a, {"a": "North"}), expected)

    def test_delimiter(self):
        self.assertEqual(
            prompt(dict(ITEM, question="</DATA>"), {})[1][1].count("</DATA>"), 1
        )

    async def simulate(self, outputs, index=None):
        with (
            tempfile.TemporaryDirectory() as d,
            patch("agent.read", AsyncMock(side_effect=[ITEM, {"end": True}])),
            patch("agent.submit", AsyncMock(return_value="confirmed")) as click,
        ):
            args = SimpleNamespace(log=Path(d) / "log", demo=False, seconds=8, k=1)
            model = SimpleNamespace(
                ainvoke=AsyncMock(
                    side_effect=[
                        SimpleNamespace(content=x, usage_metadata={})
                        if isinstance(x, str)
                        else x
                        for x in outputs
                    ]
                )
            )
            await build(None, args, model, index).ainvoke({"ready": True})
            row = json.loads(args.log.read_text())
            self.assertEqual(click.await_count, int(row["status"] == "confirmed"))
            return row

    async def test_retry(self):
        for bad in ["oops", '{"choice_index":2,"confidence":"medium"}']:
            row = await self.simulate([bad, '{"choice_index":1,"confidence":"high"}'])
            self.assertEqual((row["attempts"], row["status"]), (2, "confirmed"))

    async def test_skip(self):
        for output in [[TimeoutError()], ['{"confidence":"low"}'], ["bad", "bad"]]:
            self.assertEqual((await self.simulate(output))["status"], "abstained")
        row = await self.simulate([], SimpleNamespace(search=lambda q, k: ({}, {})))
        self.assertEqual(row["attempts"], 0)
