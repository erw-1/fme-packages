"""Run with python test_normalizer.py or fme.exe python test_normalizer.py."""
from pathlib import Path
import csv
import json
import unittest
import base64
import re
import html
import xml.etree.ElementTree as ET

from normalizer import Rules, DEFAULTS

try:
    import fmeobjects as fm
except ModuleNotFoundError:
    fm = None
if fm is not None:
    from caller import process, settings


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
FMX = PROJECT / "AttributeNameNormalizer.fmx"


class Names(unittest.TestCase):
    def test_examples(self):
        for old, expected in [
            ("  Album title  ", "album_title"), ("Durée (s)", "duree_s"),
            ("N°    de piste", "n_de_piste"), ("Cœur d'album", "coeur_dalbum"),
            ("anne\u0301e\tde sortie (%)", "annee_de_sortie"), ("Straße", "strasse"),
            ("Łódź 2026", "lodz_2026"), ("東京 2", "東京_2"),
            ("field_01", "field_01"), ("Artist\u00a0/ Band", "artist_band")]:
            with self.subTest(old=old):
                self.assertEqual(Rules().normalize(old), expected)

    def test_settings(self):
        for options, expected in [
            (dict(TRIM="No"), "_annee_de_sortie_"),
            (dict(SPACES="Keep"), "annee  de sortie"),
            (dict(SPACES="Remove"), "anneedesortie"),
            (dict(SEPARATOR="-"), "annee-de-sortie"),
            (dict(SEPARATOR="X"), "anneeXdeXsortie"),
            (dict(ACCENTS="No"), "année_de_sortie"),
            (dict(SPECIAL="Keep"), "annee_de_sortie!"),
            (dict(CASE="Uppercase"), "ANNEE_DE_SORTIE")]:
            with self.subTest(options=options):
                self.assertEqual(Rules(**options).normalize(" Année  de Sortie! "), expected)

    def test_change_case(self):
        for case, expected in [
            ("Uppercase", "ALBUM_TITLE"), ("Lowercase", "album_title"),
            ("Title", "Album_title"), ("FullTitle", "Album_Title")]:
            with self.subTest(case=case):
                self.assertEqual(Rules(CASE=case).normalize("  aLBUM tITLE  "), expected)
        self.assertEqual(Rules(CASE="Title", SPACES="Keep").normalize("ÉTÉ EN VILLE"), "Ete en ville")
        self.assertEqual(Rules(CASE="FullTitle", ACCENTS="No", SEPARATOR="-")
                         .normalize("e\u0301te\u0301\ten VILLE"), "Été-En-Ville")
        self.assertEqual(Rules(CASE="FullTitle", SPACES="Remove").normalize("album title"), "AlbumTitle")
        self.assertEqual(Rules(CASE="FullTitle", SPECIAL="Replace", SYMBOL="/")
                         .normalize("album:TITLE"), "Album/Title")
        self.assertEqual(Rules(CASE="Title").normalize("AlbumTitle"), "Albumtitle")
        with self.assertRaises(ValueError):
            Rules(CASE="FullTitle").plan(["album title", "ALBUM TITLE"])

    def test_symbols(self):
        self.assertEqual(Rules(SPECIAL="Replace").normalize("Artist / Band"), "artist_band")
        self.assertEqual(Rules(SPECIAL="Replace", SYMBOL="-").normalize("A//B"), "a-b")
        self.assertEqual(Rules(SEPARATOR="__").normalize("A  B"), "a__b")
        self.assertEqual(Rules(SEPARATOR="x").normalize("XX X"), "xxxx")
        self.assertEqual(Rules(COLLAPSE="No").normalize("a___b"), "a___b")
        self.assertEqual(Rules(SYMBOL=" ", SPECIAL="Replace").normalize("A/B"), "a b")

    def test_replacements(self):
        rules = Rules(PAIRS=(("&", " and "), ("%", " percent"), ("!", "")))
        self.assertEqual(rules.normalize("A&B 10%!"), "a_and_b_10_percent")
        self.assertEqual(Rules(PAIRS=(("A", "B"), ("B", "C"))).normalize("Aa"), "ca")
        with self.assertRaises(ValueError):
            Rules(PAIRS=(("", "x"),))

    def test_reserved_and_empty(self):
        for names in [["Café", "cafe"], ["!!!"], ["FME Type"], ["a", "A"],
                      ["\u200b"], ["_ann_mapping{0}.original"]]:
            with self.assertRaises(ValueError):
                Rules(REPORT="Yes").plan(names)
        self.assertEqual(Rules().plan(["FME_type", "songs{0}.Name", "multi_reader_id"]), ())
        with self.assertRaises(ValueError):
            Rules(SPECIAL="Keep", PAIRS=(("A", "Songs{0}"),)).plan(["A"])

    def test_scope_and_cache(self):
        only = Rules(SCOPE="Only", FIELDS=["Album title"])
        names = ["Album title", "Artist ID"]
        result = only.plan(names)
        self.assertEqual(result, (("Album title", "album_title"),))
        self.assertIs(result, only.plan(reversed(names)))
        self.assertEqual(only.plan(["Artist ID"]), ())
        with self.assertRaises(ValueError):
            only.plan(["Album title", "album_title"])
        with self.assertRaises(ValueError):
            Rules(SCOPE="Only")
        self.assertEqual(Rules(SCOPE="Except", FIELDS=["album_title"], DUPES="Suffix")
                         .plan(["Album Title", "album_title"]), (("Album Title", "album_title_2"),))

    def test_length_and_collisions(self):
        rules = Rules(DUPES="Suffix")
        names = ["É", "e_2", "e", "E"]
        self.assertEqual(rules.plan(names), rules.plan(names[::-1]))
        self.assertEqual(dict(rules.plan(names)), {"e": "e", "e_2": "e_2", "E": "e_3", "É": "e_4"})
        self.assertEqual(Rules(DIGIT="Yes", LIMIT="4").normalize("2026 singles"), "_202")
        titles = ["Track title", "Track time", "Track text"]
        result = dict(Rules(DUPES="Suffix", LIMIT="5").plan(titles))
        self.assertEqual(set(result.values()), {"track", "tra_2", "tra_3"})
        with self.assertRaises(ValueError):
            Rules(DUPES="Suffix", LIMIT="2").plan(titles)
        for limit in ("-1", "3.7", "NaN"):
            with self.assertRaises(ValueError):
                Rules(LIMIT=limit)

    def test_csv(self):
        def read(name):
            with (PROJECT / "examples" / name).open(encoding="utf-8-sig", newline="") as stream:
                return list(csv.reader(stream))
        header, *rows = read("input.csv")
        self.assertEqual([[Rules().normalize(s) for s in header], *rows], read("expected.csv"))


class Package(unittest.TestCase):
    def test_description(self):
        text = FMX.read_text(encoding="utf-8")
        description = html.unescape(re.search(r'^#!   DESCRIPTION="(.*)"$', text, re.M)[1])
        # Without a final newline, Workbench splits a single line at each comma.
        self.assertTrue(description.endswith("\n"))
        sentence = description.rstrip("\n")
        self.assertNotIn("\n", sentence)
        self.assertIn("diacritics, whitespace,", sentence)
        self.assertIn("\n# " + sentence + "\n# \n# TRANSFORMER_END", text)

    def test_usage_matches_dialog(self):
        text = FMX.read_text(encoding="utf-8")
        form = json.loads(base64.b64decode(re.search('FORM="([^"]+)', text)[1]))
        usage = html.unescape(re.search(r'^#!   USAGE="(.*)"$', text, re.M)[1])
        doc = ET.fromstring("<root>" + usage + "</root>")
        self.assertIn("Dur\u00e9e (s)", usage)
        self.assertNotIn("\ufffd", usage)
        self.assertEqual([heading.text for heading in doc.findall("h3")],
                         [group["prompt"] for group in form["parameters"]])
        labels = []
        for group in form["parameters"]:
            for field in group["parameters"]:
                if field["name"] == "FIELDS":  # Covered by Apply To.
                    continue
                columns = field.get("columns", [field])
                labels.append(" / ".join(c["prompt"].rstrip(":") for c in columns))
        entries = doc.findall("ul/li/b")
        self.assertEqual([b.text for b in entries], labels)
        self.assertNotIn("Transformer Name", usage)
        self.assertIn("All Attributes, Selected Attributes or All Except Selected.", usage)
        for entry in entries:
            self.assertTrue((entry.tail or "").startswith(": "), entry.text)

    def test_form_and_source(self):
        text = FMX.read_text(encoding="utf-8")
        form = json.loads(base64.b64decode(re.search('FORM="([^"]+)', text)[1]))
        fields = {p["name"]: p for g in form["parameters"] for p in g["parameters"]}
        self.assertEqual(fields.keys(), DEFAULTS.keys())
        self.assertNotIn("STYLE", json.dumps(form))
        choices = fields["CASE"]["choiceSettings"]["choices"]
        self.assertEqual([(o["display"], o["value"]) for o in choices], [
            ("UPPERCASE", "Uppercase"), ("lowercase", "Lowercase"),
            ("Title case", "Title"), ("Full Title Case", "FullTitle")])
        for key in ("FIELDS", "REPORT", "SEPARATOR", "SYMBOL"):
            self.assertEqual(fields[key]["visibility"]["if"][0]["then"], "visibleDisabled")
        for key, parent in (("SEPARATOR", "SPACES"), ("SYMBOL", "SPECIAL")):
            condition = fields[key]["visibility"]["if"][0]
            self.assertEqual(condition["$not"]["$equals"], {"parameter": parent, "value": "Replace"})
        for key, default in DEFAULTS.items():
            if isinstance(default, str):
                self.assertEqual(fields[key]["defaultValue"], default)
        encoded = html.unescape(re.search('PARM_NAME="PYTHONSOURCE" PARM_VALUE="([^"]+)"', text)[1])
        self.assertIn("SOURCE_CODE { " + encoded + " }", text)
        literals = dict(space=" ", lf="\n", openparen="(", closeparen=")", comma=",",
                        quote='"', apos="'", lt="<", gt=">", at="@")
        def char(match):
            token = match[1]
            return literals[token] if token in literals else chr(int(token[1:], 16))
        embedded = re.sub("<([^<>]+)>", char, encoded)
        core = (HERE / "normalizer.py").read_text(encoding="utf-8")
        adapter = (HERE / "caller.py").read_text(encoding="utf-8")
        adapter = adapter.replace("from normalizer import DEFAULTS, Rules\n\n", "")
        self.assertEqual(embedded.strip(), core.rstrip() + "\n\n\n" + adapter.strip())


@unittest.skipIf(fm is None, "Run with FME Python for feature tests")
class Features(unittest.TestCase):
    def test_settings(self):
        cfg = {"Example_" + key: value for key, value in DEFAULTS.items() if isinstance(value, str)}
        cfg.update(Example_SCOPE="Only", Example_FIELDS="Album<space>title Dur<u00e9>e",
                   Example_PAIRS="<amp> <space>and<space> <u0025> pct")
        r = settings("Example_PythonCaller", cfg)
        self.assertEqual(r.fields, {"Album title", "Durée"})
        self.assertEqual(r.normalize("A&B%"), "a_and_bpct")

    def test_preview_and_rejection(self):
        f = fm.FMEFeature()
        f.setAttribute("Café", 1)
        f.setAttribute("cafe", 2)
        with self.assertRaises(ValueError):
            process(f, Rules())
        self.assertEqual([f.getAttribute("Café"), f.getAttribute("cafe")], [1, 2])
        process(f, Rules(MODE="Preview", DUPES="Suffix"))
        self.assertEqual(f.getAttribute("Café"), 1)
        self.assertEqual(f.getAttribute("_ann_mapping{0}.normalized"), "cafe_2")
        self.assertTrue(f.isAttributeMissing("cafe_2"))

    def test_feature(self):
        f = fm.FMEFeature()
        f.setAttribute("Artiste", "Zoë")
        f.setAttribute("fme_feature_type", "Albums")
        f.setAttribute("Liste{0}.Artiste", "Zoë")
        f.setAttribute("N°", 123)
        f.setAttribute("Pochette", bytes([0, 100, 255]))
        f.setAttribute("Vide ", "")
        f.setAttributeNullWithType("Année", fm.FME_ATTR_INT32)
        f.setGeometry(fm.FMEPoint(1, 2, 3))
        process(f, Rules(REPORT="Yes"))
        self.assertEqual(f.getAttribute("artiste"), "Zoë")
        self.assertEqual(f.getAttribute("fme_feature_type"), "Albums")
        self.assertEqual(f.getAttribute("Liste{0}.Artiste"), "Zoë")
        self.assertEqual(f.getAttribute("n"), 123)
        self.assertEqual(f.getAttribute("pochette"), bytes([0, 100, 255]))
        self.assertTrue(f.isAttributeNull("annee"))
        self.assertEqual(f.getAttributeType("annee"), fm.FME_ATTR_INT32)
        self.assertEqual(f.getAttribute("vide"), "")
        self.assertEqual(f.getAllCoordinates(), [(1, 2, 3)])
        self.assertEqual(f.getAttribute("_ann_mapping{0}.original"), "Année")
        self.assertEqual(f.getAttribute("_ann_mapping{0}.normalized"), "annee")


if __name__ == "__main__":
    unittest.main(argv=["test_normalizer"], verbosity=2)
