import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from playwright.async_api import Error
from agent import build, check_groq, correctness, load_answer_key, write_summary, parse_response, guard
from rehearsal import DEMO_ANSWER_KEY
from participant import JoinError, join, CODE, NICKNAME
from retrieval import Index

def items():
    choices = [["North","East"], ["Mondays","Tuesdays","Fridays"], ["North","West","East"], [], []]
    return [dict(question=q, labels=labels, seconds=12, key=str(i), index=f"Question {i} of 5")
            for i, (q, labels) in enumerate(zip(DEMO_ANSWER_KEY, choices), 1)]

class LiveReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def test_five_questions_both_modes_and_summary(self):
        for index in [None, Index(Path("sources"), 12)]:
            with self.subTest(mode="docs" if index else "general"), tempfile.TemporaryDirectory() as d:
                args = SimpleNamespace(demo=True, seconds=12, k=1, log=Path(d)/"run.jsonl",
                                       run_id="test-id", docs=Path("sources") if index else None)
                records=[]
                with patch("agent.read", AsyncMock(side_effect=items()+[{"end":True}])), \
                     patch("agent.submit", AsyncMock(return_value="confirmed")) as vote:
                    result = await build(None,args,None,index,records).ainvoke({"ready":True}, config={"recursion_limit":200})
                self.assertTrue(result["end"])
                self.assertEqual(vote.await_count,5)
                self.assertEqual([row["item_number"] for row in records],list(range(1,6)))
                self.assertEqual(sum(row["correct"] for row in records),5)
                self.assertEqual([row["kind"] for row in records],["choice"]*3+["text"]*2)
                self.assertTrue(all(row["answer"]["cited_ids"] for row in records) if index else True)
                write_summary(args, records, "session_ended")
                summary=json.loads(args.log.read_text().splitlines()[-1])
                self.assertEqual((summary["items"],summary["correct"],summary["accuracy"]),(5,5,1.0))

    async def test_read_recovery_and_idle_summary(self):
        with tempfile.TemporaryDirectory() as d:
            args=SimpleNamespace(demo=True,seconds=12,k=1,log=Path(d)/"run.jsonl",read_attempts=2)
            with patch("agent.read",AsyncMock(side_effect=[Error("slow"),items()[0],Error("idle"),Error("idle")])), \
                 patch("agent.submit",AsyncMock(return_value="confirmed")) as vote:
                outcome=await build(None,args,None,None).ainvoke({"ready":True})
            self.assertEqual(vote.await_count,1)
            self.assertEqual(outcome["end_reason"],"idle_or_page_error")

    def test_correctness_unknown_without_confirmed_vote(self):
        item=items()[0]
        for status in ["unverified","abstained","stale"]:
            self.assertIsNone(correctness(item,"North",status,DEMO_ANSWER_KEY))
        self.assertIsNone(correctness(item,"North","confirmed",{}))
        self.assertFalse(correctness(item,"East","confirmed",DEMO_ANSWER_KEY))
        self.assertTrue(correctness(item,"north","confirmed",DEMO_ANSWER_KEY))

    def test_host_answer_key_schema(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"answers.json"
            path.write_text('{"Q":["A","B"]}')
            self.assertEqual(load_answer_key(path),{"Q":["A","B"]})
            path.write_text('{"Q":"A"}')
            with self.assertRaises(ValueError):
                load_answer_key(path)

    async def test_actual_groq_text_alias_preflight(self):
        model=SimpleNamespace(ainvoke=AsyncMock(return_value=SimpleNamespace(
            content='{"confidence":"high","answer":"4"}',usage_metadata={"input_tokens":8})))
        await check_groq(model)

    def test_answer_alias_preserves_strict_guard(self):
        typed={"question":"Q","labels":[]}
        a=parse_response(typed,'{"confidence":"high","answer":"4"}')
        self.assertEqual(a.text,"4")
        self.assertEqual(guard(typed,a,{"src":"The answer is 4."}),"unsupported")
        a=parse_response(typed,'{"confidence":"high","answer":"4","cited_ids":["src"]}')
        self.assertEqual(guard(typed,a,{"src":"The answer is 4."}),"ok")
        with self.assertRaises(ValueError):
            parse_response({"question":"Q","labels":["4","5"]},'{"confidence":"high","answer":"4"}')
        with self.assertRaises(ValueError):
            parse_response(typed,'{"confidence":"high","answer":"4","text":"5"}')
        with self.assertRaises(ValueError):
            parse_response(typed,'{"confidence":"high","answer":4}')

    async def test_groq_preflight_uses_synthetic_question(self):
        model=SimpleNamespace(ainvoke=AsyncMock(return_value=SimpleNamespace(
            content='{"confidence":"high","text":"4"}',usage_metadata={"input_tokens":14})))
        await check_groq(model)
        self.assertIn("2 + 2", str(model.ainvoke.call_args))
        model.ainvoke.return_value.content='{"confidence":"high","text":"5"}'
        with self.assertRaises(SystemExit):
            await check_groq(model)

class FakePage:
    """A scripted participant UI, no network; test join state decisions."""
    def __init__(self, states):
        self.states=iter(states)
        self.goto=AsyncMock()
        self.set_content=AsyncMock()
        self.field=Mock()
        self.field.count=AsyncMock(return_value=1)
        self.field.first=self.field
        self.field.filter.return_value=self.field
        self.field.wait_for=AsyncMock()
        self.field.fill=AsyncMock()
        self.button=Mock()
        self.button.count=AsyncMock(return_value=1)
        self.button.filter.return_value=self.button
        self.button.first=self.button
        self.button.click=AsyncMock()
        self.cookie=Mock()
        self.cookie.count=AsyncMock(return_value=0)
        self.cookie.filter.return_value=self.cookie

    def locator(self,selector):
        return self.field

    def get_by_role(self,role,name):
        return self.cookie if "reject all" in name.pattern else self.button

    async def evaluate(self,script,arg):
        if "code" in arg and "nick" in arg:
            return next(self.states)
        return False

class JoinTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejected_join_retries_same_code(self):
        page=FakePage(["code","rejected","code","joined"])
        with patch("participant.asyncio.sleep",AsyncMock()):
            await join(page,"12345678",fixture="fixture",attempts=2,timeout_ms=250,join_wait_ms=250)
        self.assertEqual(page.button.click.await_count,2)
        self.assertEqual(page.field.fill.await_count,2)
        self.assertTrue(all(x.args[0]=="12345678" for x in page.field.fill.await_args_list))

    async def test_unknown_post_join_is_not_retried(self):
        page=FakePage(["code","unknown"])
        with patch("participant.asyncio.sleep",AsyncMock()), self.assertRaises(JoinError):
            await join(page,"12345678",fixture="fixture",attempts=3,timeout_ms=250,join_wait_ms=250)
        self.assertEqual(page.button.click.await_count,1)

    async def test_slow_post_join_recovers_after_old_timeout(self):
        page=FakePage(["code"] + ["unknown"] * 48 + ["joined"])
        with patch("participant.asyncio.sleep", AsyncMock()) as sleep:
            await join(page, "12345678", fixture="fixture")
        self.assertEqual(page.button.click.await_count, 1)
        self.assertEqual(sleep.await_count, 48)

    async def test_unknown_waits_full_minute_without_resubmitting(self):
        page=FakePage(["code"] + ["unknown"] * 240)
        with patch("participant.asyncio.sleep", AsyncMock()) as sleep:
            with self.assertRaisesRegex(JoinError, "After 60 seconds"):
                await join(page, "12345678", fixture="fixture")
        self.assertEqual(page.button.click.await_count, 1)
        self.assertEqual(sleep.await_count, 240)
        self.assertEqual(sum(c.args[0] for c in sleep.await_args_list), 60)

    async def test_unknown_then_code_form_does_not_resubmit(self):
        page=FakePage(["code", "unknown", "code"])
        with patch("participant.asyncio.sleep", AsyncMock()):
            with self.assertRaises(JoinError):
                await join(page, "12345678", fixture="fixture", join_wait_ms=500)
        self.assertEqual(page.button.click.await_count, 1)

    async def test_nickname_filled_only_once(self):
        page=FakePage(["code","nickname","nickname","joined"])
        with patch("participant.asyncio.sleep",AsyncMock()):
            await join(page,"12345678",fixture="fixture",timeout_ms=750,join_wait_ms=750)
        self.assertEqual(page.button.click.await_count,2)
        self.assertEqual([c.args[0] for c in page.field.fill.await_args_list],["12345678","Hackathon Agent"])

if __name__ == "__main__":
    unittest.main()
