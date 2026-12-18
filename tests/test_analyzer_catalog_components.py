"""The GeneXpert type names the components of the PNG test it fills.

OpenELIS pre-fills an analyzer's mapping by component code, so a record lands
on the PNG test's own component only when the type spells that component as
the PNG catalog does (OGC-1793).
"""
import csv
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENEXPERT = ROOT / "configs/analyzer-catalog/png-cepheid-genexpert-astm/2.json"
COMPONENTS = ROOT / "configs/configuration/backend/result-components/png-result-components.csv"


def catalog_components(test_name):
    with COMPONENTS.open(newline="", encoding="utf-8") as rows:
        return {row["code"]: row for row in csv.DictReader(rows) if row["testName"] == test_name}


def viral_load():
    profile = json.loads(GENEXPERT.read_text(encoding="utf-8"))
    return next(m for m in profile["default_test_mappings"] if m["test_code"] == "HIV-1_VL 2 2 2")


class GeneXpertViralLoadComponentsTest(unittest.TestCase):
    def test_the_call_lands_on_the_coded_primary_result(self):
        mapping = viral_load()
        catalog = catalog_components(mapping["test_name_hint"])
        self.assertIn(mapping["call_component"], catalog)
        self.assertEqual("D", catalog[mapping["call_component"]]["resultType"])
        self.assertEqual("Y", catalog[mapping["call_component"]]["isPrimary"])

    def test_the_log_and_the_ct_land_on_their_catalog_components(self):
        mapping = viral_load()
        catalog = catalog_components(mapping["test_name_hint"])
        by_record = {c.get("sub_identity", ""): c["code"] for c in mapping["components"]}
        self.assertEqual("VL_LOG", by_record["&LOG"])
        self.assertEqual("CT", by_record["HIV-1&Ct"])
        for code in ("VL_LOG", "CT"):
            self.assertEqual("N", catalog[code]["resultType"])


if __name__ == "__main__":
    unittest.main()
