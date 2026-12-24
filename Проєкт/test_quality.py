import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
import app
from parser_cv import ROOT, parse, read_file, infer
from layout_cv import reading_order
from normalize_cv import normalize
from benchmark import fixtures
from evaluate import MODES


class QualityTests(unittest.TestCase):
    def test_separate_columns(self):
        name="02_Maya.pdf"
        text,n=read_file(name,(ROOT/"examples"/name).read_bytes())
        self.assertEqual(n,0)
        self.assertIn("Figma\nPrototyping\nUser research\nDesign systems\nAccessibility",text)
        self.assertTrue(text.startswith("Maya Chen\nProduct Designer"))
        self.assertNotIn("Figma Frame Club",text)

    def test_columns_reversed(self):
        left=[(8,i*25,150,i*25+16,"Main text") for i in range(6)]
        right=[(180,i*25,235,i*25+12,"Tags") for i in range(6)]
        self.assertEqual(reading_order(right+left,255),left+right)

    def test_role_on_previous_line(self):
        from profile_cv import timeline
        rows=[dict(value=v,line=i) for i,v in enumerate(["UX Designer","Sample Studio / 2020 – 2023"])]
        job=timeline(rows)["jobs"][0]
        self.assertEqual((job["role"],job["company"]),("UX Designer","Sample Studio"))

    def test_single_column(self):
        rows=[(10,i*20,290,i*20+12,str(i)) for i in range(12)]
        self.assertEqual(reading_order(rows[::-1],300),rows)

    @unittest.skipUnless(shutil.which("tesseract") and (ROOT/".ocr"/"ukr.traineddata").exists(),"OCR not installed")
    def test_actual_ocr(self):
        for file,person,skill in [("03_Iryna.png","Ірина Бондар","Canva"),("Scan.png","Олена Коваль","FastAPI")]:
            text,n=read_file(file,(ROOT/"examples"/file).read_bytes())
            self.assertEqual(n,1)
            self.assertIn(person,text)
            self.assertIn("\nМови\n",text)
            self.assertIn(skill,text)
            self.assertIn("@example.org",text)

    def test_country(self):
        self.assertEqual(normalize("location","Місто: м. Київ, Україна"),"Київ")
        self.assertEqual(normalize("location","Bristol, UK"),"Bristol")
        self.assertEqual(normalize("location","New York, NY"),"New York, NY")

    def test_contact(self):
        self.assertEqual(normalize("email","Me.Name+tag@EXAMPLE.ORG"),"Me.Name+tag@example.org")
        self.assertEqual(normalize("phone","+1 (202) 555-0199"),"+12025550199")
        self.assertEqual(normalize("phone","050 444 44 44"),"0504444444")

    def test_raw(self):
        fields=parse("Jane Lee\nPhone: +1 202 555 0154\nLocation: Bath, UK","rules")["fields"]
        self.assertEqual(fields["phone"][0]["raw"],"+1 202 555 0154")
        self.assertEqual(fields["location"][0]["raw"],"Bath, UK")
        self.assertEqual(fields["location"][0]["value"],"Bath")

    @patch("parser_cv.urllib.request.urlopen")
    def test_prompts(self,request):
        for simple in (True,False):
            obj={"message":{"content":'{"name":"Jean Brown"}'}}
            request.return_value=io.BytesIO(json.dumps(obj).encode())
            self.assertEqual(infer("Jean Brown",simple)["name"],"Jean Brown")
            payload=json.loads(request.call_args.args[0].data)
            self.assertEqual(len(payload["messages"]),1 if simple else 2)
            self.assertEqual("format" in payload,not simple)

    @patch("parser_cv.infer",return_value={"name":"Jane Lee","skills":["Rust","Git"]})
    def test_simple_no_rules(self,mock):
        item=parse("Jane Lee\njane@example.net\nGit","simple")
        self.assertEqual(item["fields"]["email"],[])
        self.assertEqual([v["value"] for v in item["fields"]["skills"]],["Git"])
        self.assertTrue(mock.call_args.kwargs["simple"])

    @patch("parser_cv.infer",side_effect=ValueError("invalid"))
    def test_simple_invalid(self,mock):
        with self.assertRaises(ValueError):
            parse("Test","simple")

    def test_holdout(self):
        data=json.loads((ROOT/"control.json").read_text(encoding="utf8"))
        self.assertEqual(len({r["text"] for r in data}),20)
        train=set(t for t,g in fixtures())
        for r in data:
            self.assertNotIn(r["text"],train)
            for vs in r["gold"].values():
                self.assertTrue(all(v in r["text"] for v in vs))

    def test_evidence_export(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(app,"DB",Path(folder)/"demo.db"):
            c=app.app.test_client()
            r=c.post("/parse",data={"text":"Ann West\nCity: Leeds, UK","mode":"rules"},headers={"X-CV":"local"})
            self.assertEqual(r.status_code,200)
            book=load_workbook(io.BytesIO(c.get("/cv/1?format=xlsx").data))
            self.assertIn(("location","Leeds","rules",2,"Leeds, UK"),list(book.active.values))

    def test_saved_scores(self):
        for dataset,count in [("control",20),("development",54),("documents",3)]:
            path=ROOT/"static"/(dataset+".json")
            if not path.exists():
                self.skipTest("Run evaluate.py first")
            report=json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(len(report["rows"]),4*count)
            for n in range(1,count+1):
                group=[r for r in report["rows"] if r["sample"]==n]
                self.assertEqual(set(r["mode"] for r in group),set(MODES))
                self.assertEqual(len(set(r["text"] for r in group)),1)
                for r in group:
                    self.assertEqual(r["gold"],group[0]["gold"])
                    truth={(k,x.lower()) for k,vs in r["gold"].items() for x in vs}
                    found={(k,v["value"].lower()) for k in r["gold"] for v in r["fields"][k]}
                    self.assertEqual((r["tp"],r["fp"],r["fn"]),(len(found&truth),len(found-truth),len(truth-found)))
            for mode,t,p,n,precision,recall,f1,_ in report["summary"]:
                self.assertEqual([t,p,n],[sum(r[k] for r in report["rows"] if r["mode"]==mode) for k in ("tp","fp","fn")])
                self.assertEqual(f1,round(2*t/(2*t+p+n),3))

