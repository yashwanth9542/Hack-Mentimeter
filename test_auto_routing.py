import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from agent import build
from rehearsal import AUTO_DEMO_ANSWER_KEY
from retrieval import Index

def item(q,i,labels=None):
    return dict(question=q,labels=labels or [],seconds=12,key=str(i),index=str(i))

def reply(data):
    return SimpleNamespace(content=json.dumps(data),usage_metadata={"input_tokens":11})

class AutoRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def test_live_model_path_routes_and_abstains(self):
        idx=Index(Path("quiz_docs"),12)
        questions=[
            item("In which city is Aurora Labs headquartered?",1,["Silverbrook","Tokyo","Oakvale"]),
            item("What is 12 × 8?",2),
            item("According to the source document, which executive approves payroll?",3),
            item("Who manages payroll?",4),
            item("Who is the CEO of Aurora Labs?",5),
        ]
        hints=idx.search(questions[0]["question"],1)[0]
        model=SimpleNamespace(ainvoke=AsyncMock(side_effect=[
            reply(dict(confidence="high",choice_index=0,cited_ids=list(hints))),
            reply(dict(mode="general",confidence="high")),
            reply(dict(confidence="high",text="96")),
            reply(dict(mode="uncertain",confidence="low")),
            # The CEO query matches the corpus topic but does not have the fact.
            # An unsupported confident answer must not trigger general fallback.
            reply(dict(confidence="high",text="Alice",cited_ids=list(idx.search(questions[4]["question"],1)[0]))),
        ]))
        records=[]
        with tempfile.TemporaryDirectory() as d, patch("agent.read",AsyncMock(side_effect=questions+[{"end":True}])), patch("agent.submit",AsyncMock(return_value="confirmed")) as click:
            args=SimpleNamespace(demo=False,auto=True,seconds=12,k=1,log=Path(d)/"log.jsonl",
                                 answer_key=AUTO_DEMO_ANSWER_KEY)
            await build(None,args,model,idx,records).ainvoke({"ready":True},config={"recursion_limit":200})
            self.assertEqual(click.await_count,2)
            self.assertEqual(model.ainvoke.await_count,5)
        self.assertEqual([r["selected_mode"] for r in records],["docs","general","docs","docs","docs"])
        self.assertEqual([r["status"] for r in records],["confirmed","confirmed","abstained","abstained","abstained"])
        self.assertEqual(records[1]["routing_reason"],"classifier_general_high")
        self.assertEqual(records[1]["tokens"],22)
        self.assertEqual(records[4]["reason"],"unsupported")
        self.assertFalse(any("Alice" in str(c.args) for c in click.await_args_list))

    async def test_full_mixed_scripted_rehearsal(self):
        idx=Index(Path("quiz_docs"),12)
        labels=[["Silverbrook","Tokyo","Oakvale"],["four hours","two hours","one hour"],["Orbit","Helix","Nova"],[],[]]
        questions=[item(q,i,c) for i,(q,c) in enumerate(zip(AUTO_DEMO_ANSWER_KEY,labels),1)]
        rows=[]
        with tempfile.TemporaryDirectory() as d, patch("agent.read", AsyncMock(side_effect=questions+[{"end":True}])), patch("agent.submit",AsyncMock(return_value="confirmed")):
            args=SimpleNamespace(demo=True,auto=True,seconds=12,k=1,log=Path(d)/"log.jsonl")
            await build(None,args,None,idx,rows).ainvoke({"ready":True},config={"recursion_limit":200})
        self.assertEqual([r["selected_mode"] for r in rows],["docs","docs","docs","general","general"])
        self.assertTrue(all(r["correct"] for r in rows))

if __name__=="__main__":
    unittest.main()
