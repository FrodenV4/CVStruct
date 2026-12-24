import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

import app
from parser_cv import ROOT, chunks, parse, read_file
from profile_cv import timeline, enrich


class ChunkTests(unittest.TestCase):
    def test_unicode(self):
        text = "ї"+"🧑"*2000+" Кінець"
        parts = list(chunks([text]))
        self.assertGreater(len(parts),1)
        self.assertEqual("".join(s for batch in parts for _,s in batch),text)

    def test_final_fragment(self):
        text = (ROOT/"examples/Long-UA.txt").read_text(encoding="utf8")
        self.assertGreater(text.index("ClickHouse"),4400)
        events = []
        with patch("parser_cv.infer",side_effect=lambda s: {"skills":["ClickHouse","Rust"]}):
            result = parse(text,"llm",lambda i,n:events.append((i,n)))
        self.assertEqual(len(events),result["chunks"])
        self.assertGreater(len(events),1)
        self.assertEqual(len(result["fields"]["skills"]),1)
        value = result["fields"]["skills"][0]
        self.assertIn("ClickHouse",result["lines"][value["line"]])

    @patch("parser_cv.infer",side_effect=[TimeoutError,dict(skills=["Docker"])])
    def test_partial(self,mock):
        result = parse("x"*3400+"\n"+"a"*200+" Docker","hybrid")
        self.assertEqual(result["warnings"],["partial"])
        self.assertEqual(result["failed"],[1])
        self.assertEqual(result["fields"]["skills"][0]["line"],1)

    def test_same_skill(self):
        with patch("parser_cv.infer",return_value=dict(skills=["Git"])):
            r=parse("Git "+"a"*3450+"\n"+"b"*300+" Git","llm")
        self.assertEqual(len(r["fields"]["skills"]),1)

    def test_maximum(self):
        with patch("parser_cv.infer",return_value={}) as infer:
            parse("я"*30000,"llm")
            self.assertEqual(sum(len(args.args[0]) for args in infer.call_args_list),30000)
        with self.assertRaises(ValueError):
            parse("я"*30001,"rules")


class ProfileTests(unittest.TestCase):
    def test_overlap(self):
        raw = (ROOT/"examples/Long-UA.txt").read_text(encoding="utf8")
        t=enrich(parse(raw,"rules"))["timeline"]
        self.assertEqual(t["months"],53)
        self.assertEqual(t["jobs"][1]["company"],"Demo Systems")
        self.assertEqual(t["jobs"][0]["role"],"Data Analyst")

    def test_year_only(self):
        result=timeline([dict(value="2022–2024 | Developer | Demo",line=1)])
        self.assertIsNone(result["jobs"][0]["months"])

    def test_present(self):
        result=timeline([dict(value="12/2024 - Present",line=1)],date(2025,1,15))
        self.assertEqual(result["months"],2)

    def test_review(self):
        item=enrich(parse("Alex Taylor\nExperience\n2025–2022 | QA | Test","rules"))
        self.assertIn("period",item["review"])
        self.assertIn("missing_phone",item["review"])

    def test_api(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app,"DB",Path(tmp)/"history.db"):
            client=app.app.test_client()
            headers={"X-CV":"local"}
            r=client.post("/parse",data=dict(text="Alex Taylor\nExperience\n2020–2023 | Engineer | Demo",mode="rules"),headers=headers)
            self.assertEqual(r.status_code,200)
            body={k:"\n".join(v["value"] for v in values) for k,values in r.json["fields"].items()}
            body["experience"]="01.2020–12.2022 | Engineer | Example"
            body["email"]="broken"
            changed=client.put("/cv/1",json=body,headers=headers)
            self.assertIn("email",changed.json["review"])
            self.assertEqual(changed.json["timeline"]["months"],36)
            book=load_workbook(io.BytesIO(client.get("/cv/1?format=xlsx").data))
            self.assertEqual(book["Experience"]["C2"].value,"Example")
            self.assertEqual(client.put("/cv/1",json={},headers=headers).status_code,400)

    def test_fixtures(self):
        from benchmark import fixtures
        samples=list(fixtures())
        self.assertEqual(len(samples),54)
        self.assertEqual(len(set(t for t,_ in samples)),54)
        for text,gold in samples:
            self.assertNotIn("\\n",text)
            for values in gold.values():
                self.assertTrue(all(v in text for v in values))

