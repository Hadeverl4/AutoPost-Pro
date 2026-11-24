import unittest
from urllib.parse import parse_qs, urlsplit

from core.auth.native_pkce import (
    code_challenge, create_authorization_url, create_code_verifier, create_state,
    verify_code_verifier,
)


class NativePkceTests(unittest.TestCase):
    def test_rfc7636_s256_vector(self):
        verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
        self.assertEqual(
            code_challenge(verifier),
            "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
        )
        self.assertTrue(verify_code_verifier(verifier, code_challenge(verifier)))
        self.assertFalse(verify_code_verifier(verifier + "a", code_challenge(verifier)))

    def test_random_verifiers_and_state(self):
        first, second = create_code_verifier(), create_code_verifier()
        self.assertNotEqual(first, second)
        self.assertEqual(len(first), 64)
        self.assertNotEqual(create_state(), create_state())
        for n in (0, 42, 129):
            with self.assertRaises(ValueError):
                create_code_verifier(n)

    def test_authorization_url(self):
        verifier = create_code_verifier()
        url = create_authorization_url(
            "https://auth.example.test/authorize", "autopost-native",
            "http://127.0.0.1:49152/callback", create_state(), verifier
        )
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["response_type"], ["code"])
        self.assertEqual(query["code_challenge"], [code_challenge(verifier)])
        self.assertNotIn(verifier, url)

    def test_reject_insecure_authorize_and_redirect(self):
        verifier = create_code_verifier()
        for base, redirect in [
            ("http://auth.example.test/authorize", "http://127.0.0.1:45123/callback"),
            ("https://auth.example.test/authorize", "https://evil.example/callback"),
        ]:
            with self.assertRaises(ValueError):
                create_authorization_url(base, "native", redirect, create_state(), verifier)


if __name__ == "__main__":
    unittest.main()
