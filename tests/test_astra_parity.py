import os
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "fixtures/astra/parity"
# The pilot folder is the checkout's name plus "-context", under the home folder; NZW_PILOT_DIR overrides it.
PILOT = Path(os.getenv("NZW_PILOT_DIR", Path.home() / (ROOT.name + "-context") / "pilot")) / "xml"
TE_REO = next(PILOT.glob("act_public_2016_17_*.xml"), None)
TREATY = next(PILOT.glob("act_public_1975_114_*.xml"), None)
AWA = next(PILOT.glob("act_public_2017_7_*.xml"), None)
sys.path.insert(0, str(ROOT / "tools"))
from nzlaw.parity import analyse, label, prose_mi, scan


def mutate(root, change):
    node = root.find(".//body//label-para")
    parent = {child: e for e in root.iter() for child in e}
    if change == "delete":
        parent[node].remove(node)
    elif change == "renumber":
        node.find("label").text = "XX"
    elif change == "heading":
        first = root.find(".//body//prov")
        first.remove(first.find("heading"))
    return analyse(root)["findings"]


class ParityTests(unittest.TestCase):
    def test_prose(self):
        self.assertFalse(prose_mi("The Minister must consult with iwi and hapū on any "
                                  "proposed change to the operation of this section in Aotearoa."))
        self.assertTrue(scan(FIX / "articles.xml")["heuristic"])
        self.assertIn("schedule 1 articles", scan(FIX / "articles.xml")["pairs"])

    def test_structure(self):
        source = FIX / "section.xml"
        self.assertFalse(scan(source)["findings"])
        for change in ("delete", "renumber", "heading"):
            self.assertTrue(mutate(ET.parse(source).getroot(), change))

    def test_inheritance_and_normalisation(self):
        doc = ET.fromstring('<act><schedule xml:lang="mi-NZ"><label>Te Āpitihanga 1</label>'
                            '<prov><label>1</label></prov></schedule><schedule><label>Schedule 1'
                            '</label><prov><label>1</label></prov></schedule></act>')
        self.assertEqual(label(doc[0]), "1")
        self.assertFalse(analyse(doc)["findings"])
        doc[1].find("label").text = "2"
        self.assertIn("schedule numbering/order or count", analyse(doc)["findings"])

    @unittest.skipUnless(TE_REO, "Te Reo Māori pilot unavailable. Set NZW_PILOT_DIR to the directory containing xml/")
    def test_real_mutations(self):
        result = scan(TE_REO)
        self.assertEqual(result["schedule_tags"]["schedule 5"], {"mi-NZ": 11, "unmarked": 22})
        self.assertEqual(result["pairs"]["schedule 5"]["mi"], result["pairs"]["schedule 5"]["en"])
        for change in ("delete", "renumber", "heading"):
            diff = set(mutate(ET.parse(TE_REO).getroot(), change)) - set(result["findings"])
            self.assertTrue(any(("heading" if change == "heading" else "numbering") in f for f in diff))

    @unittest.skipUnless(TREATY and AWA, "Treaty or Te Awa Tupua pilot unavailable. Set NZW_PILOT_DIR to the directory containing xml/")
    def test_real_passages(self):
        self.assertIn("schedule 1", scan(TREATY)["hits"])
        self.assertEqual(scan(AWA)["layout"], ["local passages only"])
        doc = ET.parse(TREATY).getroot()
        article = doc.find(".//head1[label='Ko te Tuatahi']")
        article.remove(article.find("para"))
        self.assertTrue(any("articles" in s for s in analyse(doc)["findings"]))
