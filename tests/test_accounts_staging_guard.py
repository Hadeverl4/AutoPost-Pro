import unittest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from core.auth.accounts_staging_guard import AccountsStagingGuard

class AccountsStagingGuardTests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.add_middleware(AccountsStagingGuard, public_origin="https://accounts.example.test")
        @app.post("/api/auth/login")
        def login():
            return {"ok": True}
        @app.post("/api/auth/register")
        def register():
            return {"ok": True}
        self.client = TestClient(app, base_url="https://accounts.example.test")

    def tearDown(self):
        self.client.close()

    def test_wrong_origin_denied(self):
        for headers in ({}, {"Origin": "https://evil.example.test"}):
            self.assertEqual(self.client.post("/api/auth/login", json={"email":"a@b.test"},headers=headers).status_code,403)

    def test_login_attempt_limited(self):
        headers={"Origin":"https://accounts.example.test"}
        for _ in range(8):
            self.assertEqual(self.client.post("/api/auth/login",json={"email":"a@b.test"},headers=headers).status_code,200)
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"a@b.test"},headers=headers).status_code,429)

    def test_login_cannot_evade_by_rotating_emails(self):
        headers={"Origin":"https://accounts.example.test"}
        for i in range(120):
            self.assertEqual(self.client.post("/api/auth/login",json={"email":f"user{i}@test.invalid"},headers=headers).status_code,200)
        self.assertEqual(self.client.post("/api/auth/login",json={"email":"fresh@test.invalid"},headers=headers).status_code,429)

    def test_registration_is_rate_limited(self):
        headers={"Origin":"https://accounts.example.test"}
        for i in range(3):
            self.assertEqual(self.client.post("/api/auth/register",json={"email":"a@b.test"},headers=headers).status_code,200)
        self.assertEqual(self.client.post("/api/auth/register",json={"email":"a@b.test"},headers=headers).status_code,429)

if __name__=="__main__":
    unittest.main()
