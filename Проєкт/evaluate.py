"""Four-way comparison. Same input, scoring, normalisation and failure policy."""
import json
import time
import csv
from pathlib import Path
from parser_cv import parse, MODEL, ROOT

MODES=("rules","simple","llm","hybrid")
RESULTS=ROOT/"results"


def evaluate(samples, name):
    rows=[]
    RESULTS.mkdir(exist_ok=True)
    for i,(text,gold) in enumerate(samples):
        expected={(k,v.lower()) for k,vs in gold.items() for v in vs}
        for mode in MODES[i%4:]+MODES[:i%4]:
            start=time.monotonic()
            try:
                result=parse(text,mode)
                if result["warnings"] or result["mode"]!=mode:
                    raise ValueError("Incomplete inference")
                fields=result["fields"]
                warnings=[]
            except ValueError as exc:
                fields={k:[] for k in gold}
                warnings=[str(exc)]
            seconds=round(time.monotonic()-start,4)
            found={(k,v["value"].lower()) for k in gold for v in fields[k]}
            rows.append(dict(sample=i+1,mode=mode,warnings=warnings,text=text,gold=gold,
                             fields=fields,tp=len(found&expected),fp=len(found-expected),
                             fn=len(expected-found),seconds=seconds))
            print(name,i+1,mode,seconds,warnings,flush=True)
    summary=[]
    for mode in MODES:
        group=[r for r in rows if r["mode"]==mode]
        t,p,n,s=[sum(r[k] for r in group) for k in ("tp","fp","fn","seconds")]
        summary.append([mode,t,p,n,round(t/max(1,t+p),3),round(t/max(1,t+n),3),
                        round(2*t/max(1,2*t+p+n),3),round(s/len(group),3)])
    print(summary,flush=True)
    data=dict(count=len(rows)//4,model=MODEL,summary=summary,rows=rows)
    with (RESULTS/(name+".csv")).open("w",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["method","TP","FP","FN","precision","recall","micro_F1","seconds"])
        writer.writerows(summary)
    path=ROOT/"static"/(name+".json")
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    temp.replace(path)
    return data


if __name__=="__main__":
    import sys
    from benchmark import fixtures
    group=sys.argv[1] if len(sys.argv)>1 else "all"
    if group in ("all","development"):
        evaluate(fixtures(),"development")
    if group in ("all","control"):
        profiles=json.loads((ROOT/"control.json").read_text(encoding="utf8"))
        evaluate(((p["text"],p["gold"]) for p in profiles),"control")
    if group in ("all","documents"):
        from documents_cv import documents
        evaluate(documents(),"documents")

