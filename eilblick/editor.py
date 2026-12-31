"""Editorial rules + validation for the plan that Claude (the scheduled-task news
desk) writes. The full editorial brief lives in docs/EDITOR_GUIDE.md."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import charts, maps
from .config import settings

LEGACY_PILLARS = {"POLITIK", "WIRTSCHAFT", "WELT", "TECHNOLOGIE"}


def _pillars() -> set:
    """Valid on-screen pillar labels: the four legacy pillars + every category of config/taxonomy.yaml."""
    try:
        from . import taxonomy
        return LEGACY_PILLARS | set(taxonomy.categories())
    except Exception:
        return set(LEGACY_PILLARS)


PILLARS = _pillars()
REGIONS = {"DE", "AT", "CH", "EU", "INT"}
REQUIRED = ["youtube_title", "description_lead", "tags", "hashtags", "facebook_caption_line1",
            "facebook_question", "comment_question", "hook_text"]


def is_single(plan: dict) -> bool:
    return plan.get("format") == "single"


def single_story(plan: dict) -> dict:
    """FOKUS plans carry one story; this gives the code a 'stories' entry like the headline format."""
    beats = plan.get("beats") or []
    return {"candidate_id": plan.get("candidate_id"), "pillar": plan.get("pillar"), "region": plan.get("region"),
            "kicker": plan.get("kicker", ""), "headline": plan.get("headline", ""), "highlight": plan.get("highlight", []),
            "voice": " ".join([plan.get("hook_voice", "")] + [b.get("voice", "") for b in beats] + [plan.get("loop_line", "")]),
            "subline": (beats[0].get("label", "") if beats else ""), "entities": plan.get("entities", [])}


def validate_single(plan: dict, n_candidates: int) -> list[str]:
    cfg = settings()["editorial"]
    lo, hi = cfg["single_words"]
    errs = []
    cid = plan.get("candidate_id")
    if not isinstance(cid, int) or not (0 <= cid < n_candidates):
        errs.append("invalid candidate_id")
    if plan.get("pillar") not in PILLARS:
        errs.append(f"pillar must be one of {sorted(PILLARS)}")
    if plan.get("region") not in REGIONS:
        errs.append(f"region must be one of {sorted(REGIONS)}")
    hs = plan.get("hook_screen", "")
    if not hs or len(hs) > 24:
        errs.append("hook_screen: 1–3 shocking words, max 24 chars (e.g. HEIZKOSTEN-SCHOCK!)")
    hv = plan.get("hook_voice", "")
    if not hv or len(hv.split()) > 11:
        errs.append("hook_voice: the shock itself, max 11 words (best video: 'Lebenslange Haft im Fall Fabian – das Gericht hat keine Zweifel.')")
    # growth 10 Nov night: hooks opening with the proper name held 46 % engaged vs 28 % for article/teaser openers
    _first = (hv.split() or [""])[0].strip("„“\"'.,:;!?–-").lower()
    if _first in ("die", "der", "das", "den", "dem", "ein", "eine", "einer", "neue", "neuer", "neues", "erst",
                  "jetzt", "heute", "plötzlich", "warum", "wer", "was", "wie", "so", "es", "hier"):
        errs.append("hook_voice: the first word must be the person/place/institution (or a number) – not an article or teaser "
                    "(e.g. 'Merz droht Brüssel …', not 'Die EU …' / 'Erst …'); never hide the name")
    beats = plan.get("beats") or []
    if not (3 <= len(beats) <= 4):
        errs.append("beats: 3–4 needed")
    for i, b in enumerate(beats):
        if not b.get("voice"):
            errs.append(f"beat {i+1}: voice missing")
        if not b.get("big") or len(b["big"]) > 14:
            errs.append(f"beat {i+1}: big (number/keyword on screen) missing or >14 chars")
        if len(b.get("label", "")) > 42:
            errs.append(f"beat {i+1}: label >42 chars")
        if b.get("chart") is not None:
            errs += [f"beat {i+1}: {e}" for e in charts.errors(b["chart"], b.get("voice", ""))]
        if b.get("map") is not None:
            errs += [f"beat {i+1}: {e}" for e in maps.errors(b["map"], b.get("voice", ""))]
            if b.get("chart") is not None:
                errs.append(f"beat {i+1}: chart or map, not both")
    ll = plan.get("loop_line", "")
    if not ll or len(ll.split()) > 16:
        errs.append("loop_line: max 16 words, must lead back into the hook")
    total = len(single_story(plan)["voice"].split())
    if not (lo - 4 <= total <= hi + 4):
        errs.append(f"total voice {total} words (target {lo}–{hi} → 30–35 s)")
    if not plan.get("headline") or len(plan["headline"]) > 44:
        errs.append("headline missing or >44 chars")
    if not plan.get("kicker") or len(plan["kicker"]) > 20:
        errs.append("kicker missing or >20 chars")
    for f in REQUIRED:
        if f != "hook_text" and not plan.get(f):
            errs.append(f"missing field: {f}")
    if not (8 <= len(plan.get("tags", [])) <= 20):
        errs.append("tags: give 12–15")
    import re
    for f in ("facebook_caption_line1", "facebook_question"):
        if re.search(r"https?://|www\.|\b[\w-]+\.(de|com|net|org|at|ch)\b", plan.get(f, ""), re.I):
            errs.append(f"{f}: no website/link allowed in Facebook captions")
    errs += style_errors([hv] + [b.get("voice", "") for b in beats] + [ll])
    if beats and len(_tokens(hv) & _tokens(beats[0].get("voice", ""))) >= 3:
        errs.append("beat 1 repeats the hook – sentence 2 must bring the most surprising NEW fact (seconds 3–8 are the leak)")
    if len(plan.get("entities") or []) < 2:
        errs.append("entities: give 2–4 people/places/institutions of the story (used to find 5–8 different photos)")
    return errs


# ---- growth 11 Nov 2026: spoken German must sound like a good news anchor, not like a press release ----
def style_errors(sentences_src: list[str]) -> list[str]:
    import re as _re
    errs = []
    text = " ".join(x for x in sentences_src if x)
    for sent in _re.split(r"(?<=[.!?])\s+", text):
        n = len(sent.split())
        if n > 22:
            errs.append(f"Satz zu lang ({n} Wörter, max 22 – gesprochen kurz und klar): '{sent[:60]}…'")
    for bad in ("gegenüber den", "im Rahmen", "seitens", "diesbezüglich", "hinsichtlich", "bezüglich",
                "laut Ministeriumskreisen", "in Milliardenhöhe", "zur Machtfrage"):
        if bad.lower() in text.lower():
            errs.append(f"Amtsdeutsch/Papierdeutsch vermeiden: '{bad}' – sag es so, wie ein Mensch es erzählt")
    return errs[:3]


def validate(plan: dict, n_candidates: int) -> list[str]:
    if is_single(plan):
        errs = validate_single(plan, n_candidates)
        if len(plan.get("youtube_title", "")) > 70:
            errs.append("youtube_title too long: max 70 characters, keyword within the first 40 (Shorts truncate ~40)")
        return errs + repeat_errors(plan) + editorial_errors(plan)
    cfg = settings()["editorial"]
    wmin, wmax = cfg["words_per_story"]
    errs = []
    st = plan.get("stories") or []
    if not (cfg["stories_per_short"] <= len(st) <= cfg["max_stories_per_short"]):
        errs.append(f"need {cfg['stories_per_short']}–{cfg['max_stories_per_short']} stories (got {len(st)})")
    total = 0
    ids = set()
    for k, s in enumerate(st):
        w = len(s.get("voice", "").split())
        total += w
        if not (wmin - 3 <= w <= wmax + 3):
            errs.append(f"story {k+1}: voice has {w} words (target {wmin}–{wmax})")
        if not s.get("headline") or len(s["headline"]) > 44:
            errs.append(f"story {k+1}: headline missing or >44 chars")
        if len(s.get("subline", "")) > 80:
            errs.append(f"story {k+1}: subline >80 chars")
        if len(s.get("kicker", "")) > 20 or not s.get("kicker"):
            errs.append(f"story {k+1}: kicker missing or >20 chars")
        if s.get("pillar") not in PILLARS:
            errs.append(f"story {k+1}: pillar must be one of {sorted(PILLARS)}")
        if s.get("region") not in REGIONS:
            errs.append(f"story {k+1}: region must be one of {sorted(REGIONS)}")
        cid = s.get("candidate_id")
        if not isinstance(cid, int) or not (0 <= cid < n_candidates):
            errs.append(f"story {k+1}: invalid candidate_id")
        elif cid in ids:
            errs.append(f"story {k+1}: candidate_id {cid} used twice")
        ids.add(cid)
    regional = sum(1 for s in st if s.get("region") in ("DE", "AT", "CH", "EU"))
    if regional < min(cfg["min_regional_stories"], len(st)):
        errs.append(f"only {regional} DE/AT/CH/EU stories – need {cfg['min_regional_stories']}")
    if total > cfg["max_total_words"] + 4:
        errs.append(f"total {total} words – max {cfg['max_total_words']} (keeps the video under 50 s)")
    for f in REQUIRED:
        if not plan.get(f):
            errs.append(f"missing field: {f}")
    if len(plan.get("youtube_title", "")) > 70:
        errs.append("youtube_title too long: max 70 characters, keyword within the first 40 (Shorts truncate ~40)")
    import re
    for f in ("facebook_caption_line1", "facebook_question"):
        if re.search(r"https?://|www\.|\b[\w-]+\.(de|com|net|org|at|ch)\b", plan.get(f, ""), re.I):
            errs.append(f"{f}: no website/link allowed in Facebook captions")
    hv = plan.get("hook_voice", "")
    if hv and len(hv.split()) > 11:
        errs.append("hook_voice: max 11 words (must be spoken within ~2.5 seconds)")
    if not (8 <= len(plan.get("tags", [])) <= 20):
        errs.append("tags: give 12–15")
    # growth 11 Nov night: 4 of 4 headline editions since 9 Nov evening got 6–38 views; vidIQ watch of
    # Fb4hGpvbY9A: 2 s of static intro + filler words ("der Tag in …", "die Schlagzeilen …") + beat 1 repeating the hook
    if re.search(r"schlagzeilen|der tag in|eilblick|guten (morgen|abend)", hv, re.I):
        errs.append("hook_voice: no filler ('die Schlagzeilen …', 'der Tag in fünfundvierzig Sekunden', greeting) – "
                    "all ≤ 8 words = Name + Verb + Fakt of story 1")
    if st and hv and len(_tokens(hv) & _tokens(st[0].get("voice", ""))) >= 3:
        errs.append("story 1 voice repeats the hook – its first sentence must bring the most surprising NEW fact")
    errs += style_errors([plan.get("hook_voice", "")] + [x.get("voice", "") for x in st])
    return errs + repeat_errors(plan) + editorial_errors(plan)


# ---- growth 11 Nov 2026: repetition guard -------------------------------------------------
# Data 9–10 Nov: when the same person/story ran several times within a day (Nvidia 4×, Trump 4×),
# those repeats got 3–40 views and the whole channel's per-video reach halved. YouTube treats
# near-duplicate Shorts as repetitious content. So: one story / main person at most once per 24 h.
_STOP = set("""aber alle allen auch beim bereits damit dann dass dem den denn der des die dies diese dieser doch
durch eine einem einen einer eines etwa gegen hier heute ihre jetzt kann keine mehr muss nach neue neuen noch
nicht oder ohne schon sein seine sich sind soll sollen sowie über unter viel vom von vor wann warum was weil
weiter wenn werden wieder will wird wurde zwei drei vier fünf ersten soll droht deutschland europa welt
woche jahr jahre millionen milliarden prozent haben gibt macht gemacht erste erster reichen sagt sagen
kommt zeigt fordert warnt plant""".split())


def _tokens(text: str) -> set:
    import re
    out = set()
    for w in re.findall(r"[A-Za-zÄÖÜäöüß][\wÄÖÜäöüß-]+", text or ""):
        for part in [w] + w.split("-"):
            p = part.lower().strip("-")
            if len(p) >= 4 and p not in _STOP:
                out.add(p)
                if p.endswith("s") and len(p) > 5:
                    out.add(p[:-1])   # genitive: Trumps → trump
    return out


def repeat_errors(plan: dict, hours: int = 24) -> list[str]:
    """Error if the plan's (lead) story shares ≥2 key words with any video published in the last `hours`."""
    if (plan.get("new_development") or "").strip():
        return []   # explicitly declared hard new fact (must be named in the plan)
    from datetime import datetime, timedelta, timezone
    from . import state
    if is_single(plan):
        mine = " ".join([plan.get("youtube_title", ""), plan.get("headline", ""), plan.get("hook_screen", "")])
    else:
        st = (plan.get("stories") or [{}])[0]
        mine = " ".join([plan.get("youtube_title", ""), st.get("headline", "")])
    mt = _tokens(mine)
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    errs = []
    for r in state.load()["runs"]:
        if r.get("created", "") < cutoff or r.get("title", "") == plan.get("youtube_title", ""):
            continue
        theirs = " ".join([r.get("title", "")] + [x.get("headline", "") for x in (r.get("stories") or [])[:1]])
        common = mt & _tokens(theirs)
        if len(common) >= 2:
            errs.append(f"repeat: shares {sorted(common)} with '{r.get('title', '')}' ({r.get('date')} {r.get('slot')}) "
                        f"– pick a different story (max once per 24 h) or, only for a hard new fact, set "
                        f"\"new_development\" to that fact")
    return errs[:2]


# ==================================================================================================
# Editorial system (upgrade 31 Dec 2026) – categories, formats, sources, German formatting.
# The `editorial` block in plan.json is optional for old plans: whatever the desk leaves out is
# filled from the candidate's pre-classification (ensure_editorial). What the desk DOES write must be
# valid. Nothing here changes rendering or publishing.
# ==================================================================================================
SOURCE_STATUS = {"offiziell", "bestätigt", "vorläufig", "prognose", "schätzung"}
QUALIFIERS = {"vorläufig": ("vorläufig", "ersten schätzung", "erste zahlen", "schnellschätzung", "nach ersten"),
              "prognose": ("prognose", "erwartet", "rechnet", "voraussichtlich", "soll", "dürfte", "könnte", "bis 20"),
              "schätzung": ("geschätzt", "schätzung", "rund", "etwa", "ungefähr", "laut schätz")}
COMPANY_CUES = ("ag", "se", "gmbh", "konzern", "inc", "group")
_NUM = re.compile(r"\d|null|eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|zwölf|zwanzig|hundert|tausend|"
                  r"million|milliard|prozent", re.I)


def _plan_text(plan: dict) -> str:
    parts = [plan.get("hook_voice", ""), plan.get("loop_line", ""), plan.get("headline", "")]
    for b in plan.get("beats") or []:
        parts += [b.get("voice", ""), b.get("big", ""), b.get("label", "")]
    for st in plan.get("stories") or []:
        parts += [st.get("voice", ""), st.get("headline", ""), st.get("subline", "")]
    return " ".join(p for p in parts if p)


def _bigs(plan: dict) -> list[str]:
    if plan.get("beats"):
        return [b.get("big", "") for b in plan["beats"]]
    return [st.get("headline", "") for st in plan.get("stories") or []]


def format_errors(plan: dict) -> list[str]:
    """German number/date formatting and English words in everything shown on screen or in titles."""
    errs = []
    fields = [plan.get(k, "") for k in ("hook_screen", "headline", "kicker", "youtube_title", "facebook_caption_line1",
                                        "hook_text")]
    fields += [b.get("big", "") for b in plan.get("beats") or []] + [b.get("label", "") for b in plan.get("beats") or []]
    for st in plan.get("stories") or []:
        fields += [st.get("headline", ""), st.get("subline", ""), st.get("kicker", "")]
    txt = " | ".join(f for f in fields if f)
    m = re.search(r"(?<![\d.,])\d{1,3},\d{3}(?![\d,])", txt)
    if m:
        errs.append(f"Zahlenformat: '{m.group(0)}' ist englisch – deutsch: Tausenderpunkt (1.000), Komma für Dezimalen (2,5)")
    m = re.search(r"(?<![\d.])\d+\.\d{1,2}\s?(%|prozent|mio|mrd|millionen|milliarden|euro|€)", txt, re.I)
    if m:
        errs.append(f"Zahlenformat: '{m.group(0)}' – im Deutschen Dezimalkomma (2,5 %)")
    m = re.search(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b", txt)
    if m:
        errs.append(f"Datumsformat: '{m.group(0)}' – deutsch: 31.12.2026 oder 31. Dezember 2026")
    m = re.search(r"\b(breaking|shocking|insane|must see|game changer|exclusive|update:)\b", txt, re.I)
    if m:
        errs.append(f"Englisch vermeiden: '{m.group(0)}' – deutsche Wörter verwenden (Eilmeldung, exklusiv …)")
    return errs


def editorial_warnings(plan: dict) -> list[str]:
    """Hints that never block a plan."""
    warns = []
    ed = plan.get("editorial") or {}
    title = (plan.get("youtube_title", "") + " " + plan.get("hook_screen", "")).lower()
    has_stat = any((s or {}).get("statistic") for s in ed.get("sources") or [])
    for sup in ("aller zeiten", "beispiellos", "historisch", "größte der welt", "der welt größte", "noch nie", "erstmals"):
        if sup in title and not has_stat:
            warns.append(f"Superlativ „{sup}“ im Titel: nur mit Beleg – nennen Sie die Quelle in editorial.sources (statistic)")
            break
    pillar = plan.get("pillar") or ((plan.get("stories") or [{}])[0].get("pillar"))
    if ed.get("primary") and pillar and pillar not in (ed.get("primary"), ed.get("secondary")):
        warns.append(f"pillar „{pillar}“ (Bildschirm) passt nicht zu editorial.primary „{ed['primary']}“ – meist gleich wählen")
    return warns


def editorial_errors(plan: dict) -> list[str]:
    from datetime import datetime
    from . import taxonomy
    errs = format_errors(plan)
    ed = plan.get("editorial")
    if ed is None:
        return errs
    if not isinstance(ed, dict):
        return errs + ["editorial: must be an object (see docs/EDITOR_GUIDE.md → Editorial system)"]
    cats, fmts, types = taxonomy.categories(), taxonomy.formats(), taxonomy.content_types()
    prim = ed.get("primary")
    if prim is not None and prim not in cats:
        errs.append(f"editorial.primary must be one of {cats}")
    if ed.get("secondary") not in (None, "") and ed.get("secondary") not in cats:
        errs.append("editorial.secondary must be a category of config/taxonomy.yaml (or leave it out)")
    if prim and ed.get("secondary") == prim:
        errs.append("editorial.secondary must differ from primary")
    sub = ed.get("subcategory")
    if prim in cats and sub and sub not in (taxonomy.tax()["categories"][prim].get("subcategories") or {}):
        errs.append(f"editorial.subcategory '{sub}' is not a subcategory of {prim} "
                    f"({', '.join(taxonomy.tax()['categories'][prim].get('subcategories') or {})})")
    if ed.get("content_type") and ed["content_type"] not in types:
        errs.append(f"editorial.content_type must be one of {types}")
    fmt = ed.get("format")
    if fmt and fmt not in fmts:
        errs.append(f"editorial.format must be one of {fmts}")
    srcs = ed.get("sources") or []
    if not isinstance(srcs, list):
        return errs + ["editorial.sources must be a list"]
    for i, s in enumerate(srcs):
        if not isinstance(s, dict) or not s.get("org") or not s.get("url"):
            errs.append(f"editorial.sources[{i}]: org and url are required")
            continue
        if s.get("status") and s["status"] not in SOURCE_STATUS:
            errs.append(f"editorial.sources[{i}].status must be one of {sorted(SOURCE_STATUS)}")
        if taxonomy.source_tier(s["url"]) == "unverified" or taxonomy.source_tier(s["org"]) == "unverified":
            errs.append(f"editorial.sources[{i}]: social media is never a source on its own ({s['org']})")
    text = _plan_text(plan).lower()
    for s in srcs:
        st = (s or {}).get("status")
        if st in QUALIFIERS and not any(q in text for q in QUALIFIERS[st]):
            errs.append(f"Quelle {s.get('org')}: Status „{st}“ – das muss auch gesagt werden "
                        f"(z. B. „{QUALIFIERS[st][0]}“); Prognosen/Schätzungen nie als feste Tatsache")
        years = [int(y) for y in re.findall(r"\b(19\d{2}|20\d{2})\b", str((s or {}).get("reference_period", "")))]
        if years and max(years) <= datetime.now().year - 2 and str(max(years)) not in text:
            errs.append(f"Quelle {s.get('org')}: Daten von {max(years)} – den Zeitraum im Text nennen, "
                        f"alte Zahlen nie als aktuelle Statistik zeigen")
    if fmt and fmt in fmts:
        need = taxonomy.tax()["formats"][fmt].get("requires") or []
        bigs = _bigs(plan)
        stat_srcs = [s for s in srcs if isinstance(s, dict) and s.get("statistic") and s.get("reference_period")]
        label = taxonomy.tax()["formats"][fmt]["label"]
        if "number_first" in need and not (_NUM.search(plan.get("hook_screen", "")) or (bigs and _NUM.search(bigs[0] or ""))):
            errs.append(f"{label}: die dominante Zahl gehört in hook_screen oder big von Beat 1")
        if "number" in need and not any(re.search(r"\d", b or "") for b in bigs):
            errs.append(f"{label}: mindestens eine Zahl als big")
        if "two_numbers" in need and sum(1 for b in bigs if re.search(r"\d", b or "")) < 2:
            errs.append(f"{label}: mindestens zwei Zahlen als big")
        if "statistic_source" in need and not stat_srcs:
            errs.append(f"{label}: editorial.sources braucht einen Eintrag mit statistic + reference_period (+ org, url)")
        if "research_source" in need and not any(taxonomy.source_tier(s.get("url")) in ("academic", "official") or
                                                 re.search(r"studie|journal|institut|universit", str(s.get("org", "")), re.I)
                                                 for s in srcs if isinstance(s, dict)):
            errs.append(f"{label}: eine Forschungsquelle (Institut, Fachjournal, Studie) in editorial.sources")
        if "why_it_matters" in need and len(str(ed.get("why_it_matters", "")).split()) < 4:
            errs.append(f"{label}: editorial.why_it_matters – ein Satz, warum das für DACH wichtig ist")
        if "company_entity" in need and not ed.get("company"):
            errs.append(f"{label}: editorial.company = Name des Unternehmens")
        if "country_chart" in need:
            ok = any((b.get("chart") or {}).get("type") == "bar" and len((b.get("chart") or {}).get("rows") or []) >= 2
                     for b in plan.get("beats") or [])
            if not ok:
                errs.append(f"{label}: ein chart vom Typ bar mit mindestens zwei Ländern (gleiche Einheit, gleicher Zeitraum)")
        if "year" in need and not re.search(r"\b(1\d{3}|20\d{2})\b", text):
            errs.append(f"{label}: die Jahreszahl gehört in voice oder big")
    return errs


def ensure_editorial(plan: dict, cdata: dict) -> dict:
    """Complete plan['editorial'] from the candidate's pre-classification and its articles (never overwrites
    what the desk wrote). Returns the compact record stored in state/runs for auditing and diversity."""
    from . import taxonomy
    ed = dict(plan.get("editorial") or {})
    cid = plan.get("candidate_id")
    if cid is None and plan.get("stories"):
        cid = plan["stories"][0].get("candidate_id")
    cands = cdata.get("candidates") or []
    cand = cands[cid] if isinstance(cid, int) and 0 <= cid < len(cands) else {}
    auto = cand.get("editorial")
    if not auto:
        arts = cand.get("articles") or []
        lead = arts[0] if arts else {}
        auto = taxonomy.classify(lead.get("title", "") or plan.get("headline", ""),
                                 " ".join(a.get("summary", "") for a in arts[:5]) + " " + _plan_text(plan),
                                 cand.get("regions"), [a.get("link", "") for a in arts])
    filled = []
    pillar = taxonomy.normalize_category(plan.get("pillar") or ((plan.get("stories") or [{}])[0].get("pillar")))
    defaults = {"primary": auto.get("primary") or pillar, "geo": auto.get("geo"), "evergreen": auto.get("evergreen", False)}
    desk_primary = ed.get("primary")
    if not desk_primary or desk_primary == defaults["primary"]:
        defaults.update(secondary=auto.get("secondary"), subcategory=auto.get("subcategory"),
                        content_type=auto.get("content_type"))
    elif desk_primary in taxonomy.categories():   # the desk decided differently: derive the rest from ITS category
        lead = ((cand.get("articles") or [{}])[0]).get("title", "") or plan.get("headline", "")
        defaults.update(subcategory=taxonomy.best_subcategory(desk_primary, lead, _plan_text(plan)),
                        content_type=taxonomy.DEFAULT_TYPE.get(desk_primary),
                        secondary=auto.get("primary") if auto.get("primary") != desk_primary else None)
    for k, v in defaults.items():
        if ed.get(k) in (None, "") and v not in (None, ""):
            ed[k] = v
            filled.append(k)
    if not ed.get("format"):
        ed["format"] = "NACHRICHT"
        ed["format_suggested"] = auto.get("format")
        filled.append("format")
    if ed.get("primary") and ed.get("secondary") == ed["primary"]:
        ed["secondary"] = None
    if not ed.get("subjects"):
        ed["subjects"] = (plan.get("entities") or (plan.get("stories") or [{}])[0].get("entities") or [])[:4]
    cover = []
    for a in cand.get("articles") or []:
        if a.get("aggregator"):
            continue
        cover.append({"org": a.get("source"), "url": a.get("link"), "published": a.get("published"),
                      "tier": taxonomy.source_tier(a.get("link"))})
    ed["coverage"] = cover[:8]
    if not ed.get("sources"):
        ed["sources"] = [{"org": c["org"], "url": c["url"], "published": c["published"],
                          "status": "bestätigt" if len(cover) >= 2 else "vorläufig"} for c in cover[:3]]
        filled.append("sources")
    ed["verification"] = (f"{len({c['org'].split(' ')[0].lower() for c in cover if c.get('org')})} unabhängige Medien"
                          if cover else "keine Quellenliste")
    ed["auto_filled"] = filled
    for k in ("newsworthiness", "source_quality", "editorial_score", "flags"):
        if auto.get(k) is not None:
            ed.setdefault(k, auto.get(k))
    plan["editorial"] = ed
    return ed


def load_plan(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ API fallback editor
def api_key() -> str | None:
    import os
    return os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_API_KEY")


def _api_call(system: str, messages: list[dict], model: str, max_tokens: int = 6000) -> str:
    import requests
    r = requests.post("https://api.anthropic.com/v1/messages",
                      headers={"x-api-key": api_key(), "anthropic-version": "2023-06-01",
                               "content-type": "application/json"},
                      json={"model": model, "max_tokens": max_tokens, "system": system, "messages": messages},
                      timeout=300)
    if r.status_code >= 400:
        raise RuntimeError(f"Anthropic API {r.status_code}: {r.text[:300]}")
    return "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text")


def _extract_json(text: str) -> dict:
    import re
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    return json.loads(text[text.find("{"): text.rfind("}") + 1])


def write_plan_via_api(queue_dir: Path) -> dict:
    """Fallback news desk (used only when the Claude scheduled task could not run, e.g. usage
    limit): the same editorial brief (docs/EDITOR_GUIDE.md) sent to the Anthropic API."""
    from .config import ROOT
    guide = (ROOT / "docs" / "EDITOR_GUIDE.md").read_text(encoding="utf-8")
    # comment handling is not part of the fallback
    if "## Step 0" in guide:
        a = guide.index("## Step 0")
        b = guide.index("## ", a + 5)
        guide = guide[:a] + guide[b:]
    perf = ROOT / "state" / "performance.md"
    cdata = json.loads((queue_dir / "candidates.json").read_text(encoding="utf-8"))
    model = settings()["editorial"].get("api_model", "claude-sonnet-5-5")
    system = (guide + "\n\nYou write ONLY the plan.json content. Output a single valid JSON object, nothing else. "
              "Include hook_voice.")
    fmt = cdata.get("slot", {}).get("format", "headlines")
    user = (("THIS SLOT USES THE FOKUS FORMAT (format=single) – write the FOKUS plan.json.\n\n" if fmt == "single"
             else "THIS SLOT USES THE HEADLINE FORMAT (4 stories).\n\n") +
            "candidates.json:\n" + json.dumps(cdata, ensure_ascii=False)[:120_000] +
            ("\n\nstate/performance.md:\n" + perf.read_text(encoding="utf-8")[:6000] if perf.exists() else ""))
    messages = [{"role": "user", "content": user}]
    last = ""
    for _ in range(3):
        raw = _api_call(system, messages, model)
        try:
            plan = _extract_json(raw)
            errs = validate(plan, len(cdata["candidates"]))
        except Exception as e:
            errs = [f"invalid JSON: {e}"]
        if not errs:
            (queue_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
            return plan
        last = "; ".join(errs)
        print("  api plan retry:", last)
        messages += [{"role": "assistant", "content": raw},
                     {"role": "user", "content": "Fix these problems and output the complete JSON again: " + last}]
    raise RuntimeError("API editor failed: " + last)
