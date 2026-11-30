"""The culture tests open microbiology cases on PNG's own sample types."""
import csv
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "configs/configuration/backend"


def culture_tests():
    with (ROOT / "tests/zz-png-amr-workflow.csv").open() as source:
        return {row["testName"]: row for row in csv.DictReader(source)}


class CultureTestConfigurationTest(unittest.TestCase):
    def test_every_culture_sample_type_is_a_png_sample_type(self):
        with (ROOT / "sample-types/png-sample-types.csv").open() as source:
            sample_types = {row["description"] for row in csv.DictReader(source)}
        for name, row in culture_tests().items():
            for sample_type in row["sampleType"].split("|"):
                with self.subTest(test=name, sampleType=sample_type):
                    self.assertIn(sample_type, sample_types)

    def test_csf_culture_opens_a_microbiology_case(self):
        row = culture_tests()["CSF culture"]
        self.assertEqual(
            {"sampleType": "Cerebrospinal Fluid (CSF)", "opensMicrobiologyCase": "Y",
             "microbiologyCaseRole": "CULTURE", "collectedInSets": "N", "isActive": "Y", "isOrderable": "Y"},
            {key: row[key] for key in ("sampleType", "opensMicrobiologyCase", "microbiologyCaseRole",
                                       "collectedInSets", "isActive", "isOrderable")})


if __name__ == "__main__":
    unittest.main()
