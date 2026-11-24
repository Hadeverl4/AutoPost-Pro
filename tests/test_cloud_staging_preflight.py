import unittest
from tools.cloud_staging_preflight import validate_staging_target


class CloudStagingPreflightTests(unittest.TestCase):
    def test_explicit_isolated_target(self):
        url = "postgresql+psycopg://autopost_cloud_staging_app:password@127.0.0.1:5544/autopost_cloud_staging_auth"
        info = validate_staging_target(url, "autopost_cloud_staging_auth", "autopost_cloud_staging_app")
        self.assertEqual(info["port"], 5544)
        self.assertNotIn("password", str(info))

    def test_refuses_current_and_ambiguous_targets(self):
        urls = [
            "postgresql+psycopg://autopost_qa:pass@127.0.0.1:5432/autopost_klcn_qa",
            "postgresql+psycopg://autopost:pass@127.0.0.1:5432/autopost_pro",
            "postgresql+psycopg://postgres:pass@127.0.0.1:5432/autopost_cloud_staging_auth",
            "sqlite:///autopost_cloud_staging_auth",
            "postgresql+psycopg://autopost_cloud_staging_app@localhost/autopost_cloud_staging_auth",
        ]
        for url in urls:
            with self.subTest(url=url.split("@")[-1]):
                with self.assertRaises(ValueError):
                    validate_staging_target(url, "autopost_cloud_staging_auth", "autopost_cloud_staging_app")

    def test_rejects_mismatch_and_unexpected_options(self):
        url = "postgresql+psycopg://autopost_cloud_staging_app:p@localhost:5432/autopost_cloud_staging_auth"
        for db, role in [("autopost_cloud_staging_other", "autopost_cloud_staging_app"), ("autopost_cloud_staging_auth", "autopost_cloud_staging_other")]:
            with self.assertRaises(ValueError):
                validate_staging_target(url, db, role)
        with self.assertRaises(ValueError):
            validate_staging_target(url+"?sslmode=disable", "autopost_cloud_staging_auth", "autopost_cloud_staging_app")


if __name__ == "__main__":
    unittest.main()
