"""OpenELIS loads an EQA programme only with a provider, unless its scheme type
is IN_HOUSE; a row without one is skipped with "Provider is required"."""
import csv
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROGRAMS = ROOT / 'configs/configuration/backend/eqa-programs/png-eqa-programs.csv'

# CPHL's export names no provider for these; they load once CPHL names one.
AWAITING_CPHL_PROVIDER = {'Bacteriological Proficiency Testing', 'HIV Viral Load Proficiency Testing',
                          'HIV EID Proficiency Testing'}


def programs():
    with open(PROGRAMS, encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


class EqaProgramsTest(unittest.TestCase):

    def test_every_programme_openelis_requires_a_provider_for_names_one(self):
        missing = {row['name'] for row in programs()
                   if row['schemeType'] != 'IN_HOUSE' and not row['provider'].strip()}
        self.assertEqual(set(), missing - AWAITING_CPHL_PROVIDER)

    def test_the_programmes_awaiting_a_provider_are_still_in_the_file(self):
        names = {row['name'] for row in programs()}
        self.assertEqual(set(), AWAITING_CPHL_PROVIDER - names)

    def test_readme_names_the_programmes_awaiting_a_provider(self):
        readme = (ROOT / 'README.md').read_text()
        for name in sorted(AWAITING_CPHL_PROVIDER):
            with self.subTest(name=name):
                self.assertIn(name, readme)


if __name__ == '__main__':
    unittest.main()
