"""Keep exact evidence whenever the display value differs from the source."""
import re

LABELS = {
    "location":r"місто|місце проживання|локація|location|city|based in",
    "name":r"ім['’]я|піб|full name|name",
    "role":r"посада|position|role|job title",
    "phone":r"телефон|тел\.?|phone|mobile|tel\.?",
    "email":r"пошта|e-mail|email",
    "skills":r"skills|technical skills|навички|технології",
}
COUNTRY = r"uk|usa|us|ua|united kingdom|united states|ukraine|україна|canada|germany|poland|польща|німеччина|france|england"


def normalize(key,value):
    if key in LABELS:
        value=re.sub(r"^(?:"+LABELS[key]+r")\s*[:—–]\s*", "",value,flags=re.I)
    if key=="location":
        value=re.sub(r"^(?:м\.\s*|based in\s+)","",value,flags=re.I)
        value=re.sub(r",\s*(?:"+COUNTRY+r")\.?$","",value,flags=re.I)
    elif key=="phone" and re.fullmatch(r"\+?[\d().\s-]+",value):
        digits=re.sub(r"\D","",value)
        if 10<=len(digits)<=15:
            value=("+" if value.startswith("+") else "")+digits
    elif key=="email" and "@" in value:
        local,domain=value.strip("<>.,").rsplit("@",1)
        value=local+"@"+domain.lower()
    elif key=="links":
        value=value.rstrip(".,;")
    elif key=="skills":
        value=re.sub(r"^[-•▪–]\s*","",value)
    return value.strip()


def clean(fields):
    for key,items in fields.items():
        unique={}
        for v in items:
            raw=v.get("raw",v["value"])
            value=normalize(key,raw)
            if not value:
                continue
            if raw!=value:
                v.update(value=value,raw=raw)
            unique.setdefault(value.casefold(),v)
        fields[key]=list(unique.values())
    return fields

