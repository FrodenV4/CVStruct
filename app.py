import io
import json
import sqlite3
import urllib.request
import webbrowser
from contextlib import closing
from datetime import datetime
from threading import Timer

from flask import Flask, request, abort, send_file
from waitress import serve
from parser_cv import ROOT, MODEL, API, FIELDS, parse, read_file

from profile_cv import enrich

PROGRESS = {}
app = Flask(__name__)
app.json.sort_keys = False
app.config.update(MAX_CONTENT_LENGTH=12*1024*1024, TRUSTED_HOSTS=["127.0.0.1","localhost"])
DB = ROOT / "history.sqlite3"


def run(sql, args=()):
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS cv (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT)")
        cursor = db.execute(sql, args)
        return cursor.fetchall() if cursor.description else cursor.lastrowid


@app.before_request
def local():
    if request.method != "GET" and request.headers.get("X-CV") != "local":
        abort(403)


@app.after_request
def headers(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/status")
def status():
    try:
        with urllib.request.urlopen(API+"tags", timeout=3) as res:
            ready = MODEL in [m["name"] for m in json.load(res)["models"]]
    except OSError:
        ready = False
    return dict(ready=ready, model=MODEL)


@app.get("/progress/<token>")
def progress(token):
    return PROGRESS.get(token, {})


@app.post("/parse")
def extract():
    token = request.headers.get("X-Job","")[:64]
    def update(index,total):
        if token:
            PROGRESS[token] = dict(index=index,total=total)
    file = request.files.get("file")
    try:
        if file:
            text, ocr = read_file(file.filename, file.read())
            label = file.filename
        else:
            text, ocr = request.form.get("text", ""), 0
            label = "CV.txt"
        result = enrich(parse(text, request.form.get("mode"),update))
    except ValueError as error:
        if isinstance(error.__context__,json.JSONDecodeError):
            return dict(error="invalid_model_json"),422
        return dict(error=str(error)[:120]), 422
    except Exception:
        return dict(error="PDF / DOCX / OCR"), 422
    finally:
        PROGRESS.pop(token,None)
    result.update(file=label, ocr=ocr, date=datetime.now().strftime("%d.%m.%Y %H:%M"))
    result["id"] = run("INSERT INTO cv(body) VALUES (?)", (json.dumps(result, ensure_ascii=False),))
    return result


@app.get("/history")
def history():
    return [dict(id=i, **enrich(json.loads(s))) for i,s in run("SELECT * FROM cv ORDER BY id DESC")]


@app.route("/cv/<int:i>", methods=["DELETE","PUT","GET"])
def record(i):
    rows = run("SELECT body FROM cv WHERE id=?", (i,))
    if not rows:
        abort(404)
    item = enrich(json.loads(rows[0][0]))
    if request.method == "DELETE":
        run("DELETE FROM cv WHERE id=?", (i,))
        return {}
    if request.method == "PUT":
        if not isinstance(request.json,dict) or not all(isinstance(request.json.get(k),str) for k in FIELDS):
            return dict(error="Invalid fields"),400
        for k in FIELDS:
            values = request.json[k].splitlines()
            old = {v["value"]: v for v in item["fields"][k]}
            item["fields"][k] = [old.get(v,dict(value=v,source="manual",line=None))
                                 for v in map(str.strip,values) if v]
        enrich(item)
        run("UPDATE cv SET body=? WHERE id=?", (json.dumps(item, ensure_ascii=False), i))
        return dict(id=i, **item)
    if request.args.get("format") == "xlsx":
        from openpyxl import Workbook
        book = Workbook()
        sheet = book.active
        sheet.append(["Field","Value","Method","Line","Original"])
        for k, values in item["fields"].items():
            for v in values:
                sheet.append([k,v["value"],v["source"],None if v["line"] is None else v["line"]+1,v.get("raw",v["value"])])
                sheet.cell(sheet.max_row,2).data_type = "s"
                sheet.cell(sheet.max_row,5).data_type = "s"
        for col, width in zip("ABCDE",[20,72,16,10,60]):
            sheet.column_dimensions[col].width = width
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        work = book.create_sheet("Experience")
        work.append(["Period","Role","Company","Months","Details"])
        for job in item["timeline"]["jobs"]:
            work.append([job["period"],job["role"],job["company"],job["months"],"\n".join(job["details"])])
            for cell in work[work.max_row]:
                if cell.data_type == "f":
                    cell.data_type = "s"
        for col, width in zip("ABCDE",[26,32,32,14,70]):
            work.column_dimensions[col].width=width
        stream = io.BytesIO()
        book.save(stream)
        stream.seek(0)
        return send_file(stream, download_name=f"CV-{i}.xlsx", as_attachment=True)
    return item


if __name__ == "__main__":
    Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:8741")).start()
    serve(app, host="127.0.0.1", port=8741)


