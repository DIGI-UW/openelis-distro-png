"""The shipped catalog must load on a fresh OpenELIS database.

OpenELIS refuses a dictionary entry that repeats another entry of its category
(name or local abbreviation, both ignoring case); builds before OGC-1751 then roll
back the whole file. Result components and tests name units that OpenELIS does
not seed; builds with OGC-1752 create them from backend/units-of-measure, and a
component whose unit is missing is not loaded.
"""
import csv
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'configs/configuration/backend'

# Entries a fresh OpenELIS database already holds in categories this file uses:
# the dbInit seed (V) and Liquibase 3.6.x.x/003-provider-title.xml (providerTitle).
SEEDED = {
    'V': [('REACTIVE', ''), ('NONREACTIVE', ''), ('INDETERMINATE', ''), ('FTA Reactive', 'F')],
    'providerTitle': [('Doctor', 'Dr'), ('Professor', 'Prof'), ('Sister', 'Sr'), ('Mister', 'Mr'),
                      ('Mistress', 'Mrs'), ('Ms', 'Ms')],
}

# Seeded entries CPHL's database holds under another name (its 18 Nov 2026
# export): a row naming either spelling updates the entry on one database and is
# refused as a duplicate on the other, so the file carries no row for them.
RENAMED_AT_CPHL = {
    'V': [('REACTIVE', 'Reactive', '')],
    'providerTitle': [('Mistress', 'Mrs', 'Mrs')],
}


def rows(path):
    with open(path, encoding='utf-8', newline='') as handle:
        return list(csv.DictReader(handle))


class DictionaryCatalogTest(unittest.TestCase):

    def setUp(self):
        self.entries = [(line, row['category'].strip(), row['dictEntry'].strip(),
                         (row['localAbbreviation'] or '').strip())
                        for line, row in enumerate(rows(BACKEND / 'dictionaries/png-dictionary-entries.csv'), start=2)]

    def test_no_entry_repeats_a_seeded_entry_under_another_spelling(self):
        clashes = []
        for line, category, name, abbreviation in self.entries:
            for seeded_name, seeded_abbreviation in SEEDED.get(category, []):
                if name == seeded_name:
                    continue
                if name.lower() == seeded_name.lower() or (
                        abbreviation and abbreviation.lower() == seeded_abbreviation.lower()):
                    clashes.append('line %d: %s / %r repeats seeded %r' % (line, category, name, seeded_name))
        self.assertEqual([], clashes)

    def test_no_entry_names_a_seeded_entry_cphl_renamed(self):
        clashes = []
        for line, category, name, abbreviation in self.entries:
            for seeded_name, cphl_name, seeded_abbreviation in RENAMED_AT_CPHL.get(category, []):
                if (name.lower() in (seeded_name.lower(), cphl_name.lower())
                        or (abbreviation and abbreviation.lower() == seeded_abbreviation.lower())):
                    clashes.append('line %d: %s / %r names seeded %r, which CPHL holds as %r'
                                   % (line, category, name, seeded_name, cphl_name))
        self.assertEqual([], clashes)

    def test_no_entry_repeats_another_entry_of_its_category(self):
        names, abbreviations, clashes = {}, {}, []
        for line, category, name, abbreviation in self.entries:
            first = names.setdefault((category, name.lower()), line)
            if first != line:
                clashes.append('line %d repeats line %d: %s / %s' % (line, first, category, name))
            if abbreviation:
                owner = abbreviations.setdefault((category, abbreviation.lower()), (line, name.lower()))
                if owner[1] != name.lower():
                    clashes.append('line %d reuses abbreviation %s of line %d' % (line, abbreviation, owner[0]))
        self.assertEqual([], clashes)


class CultureListsTest(unittest.TestCase):
    """OpenELIS loads its built-in culture lists (Scant, CO2, Growth observed, ...)
    only when the site ships no microbiology-cultures file; with CPHL's lists in
    the dictionary file, both sets would show in the culture pickers."""

    CATEGORIES_OPENELIS_READS = {'Culture atmosphere', 'Culture quantity', 'Culture reading',
                                 'Extend incubation reason'}

    def test_the_site_ships_culture_lists_so_the_built_in_ones_are_skipped(self):
        self.assertTrue(sorted((BACKEND / 'microbiology-cultures').glob('*.csv')))

    def test_every_culture_list_openelis_reads_has_active_entries(self):
        files = [*sorted((BACKEND / 'dictionaries').glob('*.csv')),
                 *sorted((BACKEND / 'microbiology-cultures').glob('*.csv'))]
        active = {row['category'].strip() for path in files for row in rows(path)
                  if (row.get('isActive') or 'Y').strip() == 'Y'}
        self.assertEqual(set(), self.CATEGORIES_OPENELIS_READS - active)

    def test_culture_files_do_not_repeat_dictionary_entries(self):
        dictionary = {(row['category'].strip(), row['dictEntry'].strip().lower())
                      for path in sorted((BACKEND / 'dictionaries').glob('*.csv')) for row in rows(path)}
        repeated = [(row['category'], row['dictEntry'])
                    for path in sorted((BACKEND / 'microbiology-cultures').glob('*.csv')) for row in rows(path)
                    if (row['category'].strip(), row['dictEntry'].strip().lower()) in dictionary]
        self.assertEqual([], repeated)


class UnitsOfMeasureTest(unittest.TestCase):

    def test_every_unit_the_catalog_names_is_declared_with_its_exact_name(self):
        declared = {row['name'] for path in sorted((BACKEND / 'units-of-measure').glob('*.csv')) for row in rows(path)}
        named = {(row.get('unitOfMeasure') or '').strip()
                 for path in [*sorted((BACKEND / 'result-components').glob('*.csv')),
                              *sorted((BACKEND / 'tests').glob('*.csv'))]
                 for row in rows(path)} - {''}
        self.assertIn('copies/mL', named)
        self.assertIn('log10 copies/mL', named)
        self.assertEqual(set(), named - declared)

    def test_declared_units_fit_their_columns_and_use_known_types(self):
        for path in sorted((BACKEND / 'units-of-measure').glob('*.csv')):
            for row in rows(path):
                with self.subTest(unit=row['name']):
                    self.assertLessEqual(len(row['name']), 26)
                    self.assertLessEqual(len(row['description']), 60)
                    self.assertLessEqual(len(row['ucumCode']), 40)
                    self.assertIn(row['type'], {'RESULT', 'SAMPLE_COLLECTION', 'RESULT|SAMPLE_COLLECTION'})
                    self.assertEqual('Y', row['active'])

    def test_no_two_units_share_a_ucum_code(self):
        codes = {}
        for path in sorted((BACKEND / 'units-of-measure').glob('*.csv')):
            for row in rows(path):
                if row['ucumCode']:
                    codes.setdefault(row['ucumCode'], []).append(row['name'])
        self.assertEqual({}, {code: names for code, names in codes.items() if len(names) > 1})


if __name__ == '__main__':
    unittest.main()
