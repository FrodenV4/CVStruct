"""Reading order for PDF lines and geometry-aligned OCR alternatives."""
import re
import subprocess
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parent / ".ocr"


def reading_order(rows, width):
    # Each row is (x0, y0, x1, y1, text). Require an actual vertical gutter
    # with substantial, vertically overlapping text on both sides.
    rows = sorted(rows, key=lambda r: (r[1], r[0]))
    if len(rows) < 8:
        return rows
    best = None
    for step in range(22, 79):
        x = width*step/100
        left = [r for r in rows if r[2] < x-width*.01]
        right = [r for r in rows if r[0] > x+width*.01]
        if min(len(left),len(right)) < 4:
            continue
        top = max(left[0][1],right[0][1])
        bottom = min(left[-1][3],right[-1][3])
        if bottom-top < (rows[-1][3]-rows[0][1])*.25:
            continue
        cross = [r for r in rows if r[2]>=x-width*.01 and r[0]<=x+width*.01]
        if any(top < (r[1]+r[3])/2 < bottom for r in cross):
            continue
        gap = min(r[0] for r in right)-max(r[2] for r in left)
        score = (len(left)+len(right), gap)
        if best is None or score>best[0]:
            best = score,left,right,cross,top
    if not best:
        return rows
    _,left,right,cross,top = best
    head = [r for r in cross if r[1]<=top]
    tail = [r for r in cross if r[1]>top]
    # Put the main heading before a narrow contact sidebar.
    def title_height(group):
        return max((r[3]-r[1] for r in group[:4] if len(r[4].split())>=2), default=0)
    if title_height(right) > title_height(left)*1.2:
        left,right = right,left
    return head+left+right+tail


def pdf_text(page):
    rows=[]
    for block in page.get_text("dict",flags=0)["blocks"]:
        for line in block.get("lines",[]):
            text="".join(s["text"] for s in line["spans"]).strip()
            if text:
                rows.append((*line["bbox"],text))
    return "\n".join(r[4] for r in reading_order(rows,page.rect.width))


def scan(png,lang):
    cmd=["tesseract","stdin","stdout","-l",lang,"--psm","3"]
    if (DATA/"ukr.traineddata").exists() and (DATA/"eng.traineddata").exists():
        cmd+=["--tessdata-dir",str(DATA)]
    proc=subprocess.run(cmd+["-c","tessedit_create_tsv=1"],input=png,capture_output=True,timeout=60)
    if proc.returncode or b"Failed loading language" in proc.stderr:
        raise ValueError("OCR: ukr + eng")
    groups={}
    for row in proc.stdout.decode().splitlines()[1:]:
        parts=row.split("\t",11)
        if len(parts)!=12 or parts[0]!="5" or not parts[11].strip():
            continue
        x,y,w,h=map(int,parts[6:10])
        groups.setdefault(tuple(parts[2:5]),[]).append((x,y,x+w,y+h,parts[11],float(parts[10])))
    return [(min(v[0] for v in vs),min(v[1] for v in vs),max(v[2] for v in vs),
             max(v[3] for v in vs)," ".join(v[4] for v in vs),mean(v[5] for v in vs))
            for vs in groups.values()]


def aligned(line,others):
    def overlap(other):
        w=max(0,min(line[2],other[2])-max(line[0],other[0]))
        h=max(0,min(line[3],other[3])-max(line[1],other[1]))
        return w*h/max(1,(max(line[2],other[2])-min(line[0],other[0]))*
                       (max(line[3],other[3])-min(line[1],other[1])))
    best=max(others,key=overlap,default=None)
    return best if best and overlap(best)>.58 else None


def recognize(pic, headings):
    png=pic.tobytes()
    mixed=scan(png,"ukr+eng")
    if not mixed:
        return ""
    uk,eng=scan(png,"ukr"),scan(png,"eng")
    rows=[]
    for r in mixed:
        u,e=aligned(r,uk),aligned(r,eng)
        s=r[4]
        latin=len(re.findall("[A-Za-z]",s))
        cyr=len(re.findall("[А-Яа-яІіЇїЄєҐґ]",s))
        if u and any(re.fullmatch(pattern,u[4],re.I) for pattern in headings.values()) and "@" not in s:
            s=u[4]
        elif e and latin>cyr*2 and e[5]>=r[5]-4 and ("@" not in s or "@" in e[4]):
            s=e[4]
        elif u and cyr>latin*3 and u[5]>r[5]+4 and "@" not in s:
            s=u[4]
        if u and cyr>=10 and len(s.split())==len(u[4].split()) and u[5]>80:
            # A digit mixed into a Latin-looking word can be a misread Cyrillic
            # letter. Keep acronyms, product names, levels (B2) and numbers.
            words=s.split()
            for i,(word,alt) in enumerate(zip(words,u[4].split())):
                if (re.fullmatch(r"[a-zA-Z0-9]+",word) and re.search(r"\d",word)
                        and re.search("[a-z]",word) and re.fullmatch("[а-яА-ЯІіЄєЇїҐґ]+",alt)
                        and (len(word)>=6 or alt.lower() in {"за","до","зі","на"})):
                    words[i]=alt
            s=" ".join(words)
        rows.append((*r[:4],s))
    return "\n".join(r[4] for r in reading_order(rows,pic.width))


