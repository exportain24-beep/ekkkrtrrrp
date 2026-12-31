"""Tests for the editorial upgrade (31 Dec 2026): taxonomy, classification, sources, formats,
diversity and backward compatibility.   Run:  python -m unittest discover -s tests -v"""
from __future__ import annotations

import glob
import json
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from eilblick import editor, feeds, taxonomy  # noqa: E402
from eilblick.taxonomy import _hit, classify  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class Taxonomy(unittest.TestCase):
    def test_22_categories_with_subcategories(self):
        cats = taxonomy.categories()
        self.assertEqual(len(cats), 22)
        for c in ["WELT", "WIRTSCHAFT", "UNTERNEHMEN", "FINANZEN", "POLITIK", "TECHNOLOGIE", "WISSENSCHAFT", "UMWELT",
                  "GESELLSCHAFT", "ARBEIT", "BILDUNG", "GESUNDHEIT", "REISEN", "GEOGRAFIE", "AUTOMOBIL", "MOBILITÄT",
                  "SPORT", "UNTERHALTUNG", "GESCHICHTE", "INFRASTRUKTUR", "IMMOBILIEN", "WISSEN"]:
            self.assertIn(c, cats)
            self.assertGreaterEqual(len(taxonomy.tax()["categories"][c]["subcategories"]), 7, c)

    def test_12_formats_plus_standard(self):
        f = taxonomy.formats()
        for x in ["STATISTIK_DES_TAGES", "WELT_IM_UEBERBLICK", "UNTERNEHMEN_IM_FOKUS", "ZAHLEN_UND_FAKTEN",
                  "LAENDERVERGLEICH", "TECHNOLOGIE_UPDATE", "WISSENSCHAFT_ENTDECKT", "GESCHICHTE_IN_ZAHLEN",
                  "WELTREKORDE", "WIRTSCHAFT_KURZ_ERKLAERT", "GESELLSCHAFT_IM_WANDEL", "BRANCHEN_UPDATE", "NACHRICHT"]:
            self.assertIn(x, f)

    def test_legacy_categories_kept(self):
        for old in ("POLITIK", "WIRTSCHAFT", "WELT", "TECHNOLOGIE"):
            self.assertEqual(taxonomy.normalize_category(old), old)
            self.assertIn(old, editor.PILLARS)
        self.assertIsNone(taxonomy.normalize_category("NACHRICHTEN"))
        self.assertEqual(taxonomy.normalize_category("mobilitaet"), "MOBILITÄT")


class Matching(unittest.TestCase):
    def test_word_boundaries(self):
        self.assertTrue(_hit("bahn", "die bahn streikt"))
        self.assertFalse(_hit("bahn", "die autobahn ist frei"))
        self.assertTrue(_hit("=ki", "neue ki von google"))
        self.assertFalse(_hit("=ki", "kiel und kiew"))
        self.assertFalse(_hit("=uni", "die union streitet"))
        self.assertFalse(_hit("=bär", "bärbel bas plant"))
        self.assertFalse(_hit("=bayer", "fc bayern gewinnt"))
        self.assertTrue(_hit("minister", "arbeitsministerin bas"))          # compound ending
        self.assertFalse(_hit("<übernahme", "afd-regierungsübernahme"))      # but not where marked


class Classification(unittest.TestCase):
    def check(self, title, body, primary, secondary=None, ctype=None):
        c = classify(title, body)
        self.assertEqual(c["primary"], primary, (title, c["scores"]))
        if secondary:
            self.assertEqual(c["secondary"], secondary, (title, c["scores"]))
        if ctype:
            self.assertEqual(c["content_type"], ctype, title)
        return c

    # the four examples of the brief
    def test_tesla_revenue(self):
        self.check("Tesla meldet Rekordumsatz im dritten Quartal",
                   "Der Elektroautobauer Tesla hat im dritten Quartal mehr Umsatz gemacht als erwartet.",
                   "UNTERNEHMEN", "AUTOMOBIL", "BUSINESS_STATISTICS")

    def test_european_inflation(self):
        self.check("Inflation in der Eurozone sinkt auf 2,1 Prozent",
                   "Die Verbraucherpreise im Euroraum steigen laut Eurostat langsamer. Die EZB dürfte die Zinsen halten.",
                   "WIRTSCHAFT", "FINANZEN", "ECONOMIC_STATISTICS")

    def test_ai_breakthrough(self):
        self.check("Durchbruch bei KI: Neues Sprachmodell löst Mathe-Aufgaben",
                   "Forscher haben ein KI-Modell vorgestellt, das erstmals Aufgaben auf Spitzenniveau löst.",
                   "TECHNOLOGIE", "WISSENSCHAFT", "TECHNOLOGY_DISCOVERY")

    def test_global_population(self):
        self.check("Weltbevölkerung wächst auf 8,3 Milliarden Menschen",
                   "Laut Vereinten Nationen leben so viele Menschen auf der Erde wie nie. Indien ist das bevölkerungsreichste Land.",
                   "GESELLSCHAFT", "GEOGRAFIE", "POPULATION_STATISTICS")

    # context, not single keywords
    def test_regierungsuebernahme_is_not_a_takeover(self):
        self.check("Pistorius ließ geheimen Bundeswehrplan vor AfD-Regierungsübernahme abholen",
                   "Verteidigungsminister Pistorius sicherte die Unterlagen in Sachsen-Anhalt.", "POLITIK")

    def test_real_takeover(self):
        self.check("Rheinmetall übernimmt Werft für zwei Milliarden Euro", "Der Konzern kauft die Marinesparte.",
                   "UNTERNEHMEN", ctype="CORPORATE_DEVELOPMENT")

    def test_fuel_prices_are_economy(self):
        self.check("So teuer könnten Diesel und Benzin nach Silvester werden",
                   "An den Tankstellen steigen die Spritpreise, weil der CO2-Preis steigt.", "WIRTSCHAFT")

    def test_more_categories(self):
        cases = [
            ("Bayern gewinnt gegen Dortmund", "Der FC Bayern hat das Topspiel der Bundesliga gewonnen.", "SPORT"),
            ("Bahnstreik legt Fernverkehr lahm", "Die Deutsche Bahn erwartet Zugausfälle.", "MOBILITÄT"),
            ("Mieten in Großstädten steigen um acht Prozent", "Die Mietpreisbremse greift kaum.", "IMMOBILIEN"),
            ("Arbeitslosenzahl steigt über drei Millionen", "Die Bundesagentur für Arbeit meldet mehr Arbeitslose.", "ARBEIT"),
            ("Hochwasser in Österreich: Pegel steigen", "Starkregen lässt Flüsse in Tirol über die Ufer treten.", "UMWELT"),
            ("Lawine in Indien verschüttet Dorf", "Massive Schneefälle in Kaschmir.", "UMWELT"),
            ("Haftbefehl wegen Mordes gegen Bewohner", "Die Staatsanwaltschaft ermittelt nach dem Hauseinsturz.", "GESELLSCHAFT"),
            ("Bundestag beschließt Rentenpaket", "Das Rentenniveau bleibt bei 48 Prozent.", "POLITIK"),
            ("Russland greift Kiew mit Drohnen an", "Die Ukraine meldet Tote, die Waffenruhe wackelt.", "WELT"),
            ("Krankenkassen erhöhen Zusatzbeitrag", "Versicherte zahlen 2027 mehr, sagt der Gesundheitsminister.", "GESUNDHEIT"),
            ("Lehrermangel: 25.000 Stellen an Schulen unbesetzt", "Die Kultusminister schlagen Alarm.", "BILDUNG"),
            ("Weltrekord: Längste Pizza der Welt gebacken", "Guinness bestätigt den Rekord.", "WISSEN"),
            ("Archäologen finden römisches Lager", "Bei Ausgrabungen entdeckten Forscher Reste aus der Antike.", "WISSENSCHAFT"),
            ("Netflix startet neue Serie von Tom Tykwer", "Der Film-Regisseur dreht für den Streamingdienst.", "UNTERHALTUNG"),
            ("Zahl der Neuzulassungen von E-Autos steigt", "Das Kraftfahrt-Bundesamt meldet mehr Elektroautos.", "AUTOMOBIL"),
            ("Brückensanierung: Großprojekt kostet Milliarden", "Die marode Brücke wird ersetzt.", "INFRASTRUKTUR"),
            ("Tourismus-Rekord in Österreich", "Mehr Übernachtungen von Urlaubern in Hotels als je zuvor.", "REISEN"),
            ("DAX schließt auf Rekordhoch", "Anleger an der Börse setzen auf Aktien von Banken.", "FINANZEN"),
            ("80 Jahre nach Kriegsende: Gedenken in Berlin", "Zeitzeugen erinnern an den Zweiten Weltkrieg.", "GESCHICHTE"),
        ]
        for t, b, want in cases:
            with self.subTest(t):
                self.assertEqual(classify(t, b)["primary"], want, (t, classify(t, b)["scores"]))

    def test_accidents_are_not_travel_or_industry(self):
        for t, b in [("Reisebus stürzt in der Türkei Abhang hinunter - 23 Tote", "Die Urlauber waren auf dem Weg zum Hotel."),
                     ("Hagel verursacht sieben schwere Unfälle auf Autobahn", "Mindestens 20 Verletzte, die A7 ist gesperrt.")]:
            c = classify(t, b)
            self.assertEqual(c["primary"], "GESELLSCHAFT", (t, c["scores"]))
            self.assertNotEqual(c["format"], "BRANCHEN_UPDATE")

    def test_no_guess_without_subject(self):
        c = classify("Was jetzt kommt", "Ein kurzer Text ohne klares Thema.")
        self.assertIsNone(c["primary"])
        self.assertEqual(c["confidence"], "niedrig")

    def test_all_fields(self):
        c = classify("Inflation in Deutschland sinkt", "Destatis meldet 2,1 Prozent.", ["DE"])
        for k in ("primary", "secondary", "subcategory", "content_type", "format", "geo", "evergreen", "confidence"):
            self.assertIn(k, c)
        self.assertEqual(c["geo"]["scope"], "DACH")
        self.assertEqual(c["subcategory"], "inflation")
        self.assertEqual(c["format"], "STATISTIK_DES_TAGES")
        self.assertFalse(c["evergreen"])


class Sources(unittest.TestCase):
    def test_tiers(self):
        self.assertEqual(taxonomy.source_tier("https://www.destatis.de/DE/Presse/x.html"), "official")
        self.assertEqual(taxonomy.source_tier("Eurostat"), "official")
        self.assertEqual(taxonomy.source_tier("https://www.nature.com/articles/abc"), "academic")
        self.assertEqual(taxonomy.source_tier("https://www.tagesschau.de/inland/x.html"), "media")
        self.assertEqual(taxonomy.source_tier("tagesschau"), "media")
        self.assertEqual(taxonomy.source_tier("https://x.com/someone/status/1"), "unverified")
        self.assertTrue(taxonomy.unverified_claim("Ein Video kursiert auf TikTok"))


def _single_plan(**extra):
    p = {"format": "single", "candidate_id": 0, "pillar": "WIRTSCHAFT", "region": "DE", "kicker": "INFLATION",
         "hook_screen": "2,1 PROZENT", "hook_voice": "Inflation sinkt auf zwei Komma eins Prozent.",
         "beats": [{"voice": "Die Preise steigen langsamer.", "big": "2,1 %", "label": "Inflation im November"},
                   {"voice": "Energie wird billiger.", "big": "−3 %", "label": "Energiepreise"},
                   {"voice": "Lebensmittel bleiben teuer.", "big": "+2 %", "label": "Lebensmittel"}],
         "loop_line": "Und was heißt das für Ihr Geld?", "headline": "Inflation sinkt", "entities": ["Destatis", "EZB"]}
    p.update(extra)
    return p


class PlanValidation(unittest.TestCase):
    def test_old_plans_without_editorial_still_valid(self):
        plans = sorted(glob.glob(os.path.join(ROOT, "queue", "*", "plan.json")))
        for f in plans:
            with self.subTest(f):
                p = _load(f)
                self.assertEqual(editor.editorial_errors(p), [])

    def test_ensure_editorial_fills_and_keeps_desk_values(self):
        for f in sorted(glob.glob(os.path.join(ROOT, "queue", "*", "plan.json")))[-5:]:
            p = _load(f)
            c = json.load(open(f.replace("plan.json", "candidates.json"), encoding="utf-8"))
            p["editorial"] = {"primary": "WISSEN"}
            ed = editor.ensure_editorial(p, c)
            self.assertEqual(ed["primary"], "WISSEN")                    # never overwritten
            self.assertTrue(ed["sources"] and ed["sources"][0]["url"])   # source references retained
            self.assertIn("unabhängige Medien", ed["verification"])
            self.assertEqual(editor.editorial_errors(p), [])

    def test_invalid_values(self):
        e = editor.editorial_errors(_single_plan(editorial={"primary": "KLATSCH", "format": "LISTICLE"}))
        self.assertTrue(any("primary" in x for x in e))
        self.assertTrue(any("format" in x for x in e))
        e = editor.editorial_errors(_single_plan(editorial={"primary": "WIRTSCHAFT", "subcategory": "fussball"}))
        self.assertTrue(any("subcategory" in x for x in e))

    def test_statistic_format_needs_source(self):
        p = _single_plan(editorial={"primary": "WIRTSCHAFT", "format": "STATISTIK_DES_TAGES"})
        self.assertTrue(any("statistic" in x for x in editor.editorial_errors(p)))
        p["editorial"]["sources"] = [{"org": "Destatis", "url": "https://www.destatis.de/x", "published": "2026-12-30",
                                      "reference_period": "November 2026", "statistic": "Inflationsrate 2,1 %",
                                      "status": "offiziell"}]
        self.assertEqual(editor.editorial_errors(p), [])

    def test_forecast_must_be_called_forecast(self):
        src = {"org": "ifo", "url": "https://www.ifo.de/x", "reference_period": "2027", "statistic": "BIP +0,8 %",
               "status": "prognose"}
        p = _single_plan(editorial={"primary": "WIRTSCHAFT", "sources": [src]})
        self.assertTrue(any("prognose" in x.lower() for x in editor.editorial_errors(p)))
        p["beats"][0]["voice"] = "Die Wirtschaft soll laut Prognose um null Komma acht Prozent wachsen."
        self.assertEqual(editor.editorial_errors(p), [])

    def test_old_figures_need_their_year(self):
        src = {"org": "OECD", "url": "https://www.oecd.org/x", "reference_period": "2022", "statistic": "x",
               "status": "offiziell"}
        p = _single_plan(editorial={"primary": "WIRTSCHAFT", "sources": [src]})
        self.assertTrue(any("2022" in x for x in editor.editorial_errors(p)))

    def test_social_media_never_a_source(self):
        p = _single_plan(editorial={"primary": "WIRTSCHAFT", "sources": [{"org": "X-Post", "url": "https://x.com/a/1"}]})
        self.assertTrue(any("social media" in x for x in editor.editorial_errors(p)))

    def test_country_comparison_needs_chart(self):
        p = _single_plan(editorial={"primary": "WIRTSCHAFT", "format": "LAENDERVERGLEICH", "sources": [
            {"org": "Eurostat", "url": "https://ec.europa.eu/eurostat/x", "reference_period": "2025", "statistic": "BIP"}]})
        self.assertTrue(any("chart" in x for x in editor.editorial_errors(p)))
        p["beats"][0]["chart"] = {"type": "bar", "unit": "%", "rows": [["Deutschland", 2.1], ["Österreich", 3.0]]}
        self.assertFalse(any("chart" in x for x in editor.editorial_errors(p)))

    def test_german_number_format(self):
        self.assertTrue(editor.format_errors(_single_plan(headline="Inflation bei 2.5 %")))
        self.assertTrue(editor.format_errors(_single_plan(hook_screen="10,000 JOBS")))
        self.assertTrue(editor.format_errors(_single_plan(youtube_title="Breaking: Merz tritt zurück")))
        self.assertEqual(editor.format_errors(_single_plan(headline="Inflation bei 2,5 %", hook_screen="10.000 JOBS")), [])

    def test_all_categories_valid_pillars(self):
        for c in taxonomy.categories():
            self.assertIn(c, editor.PILLARS)


class Diversity(unittest.TestCase):
    def runs(self, cats, now):
        return [{"created": (now - timedelta(hours=i + 1)).isoformat(), "title": f"Video {i}",
                 "stories": [{"headline": "x", "pillar": c}], "editorial": {"primary": c, "subjects": ["Trump"]}}
                for i, c in enumerate(cats)]

    def test_dominant_category_penalised_and_breaking_exempt(self):
        now = datetime.now(timezone.utc)
        mix = taxonomy.recent_mix(now=now, runs=self.runs(["POLITIK"] * 7 + ["WELT", "SPORT", "UMWELT"], now))
        self.assertEqual(mix["categories"]["POLITIK"], 7)
        cls = {"primary": "POLITIK"}
        small = {"outlets": ["a", "b"], "articles": [{"title": "Merz plant Reform"}]}
        pen, why = taxonomy.diversity_penalty(cls, small, mix)
        self.assertGreater(pen, 0)
        self.assertIn("POLITIK", why)
        big = {"outlets": list("abcdefg"), "articles": [{"title": "Merz tritt zurück"}]}
        self.assertEqual(taxonomy.diversity_penalty(cls, big, mix)[0], 0.0)
        self.assertEqual(taxonomy.diversity_penalty({"primary": "WISSENSCHAFT"}, small, mix)[0], 0.0)
        # the same main subject again
        pen2, why2 = taxonomy.diversity_penalty({"primary": "SPORT"}, {"outlets": ["a"], "articles": [{"title": "Trump droht"}]}, mix)
        self.assertGreater(pen2, 0)
        self.assertIn("Trump", why2)

    def test_legacy_runs_are_counted(self):
        now = datetime.now(timezone.utc)
        runs = [{"created": now.isoformat(), "title": "Merz bittet um Geduld", "stories": [{"headline": "x", "pillar": "POLITIK"}]}]
        self.assertEqual(taxonomy.recent_mix(now=now, runs=runs)["categories"], {"POLITIK": 1})


class Ranking(unittest.TestCase):
    def test_editorial_score_bounds_and_roundtrip(self):
        f = sorted(glob.glob(os.path.join(ROOT, "queue", "*", "candidates.json")))[-1]
        cands = _load(f)["candidates"]
        mix = {"window_hours": 72, "videos": 0, "categories": {}, "subcategories": {}, "formats": {}, "subjects": {},
               "countries": {}}
        for c in cands[:10]:
            a = taxonomy.annotate(c, mix, [])
            self.assertTrue(0 <= a["editorial_score"] <= 100)
            self.assertLessEqual(abs(a["score_adjustment"]), 2.5 + 2.0)     # never overrides popularity
            c["editorial"] = a
            s = feeds.story_from_dict(c)
            self.assertEqual(feeds.story_to_dict(s, 0)["editorial"]["primary"], a["primary"])

    def test_duplicate_detection_still_clusters(self):
        mk = lambda src, t: feeds.Article(src, "DE", 1.0, t, t, "https://x.de/" + src, None)
        arts = [mk("tagesschau", "Bundestag beschließt neues Rentenpaket mit Haltelinie"),
                mk("SPIEGEL", "Rentenpaket: Bundestag beschließt Haltelinie für die Rente"),
                mk("ZEIT", "Erdbeben erschüttert Japan")]
        for a in arts:
            a.tokens = feeds.tokenize(a.title + " " + a.title + " " + a.summary)
        stories = feeds.cluster(arts)
        self.assertEqual(len(stories), 2)


if __name__ == "__main__":
    unittest.main()
