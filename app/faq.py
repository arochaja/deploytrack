"""The Managed Device Program FAQ (app/faq.md), for Ask: loading, prompt text and keyword search."""
import math
import re
from functools import lru_cache
from pathlib import Path

FAQ_PATH = Path(__file__).with_name("faq.md")
CONTACT = "BIT Service Desk: uwftech@uw.edu or 206-221-1212 (Mon–Fri, 7 a.m.–4 p.m.)"

STOP = set("""a an and are as at be been but by can could do does did for from had has have how i if in into is it
its me my of on or our should so than that the their them then there these they this to was we were what when where
which who whom why will with would you your yours about any also just not no yes get got am us im ill ive
much many""".split())
# words people use interchangeably for the same thing
SYNONYMS = {"pc": "computer", "laptop": "computer", "desktop": "computer", "machine": "computer",
            "workstation": "computer", "dock": "docking", "screen": "monitor",
            "display": "monitor", "spare": "backup", "repair": "broken", "fix": "broken", "damaged": "broken",
            "slow": "broken", "app": "software", "apps": "software", "application": "software",
            "program": "software", "login": "account", "sign": "account", "password": "account",
            "newhire": "hire", "onboard": "hire", "return": "returned", "give": "returned",
            "buy": "purchase", "order": "purchase", "spec": "specification", "specs": "specification",
            "model": "specification", "memory": "specification", "ram": "specification", "processor": "specification",
            "cpu": "specification", "storage": "specification", "ssd": "specification"}


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower().replace("’", "'")):
        if w in STOP or len(w) < 2:
            continue
        stem = _stem(w)
        out.append(_stem(SYNONYMS.get(w, SYNONYMS.get(stem, stem))))
    return out


@lru_cache(maxsize=1)
def entries() -> list:
    """[{section, question, answer}] parsed from faq.md: '## ' sections, '### ' questions."""
    if not FAQ_PATH.exists():
        return []
    text = re.sub(r"<!--.*?-->", "", FAQ_PATH.read_text(encoding="utf-8"), flags=re.S)
    out, section, cur = [], "", None
    for line in text.splitlines():
        if line.startswith("### "):
            cur = {"section": section, "question": line[4:].strip(), "answer": []}
            out.append(cur)
        elif line.startswith("## "):
            section = line[3:].strip()
            cur = {"section": section, "question": f"{section}: what is the Managed Device Program?", "answer": []} \
                if section == "Overview" else None
            if cur:
                out.append(cur)
        elif line.startswith("# "):
            continue
        elif cur is not None:
            cur["answer"].append(line)
    for e in out:
        e["answer"] = re.sub(r"\n{3,}", "\n\n", "\n".join(e["answer"])).strip()
    return [e for e in out if e["answer"]]


@lru_cache(maxsize=1)
def vocabulary() -> frozenset:
    """Every plain word in the FAQ (lowercase, unstemmed)."""
    return frozenset(re.findall(r"[a-z]+", " ".join(e["question"] + " " + e["answer"] for e in entries()).lower()))


def as_text() -> str:
    """The whole FAQ, compact, for an AI prompt."""
    return "\n\n".join(f"[{e['section']}] Q: {e['question']}\nA: {e['answer']}" for e in entries())


@lru_cache(maxsize=1)
def _index():
    docs = []
    for e in entries():
        tf = {}
        for t in tokens(e["question"] + " " + e["answer"]):
            tf[t] = tf.get(t, 0) + 1
        docs.append((set(tokens(e["question"])), tf))
    n = len(docs) or 1
    df = {}
    for _, body in docs:
        for t in body:
            df[t] = df.get(t, 0) + 1
    idf = {t: math.log(1 + n / c) for t, c in df.items()}
    return docs, idf, math.log(1 + n)


def search(question: str, k: int = 3) -> list:
    """Best-matching FAQ entries as [(score, entry)], score roughly 0..3 (title hits count double)."""
    q = set(tokens(question))
    if not q:
        return []
    docs, idf, max_idf = _index()
    total = sum(idf.get(t, max_idf) for t in q)
    scored = []
    for e, (title, body) in zip(entries(), docs):
        # title hits count double; a word repeated in the answer counts a little more
        s = sum(idf[t] * (2 if t in title else 1) * (1 + 0.25 * min(body[t] - 1, 2)) for t in q if t in body)
        if s:
            scored.append((round(s / total, 3), e))
    scored.sort(key=lambda x: -x[0])
    return scored[:k]


MIN_SCORE = 0.8   # below this, a match is too loose to be the answer


def answer(question: str, min_score: float = MIN_SCORE):
    """Offline answer from the FAQ, or None when nothing matches well enough."""
    hits = search(question, 3)
    if not hits or hits[0][0] < min_score:
        return None
    best = hits[0][1]
    related = [e["question"] for s, e in hits[1:] if s >= min_score * 0.8]
    text = f"From the MDP FAQ, \"{best['question']}\"\n\n{best['answer']}"
    if related:
        text += "\n\nRelated FAQ questions: " + " · ".join(related)
    return text
