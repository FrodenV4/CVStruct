"""Derive a work timeline and review flags from the saved fields."""
import re
from datetime import date

YEAR = r"(?:19|20)\d{2}"
STAMP = rf"(?:(?:0?[1-9]|1[0-2])[./])?{YEAR}"
NOW = r"present|current|now|дотепер|теперішній час|нині|по сьогодні|зараз"
PERIOD = re.compile(rf"(?<!\d)({STAMP})\s*(?:–|—|-|to|до)\s*({STAMP}|{NOW})(?!\d)", re.I)
TITLE = re.compile(r"developer|engineer|analyst|designer|manager|lead|intern|architect|розроб|аналітик|дизайн|інженер|керівник|менеджер|стажер",re.I)


def month_index(stamp, today):
    if re.fullmatch(NOW,stamp,re.I):
        return today.year*12 + today.month-1
    parts = re.split(r"[./]",stamp)
    if len(parts)==2:
        return int(parts[1])*12 + int(parts[0])-1
    return None


def timeline(values, today=None):
    today = today or date.today()
    jobs, months = [], set()
    pending = ""
    for index,row in enumerate(values):
        value = row["value"]
        m = PERIOD.search(value)
        if not m:
            if (index+1<len(values) and PERIOD.search(values[index+1]["value"])
                    and TITLE.search(value) and len(value.split())<=6 and not value.endswith(".")):
                pending=value
            elif jobs:
                jobs[-1]["details"].append(value)
            continue
        parts = [p.strip(" ,/|–—-") for p in re.split(r"\s*[|•]\s*|\s+(?:at|@|—|–|-)\s+",value[:m.start()]+" | "+value[m.end():])]
        parts = [p for p in parts if p]
        if pending and len(parts)<=1:
            parts.insert(0,pending)
        pending=""
        role = next((p for p in parts if TITLE.search(p)), "")
        company = ""
        if len(parts)>=2:
            role = role or parts[0]
            company = next((p for p in parts if p != role),"")
        start,end = [month_index(v,today) for v in m.groups()]
        length = None
        invalid = False
        if start is not None and end is not None:
            invalid = end < start
            if not invalid:
                length = end-start+1
                months.update(range(start,end+1))
        elif re.search(YEAR,m[2]):
            invalid = int(m[1][-4:]) > int(m[2][-4:])
        jobs.append(dict(period=m[0],role=role,company=company,line=row["line"],
                         details=[p for p in parts if p not in (role,company)],
                         months=length,invalid=invalid))
    return dict(jobs=jobs, months=len(months), as_of=today.isoformat())


def enrich(item):
    fields=item["fields"]
    item["timeline"]=timeline(fields["experience"])
    flags=[]
    for key in ("name","email","phone","role"):
        if not fields[key]:
            flags.append("missing_"+key)
    if any(not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",v["value"]) for v in fields["email"]):
        flags.append("email")
    if any(not 10<=len(re.sub(r"\D","",v["value"]))<=15 for v in fields["phone"]):
        flags.append("phone")
    if any(job["invalid"] for job in item["timeline"]["jobs"]):
        flags.append("period")
    item["review"]=flags
    return item

