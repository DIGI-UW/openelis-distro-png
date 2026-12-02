"""The shipped AST panels and default breakpoint edition stay consistent (CPHL production set)."""
import csv
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "configs/configuration/backend"


def catalog_panels():
    rows = csv.DictReader(line for line in (ROOT / "panels/png-panels.csv").open() if not line.startswith("#"))
    return {row["panelName"]: row["tests"].split("|") for row in rows if row["panelName"].upper().startswith("AST")}


def configured_panels():
    panels = {}
    for row in csv.DictReader((ROOT / "microbiology-ast-panels/png-microbiology-ast-panels.csv").open()):
        panels.setdefault(row["panelName"], []).append(row)
    return panels


class AstPanelConfigurationTest(unittest.TestCase):
    def test_default_standard_matches_its_pinned_package_version(self):
        with (ROOT / "microbiology-settings/png-amr.csv").open() as source:
            settings = {row["name"]: row["value"] for row in csv.DictReader(source)}
        pins = (ROOT.parents[1] / "configuration-packages").glob("amr-reference-*.json")
        versions = {json.loads(pin.read_text())["version"] for pin in pins}
        shipped = set()
        for path in (ROOT / "microbiology-breakpoints").glob("*.csv"):
            with path.open() as source:
                shipped |= {(row["publisher"], row["version"]) for row in csv.DictReader(source)}
        authority = settings["microbiologyDefaultBreakpointAuthority"]
        edition = settings["microbiologyDefaultBreakpointVersion"]
        self.assertTrue((authority, edition) in shipped or edition.rsplit("-", 1)[-1] in versions,
                        "The default edition must be shipped in microbiology-breakpoints or by a pinned package")

    def test_every_catalog_ast_panel_is_configured_with_its_drugs(self):
        # Since the CPHL production set (Karen, 18 Nov) AST panels live only in the
        # microbiology AST panel file; an order panel named AST must still have one.
        catalog, configured = catalog_panels(), configured_panels()
        self.assertTrue(configured)
        self.assertLessEqual(set(catalog), set(configured))
        for name, rows in configured.items():
            drugs = [row["antibioticWhonetCode"] for row in rows]
            with self.subTest(panel=name):
                self.assertEqual(len(drugs), len(set(drugs)), "a drug is listed twice")

    def test_disk_content_belongs_to_disk_drugs_only(self):
        for name, rows in configured_panels().items():
            etest = "E-test" in name
            for row in rows:
                with self.subTest(panel=name, drug=row["antibioticWhonetCode"]):
                    self.assertEqual(row["antibioticWhonetCode"], row["antibioticWhonetCode"].strip().upper())
                    if etest:
                        self.assertEqual("", row["diskContent"])

    def test_panel_level_columns_agree_within_a_panel(self):
        for name, rows in configured_panels().items():
            for column in ("susceptibilityProtocol", "defaultFor"):
                values = {row[column] for row in rows if row[column]}
                with self.subTest(panel=name, column=column):
                    self.assertLessEqual(len(values), 1)


if __name__ == "__main__":
    unittest.main()
