"""The admin password the installer accepts must be one OpenELIS accepts too.

OpenELIS creates the first administrator from OE_ADMIN_PASSWORD and refuses a
password its configured rule rejects; the webapp then fails to start. The
shipped database sets passwordRequirements=CDI (the Haiti rule), and a site may
switch to the default MINN rule, so the installer accepts only passwords that
pass both. The two rules below mirror OpenELIS's HaitiPasswordValidation and
MinnPasswordValidation; CreateAdminUserTask also refuses more than 72 bytes.
"""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def openelis_cdi_accepts(password):
    return (len(password) >= 7 and not re.search(r'[^\w*$#!]', password, re.ASCII)
            and re.search(r'[*$#!]', password) is not None)


def openelis_minn_accepts(password):
    if len(password) < 8 or re.search(r'[^\w%$#!]', password, re.ASCII):
        return False
    classes = [r'[a-z]', r'[A-Z]', r'\d', r'[%$#!]']
    return sum(1 for pattern in classes if re.search(pattern, password, re.ASCII)) >= 3


def openelis_stores(password):
    return len(password.encode('utf-8')) <= 72


def installer_accepts(password):
    result = subprocess.run(
        ['sh', '-c', '. "$1"; validate_admin_password "$2"', 'policy',
         str(ROOT / 'scripts/password-policy.sh'), password],
        capture_output=True, text=True)
    return result.returncode == 0, result.stderr


class AdminPasswordPolicyTest(unittest.TestCase):

    def test_accepts_a_password_both_openelis_rules_accept(self):
        for password in ['Lab$Pass2024', 'png#Admin7x', 'CPHL!lab_2026']:
            with self.subTest(password=password):
                accepted, message = installer_accepts(password)
                self.assertTrue(accepted, message)

    def test_refuses_a_password_without_dollar_hash_or_bang(self):
        accepted, message = installer_accepts('Png7_a1b2c3d4')
        self.assertFalse(accepted)
        self.assertIn('$ # !', message)

    def test_refuses_percent_which_the_shipped_rule_does_not_allow(self):
        accepted, message = installer_accepts('Lab%Pass2024')
        self.assertFalse(accepted)
        self.assertIn('letters, digits, underscore and $ # !', message)

    def test_refuses_star_which_the_default_rule_does_not_allow(self):
        accepted, _ = installer_accepts('Lab*Pass2024')
        self.assertFalse(accepted)

    def test_refuses_short_default_and_two_class_passwords(self):
        for password in ['', 'adminADMIN!', 'Ab1$xyz', 'abcdefg$h']:
            with self.subTest(password=password):
                self.assertFalse(installer_accepts(password)[0])

    def test_refuses_a_password_longer_than_openelis_stores(self):
        accepted, message = installer_accepts('Aa1#' + 'x' * 69)
        self.assertFalse(accepted)
        self.assertIn('at most 72 characters', message)
        self.assertTrue(installer_accepts('Aa1#' + 'x' * 68)[0])

    def test_readme_example_is_read_by_compose_as_written(self):
        readme = (ROOT / 'README.md').read_text()
        example = re.search(r'for example `([^`]+)`', readme.split('`OE_ADMIN_PASSWORD` must meet')[1]).group(1)
        self.assertNotIn('$', example, 'Compose reads a $ in .env as the start of a variable')
        accepted, message = installer_accepts(example)
        self.assertTrue(accepted, message)

    def test_env_example_and_readme_say_how_to_write_a_dollar(self):
        env_example = (ROOT / '.env.example').read_text()
        self.assertIn("'Lab$Pass2026'", env_example.split('OE_ADMIN_PASSWORD=')[0].rsplit('\n\n', 1)[-1])
        readme = (ROOT / 'README.md').read_text().split('`OE_ADMIN_PASSWORD` must meet')[1].split('\n\n')[0]
        self.assertIn("OE_ADMIN_PASSWORD='Lab$Pass2026'", readme)

    def test_a_password_cut_short_by_a_dollar_names_the_cause(self):
        accepted, message = installer_accepts('Lab')
        self.assertFalse(accepted)
        self.assertIn('single quotes', message)

    def test_every_accepted_password_passes_both_openelis_rules(self):
        candidates = ['Png7_a1b2c3d4', 'Lab$Pass2024', 'Lab%Pass2024', 'Lab*Pass2024', 'labpass$2024',
                      'LABPASS$2024', 'Abcdefg$', 'Abcdef$', 'abcdefg$h', '12345678$A', 'A_b_c_d_1#',
                      'adminADMIN!', 'Lab Pass$2024', 'Lab-Pass$2024', 'Lab@Pass$2024', 'Lab$Pass2024é',
                      'Aa1#' + 'x' * 68, 'Aa1#' + 'x' * 69]
        for password in candidates:
            with self.subTest(password=password):
                if installer_accepts(password)[0]:
                    self.assertTrue(openelis_cdi_accepts(password), 'CDI refuses ' + password)
                    self.assertTrue(openelis_minn_accepts(password), 'MINN refuses ' + password)
                    self.assertTrue(openelis_stores(password), 'OpenELIS refuses the length of ' + password)


if __name__ == '__main__':
    unittest.main()
