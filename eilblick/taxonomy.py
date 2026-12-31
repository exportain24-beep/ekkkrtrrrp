"""Editorial system (upgrade 31 Dec 2026): categories, classification, source quality,
editorial selection score and category diversity.

Everything here only DESCRIBES and RANKS content. It never schedules, renders, uploads or
publishes anything – the existing pipeline (candidates → plan → validate-plan → run) is unchanged.
Config: config/taxonomy.yaml. Desk rules: docs/EDITOR_GUIDE.md → "Editorial system".

The classifier is a context-aware pre-classification for the news desk, not a keyword lookup:
  * single words only count at word starts ("bahn" ≠ "Autobahn", "=ki" ≠ "Kiel"),
  * the headline counts double, every signal is counted once per story,
  * "frames" decide what the story is ABOUT (company results, a statistic, a vote, a finding …)
    and lift that category above the industry the story happens in
    (Tesla's quarterly revenue → UNTERNEHMEN, secondary AUTOMOBIL),
  * with no clear subject it says so (confidence "niedrig") instead of guessing.
The Claude desk reads the story and makes the final decision in plan.json (`editorial`).
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from urllib.parse import urlparse

import yaml

from .config import CONFIG_DIR

W = "a-zäöüß0-9"          # word characters (lowercase text)


@lru_cache
def tax() -> dict:
    with open(CONFIG_DIR / "taxonomy.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def categories() -> list[str]:
    return list(tax()["categories"])


def formats() -> list[str]:
    return list(tax()["formats"])


def content_types() -> list[str]:
    return list(tax()["content_types"])


_ASCII = {"MOBILITAET": "MOBILITÄT", "MOBILITAT": "MOBILITÄT"}


def normalize_category(name: str | None) -> str | None:
    """Upper-case, ASCII spellings and legacy labels → a category of the taxonomy (or None)."""
    if not name:
        return None
    n = str(name).strip().upper()
    n = _ASCII.get(n, n)
    if n in tax()["categories"]:
        return n
    legacy = tax().get("legacy_map") or {}
    if n in legacy:
        return legacy[n]
    return None


def is_category(name: str | None) -> bool:
    return bool(name) and str(name) in tax()["categories"]


# ------------------------------------------------------------------ matching
@lru_cache(maxsize=4096)
def _rx(term: str) -> re.Pattern:
    exact, start_only = term.startswith("="), term.startswith("<")
    t = term[1:] if (exact or start_only) else term
    body = re.escape(t.lower()).replace(r"\ ", r"\s+")
    # long single words also match as the end of a German compound (minister → Arbeitsministerin)
    left = "" if (not exact and not start_only and " " not in t and len(t) >= 7) else rf"(?<![{W}])"
    return re.compile(left + body + (rf"(?![{W}])" if exact else ""))


def _hit(term: str, text: str) -> bool:
    return bool(_rx(term).search(text))


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower().replace("„", " ").replace("“", " ").replace("\u00ad", ""))


def _signals(cat: dict, title: str, body: str) -> tuple[float, list[str]]:
    pts, found = 0.0, []
    for w, key in ((3, "strong"), (1, "terms")):
        for term in cat.get(key) or []:
            if _hit(term, title):
                pts += 2 * w
                found.append(term.lstrip("=<"))
            elif _hit(term, body):
                pts += w
                found.append(term.lstrip("=<"))
    return pts, found


def _group_hit(group: list[str], text: str) -> bool:
    return any(_hit(t, text) for t in group)


# ------------------------------------------------------------------ geography
COUNTRIES = {
    "deutschland": "DE", "bundesrepublik": "DE", "österreich": "AT", "schweiz": "CH", "liechtenstein": "LI",
    "frankreich": "FR", "italien": "IT", "spanien": "ES", "polen": "PL", "niederlande": "NL", "belgien": "BE",
    "tschechien": "CZ", "ungarn": "HU", "dänemark": "DK", "schweden": "SE", "norwegen": "NO", "finnland": "FI",
    "griechenland": "GR", "portugal": "PT", "irland": "IE", "rumänien": "RO", "bulgarien": "BG", "kroatien": "HR",
    "serbien": "RS", "slowakei": "SK", "slowenien": "SI", "estland": "EE", "lettland": "LV", "litauen": "LT",
    "großbritannien": "GB", "britisch": "GB", "england": "GB", "ukraine": "UA", "russland": "RU", "belarus": "BY",
    "türkei": "TR", "usa": "US", "vereinigte staaten": "US", "amerika": "US", "kanada": "CA", "mexiko": "MX",
    "brasilien": "BR", "argentinien": "AR", "venezuela": "VE", "kuba": "CU", "china": "CN", "japan": "JP",
    "indien": "IN", "pakistan": "PK", "südkorea": "KR", "nordkorea": "KP", "taiwan": "TW", "australien": "AU",
    "israel": "IL", "gaza": "PS", "iran": "IR", "irak": "IQ", "syrien": "SY", "libanon": "LB", "saudi-arabien": "SA",
    "ägypten": "EG", "südafrika": "ZA", "nigeria": "NG", "grönland": "GL", "dänisch": "DK",
}
DACH_PLACES = ("berlin", "hamburg", "münchen", "köln", "frankfurt", "stuttgart", "düsseldorf", "leipzig", "dresden",
               "hannover", "bremen", "nürnberg", "bayern", "sachsen", "thüringen", "brandenburg", "nrw", "hessen",
               "niedersachsen", "baden-württemberg", "rheinland-pfalz", "schleswig-holstein", "mecklenburg",
               "saarland", "wien", "graz", "linz", "salzburg", "innsbruck", "tirol", "kärnten", "steiermark",
               "zürich", "bern", "basel", "genf", "luzern", "bundestag", "bundesrat", "nationalrat", "bundesregierung")
EU_CUES = ("=eu", "eu-", "europäische union", "brüssel", "europaparlament", "eu-kommission", "eurozone", "=ezb")


def geography(text: str, regions: list[str] | None = None) -> dict:
    t = _norm(text)
    found = []
    for name, iso in COUNTRIES.items():
        if _hit(name, t) and iso not in found:
            found.append(iso)
    regions = list(regions or [])   # = where the reporting OUTLETS are; only a fallback for the story's own place
    dach = any(c in found for c in ("DE", "AT", "CH")) or any(_hit(p, t) for p in DACH_PLACES)
    eu = any(_hit(c, t) for c in EU_CUES)
    if dach:
        scope = "DACH"
    elif eu:
        scope = "EU"
    elif found:
        scope = "INT"
    else:
        scope = "DACH" if any(r in ("DE", "AT", "CH") for r in regions) and "INT" not in regions else \
            ("EU" if "EU" in regions else "INT")
    return {"scope": scope, "countries": found[:6], "regions": sorted(set(regions))}


# ------------------------------------------------------------------ time sensitivity
TIME_CUES = ("heute", "gestern", "morgen", "am montag", "am dienstag", "am mittwoch", "am donnerstag", "am freitag",
             "am samstag", "am sonntag", "in der nacht", "ab sofort", "eilmeldung", "festgenommen", "urteil",
             "beschlossen", "beschließt", "angekündigt", "kündigt", "aktuell", "derzeit", "neue", "jetzt")
EVERGREEN_TYPES = {"RECORD", "HISTORICAL_DATA", "EXPLAINER", "POPULATION_STATISTICS", "COUNTRY_COMPARISON"}


def time_status(text: str, content_type: str) -> str:
    t = _norm(text)
    if content_type in EVERGREEN_TYPES and not any(_hit(c, t) for c in TIME_CUES[:16]):
        return "evergreen"
    return "zeitkritisch"


# ------------------------------------------------------------------ classification
DEFAULT_TYPE = {
    "WELT": "INTERNATIONAL_DEVELOPMENT", "WIRTSCHAFT": "ECONOMIC_STATISTICS", "UNTERNEHMEN": "CORPORATE_DEVELOPMENT",
    "FINANZEN": "FINANCIAL_MARKETS", "POLITIK": "POLITICAL_DECISION", "TECHNOLOGIE": "TECHNOLOGY_DISCOVERY",
    "WISSENSCHAFT": "SCIENTIFIC_DISCOVERY", "UMWELT": "ENVIRONMENT_EVENT", "GESELLSCHAFT": "SOCIAL_TREND",
    "ARBEIT": "LABOUR_STATISTICS", "BILDUNG": "SOCIAL_TREND", "GESUNDHEIT": "HEALTH_DEVELOPMENT",
    "REISEN": "INDUSTRY_UPDATE", "GEOGRAFIE": "EXPLAINER", "AUTOMOBIL": "INDUSTRY_UPDATE", "MOBILITÄT": "INDUSTRY_UPDATE",
    "SPORT": "SPORTS_RESULT", "UNTERHALTUNG": "CULTURE_NEWS", "GESCHICHTE": "HISTORICAL_DATA",
    "INFRASTRUKTUR": "INDUSTRY_UPDATE", "IMMOBILIEN": "ECONOMIC_STATISTICS", "WISSEN": "EXPLAINER",
}
NUMBER_RX = re.compile(r"\d[\d.,]*\s?(%|prozent|euro|€|millionen|milliarden|mio|mrd)|\d{2,}", re.I)
COMPARE_CUES = ("im vergleich zu", "im ländervergleich", "ländervergleich", "doppelt so viel", "halb so viel",
                "rangliste", "ranking", "spitzenreiter", "schlusslicht", "im europäischen vergleich", "im internationalen vergleich")


def _country_comparison(t: str, geo: dict) -> bool:
    return len(geo["countries"]) >= 2 and bool(NUMBER_RX.search(t)) and any(c in t for c in COMPARE_CUES)


def suggest_format(primary: str | None, ctype: str, t: str, geo: dict, official: bool) -> str:
    nums = len(NUMBER_RX.findall(t))
    if ctype == "COUNTRY_COMPARISON":
        return "LAENDERVERGLEICH"
    if ctype in ("ECONOMIC_STATISTICS", "LABOUR_STATISTICS", "POPULATION_STATISTICS") and official and nums:
        return "STATISTIK_DES_TAGES"
    if ctype in ("BUSINESS_STATISTICS", "CORPORATE_DEVELOPMENT") and primary == "UNTERNEHMEN":
        return "UNTERNEHMEN_IM_FOKUS"
    if ctype == "TECHNOLOGY_DISCOVERY":
        return "TECHNOLOGIE_UPDATE"
    if ctype == "SCIENTIFIC_DISCOVERY":
        return "WISSENSCHAFT_ENTDECKT"
    if ctype == "HISTORICAL_DATA":
        return "GESCHICHTE_IN_ZAHLEN"
    if ctype == "RECORD":
        return "WELTREKORDE"
    if ctype in ("ECONOMIC_STATISTICS", "FINANCIAL_MARKETS"):
        return "WIRTSCHAFT_KURZ_ERKLAERT"
    trend = any(_hit(w, t) for w in ("steigt", "sinkt", "wächst", "schrumpft", "immer mehr", "immer weniger",
                                         "verdoppelt", "rückgang", "anstieg", "zunahme", "höchststand", "tiefststand"))
    if ctype in ("SOCIAL_TREND", "POPULATION_STATISTICS", "LABOUR_STATISTICS"):
        return "GESELLSCHAFT_IM_WANDEL" if nums and trend else "NACHRICHT"
    industry = any(_hit(w, t) for w in ("branche", "umsatz", "absatz", "produktion", "beschäftigte", "auftragseingang",
                                        "neuzulassung", "passagiere", "buchungen", "marktanteil"))
    if ctype == "INDUSTRY_UPDATE" and nums and industry:
        return "BRANCHEN_UPDATE"
    if primary == "WELT" and geo["scope"] == "INT":
        return "WELT_IM_UEBERBLICK"
    return "NACHRICHT"


def classify(title: str, body: str = "", regions: list[str] | None = None, links: list[str] | None = None) -> dict:
    """Pre-classify one story. Returns primary/secondary category, subcategory, content type, suggested
    format, geography, evergreen status and a confidence. Never raises for normal text."""
    cfg = tax()
    tt, bb = _norm(title), _norm(body)
    full = tt + " " + bb
    scores, why = {}, {}
    for name, cat in cfg["categories"].items():
        pts, found = _signals(cat, tt, bb)
        scores[name], why[name] = pts, found
    frame_types, frames = {}, []
    for fr in cfg.get("frames") or []:
        if all(_group_hit(g, full) for g in fr["need"]):
            # a frame counts fully when the headline carries it, half when only the text does
            in_title = any(_group_hit(g, tt) for g in fr["need"])
            boost = fr["boost"] * (1.0 if in_title else 0.5)
            scores[fr["primary"]] = scores.get(fr["primary"], 0) + boost
            frame_types.setdefault(fr["primary"], fr["content_type"])
            frames.append(fr["id"])
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0] not in frame_types))
    best, best_pts = ranked[0]
    if best_pts < 3:
        primary, conf = None, "niedrig"
    else:
        primary = best
        runner = ranked[1][1] if len(ranked) > 1 else 0
        conf = "hoch" if best_pts >= 8 and best_pts >= runner * 1.5 else ("mittel" if best_pts >= 5 else "niedrig")
    secondary = None
    if primary:
        related = (cfg.get("related") or {}).get(primary, [])
        cands = []
        for name, pts in ranked[1:]:
            bonus = 2.0 if name in related else 0.0
            if pts >= 2 and pts + bonus >= max(4.0, 0.2 * best_pts):
                cands.append((pts + bonus, name))
        if cands:
            secondary = max(cands)[1]
    sub = best_subcategory(primary, title, body) if primary else None
    geo = geography(title + " " + body, regions)
    ctype = frame_types.get(primary) or DEFAULT_TYPE.get(primary or "", "GENERAL_NEWS")
    if _country_comparison(full, geo):
        ctype = "COUNTRY_COMPARISON"
    official = any(source_tier(l) == "official" for l in (links or [])) or \
        any(_hit(n.lower(), full) for n in ("destatis", "statistisches bundesamt", "eurostat", "bundesbank",
                                            "bundesagentur für arbeit", "statistik austria", "bundesamt für statistik"))
    return {
        "primary": primary, "secondary": secondary, "subcategory": sub, "content_type": ctype,
        "format": suggest_format(primary, ctype, full, geo, official),
        "geo": geo, "evergreen": time_status(full, ctype) == "evergreen",
        "confidence": conf, "frames": frames,
        "signals": {k: v[:6] for k, v in why.items() if k in (primary, secondary) and v},
        "scores": {k: round(v, 1) for k, v in ranked[:4] if v > 0},
    }


def best_subcategory(primary: str, title: str, body: str = "") -> str | None:
    """The best-matching subcategory of `primary` (None when nothing matches)."""
    cat = tax()["categories"].get(primary) or {}
    tt, bb = _norm(title), _norm(body)
    best_s, best_sp = None, 0
    for sid, sd in (cat.get("subcategories") or {}).items():
        sp = sum(2 if _hit(t, tt) else (1 if _hit(t, bb) else 0) for t in sd.get("terms") or [])
        if sp > best_sp:
            best_s, best_sp = sid, sp
    return best_s


# ------------------------------------------------------------------ source quality
TIER_SCORE = {"official": 1.0, "academic": 0.9, "media": 0.8, "other": 0.5, "unverified": 0.1}


def source_tier(ref: str | None) -> str:
    """'official' | 'academic' | 'media' | 'unverified' | 'other' for a URL or an organisation name."""
    if not ref:
        return "other"
    st = tax()["source_tiers"]
    r = str(ref).strip()
    low = r.lower()
    host = urlparse(r).netloc.lower() if "://" in r else ""
    target = host + urlparse(r).path.lower() if host else low
    for tier in ("unverified", "official", "academic", "media"):
        for d in st[tier].get("domains") or []:
            if host and (d in target):
                return tier
        if not host:
            for n in st[tier].get("names") or []:
                if n.lower() == low or (len(n) > 4 and n.lower() in low):
                    return tier
    if not host:
        from .config import sources
        if any(f["name"].lower() == low or low.startswith(f["name"].lower().split(" ")[0]) for f in sources()["feeds"]):
            return "media"
    return "other"


def unverified_claim(text: str) -> bool:
    t = _norm(text)
    return any(_hit(p, t) for p in tax()["source_tiers"]["unverified"].get("phrases") or [])


# ------------------------------------------------------------------ editorial selection score
EVERYDAY = ("preis", "rente", "miete", "steuer", "gehalt", "lohn", "job", "strom", "gas", "heiz", "sprit", "bahn",
            "krankenkasse", "beitrag", "bürgergeld", "inflation", "sparer", "kinder", "pflege", "sicherheit")
IMPORTANT = ("beschließt", "beschlossen", "gesetz", "urteil", "krieg", "angriff", "rücktritt", "milliarden", "millionen",
             "erstmals", "rekord", "notstand", "warnung", "einigung", "abkommen", "entscheid")


def _tok(text: str) -> set:
    return {w for w in re.findall(rf"[{W}][{W}-]{{3,}}", _norm(text))}


def editorial_score(story: dict, cls: dict, recent_titles: list[str], now: datetime | None = None) -> dict:
    """10 editorial criteria (0–1 each) → weighted 0–100. `story` is a candidate dict (story_to_dict format)."""
    now = now or datetime.now(timezone.utc)
    arts = story.get("articles") or []
    lead = arts[0] if arts else {}
    text = " ".join((a.get("title", "") + " " + a.get("summary", "")) for a in arts[:6])
    t = _norm(text)
    outlets = len(story.get("outlets") or [])
    trend = len(story.get("trend") or [])
    c = {}
    c["public_interest"] = min(1.0, max(0, outlets - 1) / 6) * 0.7 + min(trend, 2) / 2 * 0.3
    imp = sum(1 for w in IMPORTANT if w in t)
    c["importance"] = min(1.0, 0.25 + imp * 0.2 + (0.15 if cls.get("content_type") in
                                                    ("POLITICAL_DECISION", "ECONOMIC_STATISTICS", "BREAKING_NEWS") else 0))
    scope = cls["geo"]["scope"]
    c["relevance"] = {"DACH": 1.0, "EU": 0.8}.get(scope, 0.7 if re.search(r"deutsch|österreich|schweiz", t) else 0.4)
    mine = _tok(lead.get("title", ""))
    overlap = max((len(mine & _tok(r)) / max(1, min(len(mine), len(_tok(r)))) for r in recent_titles), default=0.0)
    c["originality"] = max(0.0, 1.0 - overlap)
    nums = len(NUMBER_RX.findall(text))
    links = [a.get("link", "") for a in arts]
    tiers = [source_tier(l) for l in links] + [source_tier(a.get("source")) for a in arts]
    official = "official" in tiers or any(x in t for x in ("destatis", "statistisches bundesamt", "eurostat", "bundesbank"))
    c["statistical_value"] = min(1.0, nums / 4) * 0.7 + (0.3 if official else 0.0)
    edu = cls.get("primary") in ("WISSENSCHAFT", "WISSEN", "GESCHICHTE", "BILDUNG", "GESUNDHEIT", "GEOGRAFIE", "UMWELT")
    c["educational_value"] = min(1.0, (0.6 if edu else 0.25) + (0.25 if cls.get("content_type") in
                                 ("EXPLAINER", "ECONOMIC_STATISTICS", "SCIENTIFIC_DISCOVERY", "COUNTRY_COMPARISON") else 0)
                                 + (0.15 if nums else 0))
    newest = story.get("newest")
    try:
        age_h = (now - datetime.fromisoformat(newest)).total_seconds() / 3600 if newest else 6
    except Exception:
        age_h = 6
    c["timeliness"] = 0.6 if cls.get("evergreen") else max(0.0, 1.0 - age_h / 14)
    real = [a for a in arts if not a.get("aggregator")] or arts
    rel = [max(TIER_SCORE[source_tier(a.get("link"))], TIER_SCORE[source_tier(a.get("source"))]) * float(a.get("weight", 0.8))
           for a in real]
    c["source_reliability"] = (sum(rel) / len(rel) if rel else 0.4) * (0.5 if unverified_claim(text) else 1.0)
    c["audience_relevance"] = min(1.0, sum(1 for w in EVERYDAY if w in t) * 0.25 +
                                  (0.3 if scope == "DACH" else 0) + (0.2 if trend else 0))
    imgs = {a.get("image") for a in arts if a.get("image")}
    c["visual_potential"] = min(1.0, len(imgs) / 3) * 0.7 + (0.15 if cls["geo"]["countries"] else 0) + (0.15 if nums >= 2 else 0)
    w = tax()["selection"]["weights"]
    total = sum(w[k] * max(0.0, min(1.0, v)) for k, v in c.items())
    flags = []
    lv = tax()["selection"]["low_value"]
    if any(_hit(x, t) for x in lv["gossip"]):
        flags.append("klatsch")
    if any(_hit(x, t) for x in lv["sensational"]) and not nums:
        flags.append("reißerisch")
    if unverified_claim(text):
        flags.append("unbestätigt")
    return {"score": round(total, 1), "criteria": {k: round(v, 2) for k, v in c.items()}, "flags": flags}


# ------------------------------------------------------------------ diversity
def _run_category(r: dict) -> str | None:
    ed = r.get("editorial") or {}
    cat = normalize_category(ed.get("primary"))
    if cat:
        return cat
    st = (r.get("stories") or [{}])[0]
    cat = normalize_category(st.get("pillar"))
    if cat:
        return cat
    return classify(r.get("title", "") + " " + st.get("headline", ""))["primary"]


def recent_mix(hours: int | None = None, now: datetime | None = None, runs: list[dict] | None = None) -> dict:
    """Category / subcategory / format / subject / country distribution of published videos in the window."""
    from . import state
    cfg = tax()["diversity"]
    hours = hours or cfg["window_hours"]
    now = now or datetime.now(timezone.utc)
    cutoff = (now - timedelta(hours=hours)).isoformat()
    runs = [r for r in (runs if runs is not None else state.load()["runs"]) if r.get("created", "") >= cutoff]
    out = {"window_hours": hours, "videos": len(runs), "categories": {}, "subcategories": {}, "formats": {},
           "subjects": {}, "countries": {}}

    def add(key, val):
        if val:
            out[key][val] = out[key].get(val, 0) + 1
    for r in runs:
        ed = r.get("editorial") or {}
        add("categories", _run_category(r))
        add("subcategories", ed.get("subcategory"))
        add("formats", ed.get("format") or "NACHRICHT")
        for s in ed.get("subjects") or []:
            add("subjects", str(s))
        for c in (ed.get("geo") or {}).get("countries") or []:
            add("countries", c)
    for k in ("categories", "subcategories", "formats", "subjects", "countries"):
        out[k] = dict(sorted(out[k].items(), key=lambda kv: -kv[1]))
    return out


def diversity_penalty(cls: dict, story: dict, mix: dict) -> tuple[float, str]:
    """Soft penalty for a category (or main subject) that already dominated the recent window."""
    cfg = tax()["diversity"]
    n = mix["videos"]
    pen, why = 0.0, []
    cat = cls.get("primary")
    if cat and n >= 4:
        share = mix["categories"].get(cat, 0) / n
        if share > cfg["max_share"]:
            steps = min(2, 1 + int((share - cfg["max_share"]) / 0.15))
            pen += cfg["penalty"] * steps
            why.append(f"{cat} {share:.0%} der letzten {mix['window_hours']} h")
    text = _norm(" ".join(a.get("title", "") for a in (story.get("articles") or [])[:3]))
    for subj, cnt in mix.get("subjects", {}).items():
        if cnt >= 2 and len(subj) > 3 and _hit(subj.lower(), text):
            pen += cfg["same_subject_penalty"]
            why.append(f"Thema „{subj}“ schon {cnt}×")
            break
    if pen and len(story.get("outlets") or []) >= cfg["breaking_outlets"]:
        return 0.0, "Breaking (viele Medien) – Ausgleich ausgesetzt: " + "; ".join(why)
    return pen, "; ".join(why)


def annotate(story: dict, mix: dict, recent_titles: list[str], now: datetime | None = None) -> dict:
    """Everything the desk needs about one candidate + the score adjustment for the ranking."""
    arts = story.get("articles") or []
    lead = arts[0] if arts else {}
    body = " ".join(a.get("summary", "") + " " + a.get("title", "") for a in arts[1:5]) + " " + lead.get("summary", "")
    cls = classify(lead.get("title", ""), body, story.get("regions"), [a.get("link", "") for a in arts])
    es = editorial_score(story, cls, recent_titles, now)
    sel = tax()["selection"]
    adj = sel["editorial_weight"] * (es["score"] - 50)
    if es["flags"]:
        adj -= sel["low_value_penalty"]
    pen, why = diversity_penalty(cls, story, mix)
    adj -= pen
    return {
        "primary": cls["primary"], "secondary": cls["secondary"], "subcategory": cls["subcategory"],
        "content_type": cls["content_type"], "format": cls["format"], "geo": cls["geo"],
        "evergreen": cls["evergreen"], "confidence": cls["confidence"],
        "newsworthiness": newsworthiness(story),
        "source_quality": round(es["criteria"]["source_reliability"], 2),
        "editorial_score": es["score"], "criteria": es["criteria"], "flags": es["flags"],
        "diversity": why, "score_adjustment": round(adj, 2),
    }


def newsworthiness(story: dict) -> int:
    outlets = len(story.get("outlets") or [])
    trend = len(story.get("trend") or [])
    return int(min(100, outlets * 12 + trend * 10 + (10 if "DE" in (story.get("regions") or []) else 0)))


def balance_note(mix: dict) -> str:
    """One German line for the desk: what dominated, what is missing."""
    n = mix["videos"]
    if not n:
        return "Noch keine Videos im Zeitfenster."
    parts = [f"{k} {v}" for k, v in list(mix["categories"].items())[:5]]
    dom = [k for k, v in mix["categories"].items() if v / n > tax()["diversity"]["max_share"]]
    msg = f"Letzte {mix['window_hours']} h: {n} Videos – " + ", ".join(parts) + "."
    if dom:
        msg += (f" Überrepräsentiert: {', '.join(dom)} – bei gleich starken Geschichten eine andere Kategorie wählen "
                f"(Breaking News haben Vorrang).")
    return msg
