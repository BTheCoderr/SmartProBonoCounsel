import tempfile
import unittest
from pathlib import Path

from setup_production import _parse_env, create_env_template, validate_env_file


class ProductionSetupTests(unittest.TestCase):
    def test_credentials(self):
        values = _parse_env(create_env_template("counsel.example.com", True))
        self.assertNotEqual(values["APP_DB_PASSWORD"], values["POSTGRES_PASSWORD"])
        self.assertGreaterEqual(len(values["APP_DB_PASSWORD"]), 32)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            def check(overrides):
                path.write_text("\n".join(f"{k}={v}" for k,v in (values | overrides).items()))
                return validate_env_file(path)
            self.assertTrue(check({}))
            for overrides in (
                {"APP_DB_USER": ""},
                {"APP_DB_USER": "casecite"},
                {"APP_DB_PASSWORD": ""},
                {"APP_DB_PASSWORD": "weak"},
                {"APP_DB_PASSWORD": values["POSTGRES_PASSWORD"]},
            ):
                with self.subTest(keys=list(overrides)):
                    self.assertFalse(check(overrides))

if __name__ == "__main__":
    unittest.main()
