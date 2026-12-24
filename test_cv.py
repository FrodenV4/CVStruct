import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
import app
from parser_cv import parse, read_file, ROOT


class Tests(unittest.TestCase):
    def test_formats(self):
        for filename, name in [("Olena.pdf", "Олена Коваль"),("Alex.docx","Alex Taylor"),("Olena.txt","Олена Коваль")]:
            text, count = read_file(filename, (ROOT/"examples"/filename).read_bytes())
            fields = parse(text, "rules")["fields"]
            self.assertEqual(fields["name"][0]["value"],name)
            self.assertEqual(count,0)
            self.assertTrue(fields["email"])

    def test_bad_file(self):
        with self.assertRaises(ValueError):
            read_file("cv.exe", b"")

    @patch("parser_cv.infer",return_value={"skills":["Java","JavaScript","Rust"]})
    def test_source(self, mock):
        self.assertEqual(parse("JavaScript","llm")["fields"]["skills"],
                         [dict(value="JavaScript",line=0,source="llm")])

    @patch("parser_cv.infer",side_effect=TimeoutError)
    def test_fallback(self, mock):
        self.assertEqual(parse("Alex Taylor","hybrid")["warnings"],["offline"])
        with self.assertRaises(ValueError):
            parse("Alex Taylor","llm")

    @patch("parser_cv.infer",return_value={"certificates":["BookFlow"]})
    def test_section(self,mock):
        self.assertFalse(parse("Проєкти\nBookFlow","hybrid")["fields"]["certificates"])

    def test_history(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app,"DB",Path(tmp)/"test.db"):
            client = app.app.test_client()
            headers = {"X-CV":"local"}
            response = client.post("/parse",data=dict(text="Alex Taylor",mode="rules"),headers=headers)
            self.assertEqual(response.status_code,200)
            self.assertEqual(len(client.get("/history").json),1)
            self.assertEqual(client.delete("/cv/1").status_code,403)
            self.assertEqual(client.delete("/cv/1",headers=headers).status_code,200)
            self.assertEqual(client.get("/history").json,[])


if __name__ == "__main__":
    unittest.main()
