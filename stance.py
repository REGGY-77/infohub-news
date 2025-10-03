from dataclasses import dataclass

import re

@dataclass
class StanceResult:
    label: str
    confidence: float
    matched: dict

# --- Party aliases (Ghana, Nigeria, South Africa) ---
PARTY_ALIASES = {
    # Ghana
    "Ghana:NPP": ["npp","new patriotic party","bawumia","mahamudu bawumia","akufo-addo","akufo addo","nana akufo-addo"],
    "Ghana:NDC": ["ndc","national democratic congress","john mahama","mahama"],

    # Nigeria
    "Nigeria:APC": ["apc","all progressives congress","bola tinubu","bola ahmed tinubu","tinubu","renewed hope"],
    "Nigeria:PDP": ["pdp","peoples democratic party","people's democratic party","atiku","atiku abubakar"],
    "Nigeria:LP":  ["lp","labour party","labor party","peter obi","obi-datti","datti baba-ahmed"],
    "Nigeria:NNPP":["nnpp","new nigeria people's party","rabiu kwankwaso","kwankwaso"],

    # South Africa
    "South Africa:ANC": ["anc","african national congress","cyril ramaphosa","ramaphosa"],
    "South Africa:DA":  ["democratic alliance","john steenhuisen","steenhuisen"],
    "South Africa:EFF": ["eff","economic freedom fighters","julius malema","malema"],
    "South Africa:IFP": ["ifp","inkatha freedom party","velenkosini hlabisa","hlabisa"],
    "South Africa:MK":  ["mk party","umkhonto we sizwe","umkhonto wesizwe","jacob zuma","zuma"],
    "South Africa:ActionSA": ["actionsa","herman mashaba","mashaba"],
    "South Africa:PA": ["patriotic alliance","gayton mckenzie","mckenzie"],
    "South Africa:BOSA": ["build one south africa","mmusi maimane","maimane"],
}

POS_HINTS = [
    "laud","commend","praise","credit","backs","hails","wins","victory","boost","progress",
    "improve","growth","support","endorse","approve","upheld","acquitted","cleared","reforms"
]
NEG_HINTS = [
    "criticize","slam","blast","condemn","accuse","scandal","corruption","misconduct",
    "fail","failure","disaster","woes","crisis","decline","collapse","probe","investigation",
    "arrested","resign","impeach","suspend","defeat","loss"
]

def _hits(text, words):
    t = text.lower()
    hits = []
    for w in words:
        pattern = r"\b" + re.escape(w.lower()) + r"\b"
        if re.search(pattern, t):
            hits.append(w)
    return hits

def stance_for_text(title, summary=""):
    text = f"{title}. {summary}".lower()

    pos = _hits(text, POS_HINTS)
    neg = _hits(text, NEG_HINTS)

    party_hits = {party: _hits(text, aliases) for party, aliases in PARTY_ALIASES.items()}
    parties_mentioned = [p for p, hits in party_hits.items() if hits]

    matched = {"parties": {p: party_hits[p] for p in parties_mentioned}, "pos": pos, "neg": neg}

    if len(parties_mentioned) == 1:
        p = parties_mentioned[0]
        if pos and not neg:
            return StanceResult(f"Favors {p}", 0.65, matched)
        if neg and not pos:
            return StanceResult(f"Critical of {p}", 0.6, matched)
        return StanceResult("Neutral/Unclear", 0.45, matched)

    if len(parties_mentioned) > 1:
        return StanceResult("Mixed/Multiple Parties", 0.5, matched)

    return StanceResult("Neutral/Unclear", 0.25, matched)
