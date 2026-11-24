import unittest
import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.middleware.sessions import SessionMiddleware

from core.auth.router import router as auth_router
from core.auth.service import bootstrap_admin, create_user, seed_rbac
from core.db.base import Base
from core.db.models import SupportMessage, SupportTicket, User
from core.db.session import get_db
from core.support.router import router as support_router


class SupportCenterApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
            future=True,
        )
        with self.SessionLocal() as db:
            seed_rbac(db)
            bootstrap_admin(
                db,
                "support-admin@example.com",
                "admin-password-123",
                "Support Admin",
            )
            create_user(
                db,
                "customer@example.com",
                "customer-password-123",
                "USER",
                "Customer",
            )
            create_user(
                db,
                "customer2@example.com",
                "customer2-password-123",
                "USER",
                "Other Customer",
            )
            create_user(
                db,
                "support@example.com",
                "support-password-123",
                "SUPPORT",
                "Support Agent",
            )
            create_user(
                db,
                "tech@example.com",
                "tech-password-123",
                "TECHNICIAN",
                "Technician",
            )

        app = FastAPI()
        app.add_middleware(
            SessionMiddleware,
            secret_key="support-test-session-secret",
            session_cookie="support_test",
            same_site="strict",
        )
        app.include_router(auth_router)
        app.include_router(support_router)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def login(self, email, password):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )

    def logout(self):
        return self.client.post("/api/auth/logout")

    def create_customer_ticket(self):
        self.assertEqual(
            self.login("customer@example.com", "customer-password-123").status_code,
            200,
        )
        response = self.client.post(
            "/api/support/tickets",
            json={
                "subject": "TikTok changed upload UI",
                "category": "PLATFORM_UI_CHANGED",
                "priority": "HIGH",
                "description": "Upload button is no longer found.",
                "related_entity_type": "PublishTask",
                "diagnostic_context": {
                    "app_version": "test",
                    "error_code": "SELECTOR_NOT_FOUND",
                },
            },
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()["ticket"]

    def test_role_boundaries_incident_takeover_and_reopen(self):
        ticket=self.create_customer_ticket();identity=ticket['id']
        body={"subject":"Internal problem","description":"Mock issue","category":"OTHER"}
        self.assertEqual(self.client.post('/api/support/incidents',json=body).status_code,403)
        self.logout();self.login("support-admin@example.com","admin-password-123")
        self.assertEqual(self.client.post('/api/support/tickets',json=body).status_code,403)
        self.assertEqual(self.client.post(f'/api/support/tickets/{identity}/messages',json={"body":"bypass"}).status_code,403)
        self.assertEqual(self.client.post(f'/api/support/tickets/{identity}/takeover').status_code,200)
        self.assertEqual(self.client.post(f'/api/support/tickets/{identity}/messages',json={"body":"Technical note","visibility":"INTERNAL"}).status_code,201)
        incident=self.client.post('/api/support/incidents',json=body)
        self.assertEqual(incident.status_code,201,incident.text)
        self.assertEqual(incident.json()['ticket']['kind'],'INTERNAL')
        self.logout();self.login("customer@example.com","customer-password-123")
        self.assertEqual(self.client.get('/api/support/tickets/'+incident.json()['ticket']['id']).status_code,403)
        self.assertEqual(self.client.put(f'/api/support/tickets/{identity}/status',json={"status":"CLOSED"}).status_code,403)
        self.logout();self.login("support-admin@example.com","admin-password-123")
        self.assertEqual(self.client.put(f'/api/support/tickets/{identity}/status',json={"status":"CLOSED"}).status_code,200)
        self.assertEqual(self.client.post(f'/api/support/tickets/{identity}/messages',json={"body":"closed"}).status_code,403)
        reopened=self.client.post(f'/api/support/tickets/{identity}/reopen')
        self.assertEqual(reopened.status_code,403,reopened.text)
        self.assertEqual(self.client.put(f'/api/support/tickets/{identity}/status',json={"status":"FIX_IN_PROGRESS"}).status_code,403)

    def test_support_api_requires_account(self):
        response = self.client.get("/api/support/tickets")
        self.assertEqual(response.status_code, 401)

    def test_cskh_closes_and_no_role_can_message_reopen_or_mutate_closed_ticket(self):
        ticket=self.create_customer_ticket();identity=ticket['id']
        self.logout();self.login('support@example.com','support-password-123')
        result=self.client.put(f'/api/support/tickets/{identity}/status',json={'status':'CLOSED'})
        self.assertEqual(result.status_code,200,result.text)
        count=len(result.json()['ticket']['messages'])
        for email,password in [('customer@example.com','customer-password-123'),('support@example.com','support-password-123'),('support-admin@example.com','admin-password-123')]:
            self.logout();self.login(email,password)
            self.assertEqual(self.client.post(f'/api/support/tickets/{identity}/messages',json={'body':'must not send'}).status_code,403)
            self.assertEqual(self.client.post(f'/api/support/tickets/{identity}/reopen').status_code,403)
            self.assertEqual(self.client.put(f'/api/support/tickets/{identity}/status',json={'status':'CLOSED','note':'must not append'}).status_code,403)
            self.assertEqual(self.client.put(f'/api/support/tickets/{identity}/status',json={'status':'OPEN'}).status_code,403)
            self.assertEqual(len(self.client.get(f'/api/support/tickets/{identity}').json()['ticket']['messages']),count)

    def test_customer_creates_ticket_and_only_sees_own_public_messages(self):
        ticket = self.create_customer_ticket()
        self.assertEqual(ticket["status"], "OPEN")
        self.assertEqual(ticket["created_by"]["email"], "customer@example.com")
        self.assertEqual(len(ticket["messages"]), 1)
        self.assertEqual(ticket["messages"][0]["visibility"], "CUSTOMER")

        self.logout()
        self.assertEqual(
            self.login("customer2@example.com", "customer2-password-123").status_code,
            200,
        )
        forbidden = self.client.get("/api/support/tickets/{}".format(ticket["id"]))
        self.assertEqual(forbidden.status_code, 403)

    def test_support_internal_note_is_hidden_from_customer(self):
        ticket = self.create_customer_ticket()
        self.logout()
        self.assertEqual(
            self.login("support@example.com", "support-password-123").status_code,
            200,
        )

        public_reply = self.client.post(
            "/api/support/tickets/{}/messages".format(ticket["id"]),
            json={"body": "We are checking this issue.", "visibility": "CUSTOMER"},
        )
        self.assertEqual(public_reply.status_code, 201, public_reply.text)

        internal = self.client.post(
            "/api/support/tickets/{}/messages".format(ticket["id"]),
            json={
                "body": "Likely selector break after TikTok UI update.",
                "visibility": "INTERNAL",
            },
        )
        self.assertEqual(internal.status_code, 201, internal.text)
        staff_messages = internal.json()["ticket"]["messages"]
        self.assertEqual(len(staff_messages), 3)
        self.assertTrue(any(item["visibility"] == "INTERNAL" for item in staff_messages))

        self.logout()
        self.login("customer@example.com", "customer-password-123")
        customer_detail = self.client.get(
            "/api/support/tickets/{}".format(ticket["id"])
        )
        self.assertEqual(customer_detail.status_code, 200, customer_detail.text)
        visible = customer_detail.json()["ticket"]["messages"]
        self.assertEqual(len(visible), 2)
        self.assertFalse(any(item["visibility"] == "INTERNAL" for item in visible))

    def test_support_escalates_to_developer_then_admin_fixes_and_replies(self):
        ticket = self.create_customer_ticket()
        self.logout()
        self.login("support@example.com", "support-password-123")

        staff = self.client.get("/api/support/staff")
        self.assertEqual(staff.status_code, 200, staff.text)
        items = staff.json()["items"]
        support_id = next(item["id"] for item in items if item["role"] == "SUPPORT")
        admin_id = next(item["id"] for item in items if item["role"] == "ADMIN")
        self.assertEqual({item["role"] for item in items}, {"SUPPORT", "ADMIN"})

        assigned = self.client.post(
            "/api/support/tickets/{}/assign".format(ticket["id"]),
            json={"assigned_to_user_id": support_id},
        )
        self.assertEqual(assigned.status_code, 200, assigned.text)
        self.assertEqual(assigned.json()["ticket"]["status"], "IN_PROGRESS")

        illegal_support_status = self.client.put(
            "/api/support/tickets/{}/status".format(ticket["id"]),
            json={"status": "FIX_IN_PROGRESS"},
        )
        self.assertEqual(illegal_support_status.status_code, 403)

        forbidden_legacy = self.client.post(
            "/api/support/tickets/{}/escalate".format(ticket["id"]),
            json={"target_role": "TECHNICIAN"},
        )
        self.assertEqual(forbidden_legacy.status_code, 400)

        escalated = self.client.post(
            "/api/support/tickets/{}/escalate".format(ticket["id"]),
            json={
                "target_role": "ADMIN",
                "assigned_to_user_id": admin_id,
                "note": "Support triaged: UI/selector issue requires developer.",
            },
        )
        self.assertEqual(escalated.status_code, 200, escalated.text)
        self.assertEqual(escalated.json()["ticket"]["status"], "ESCALATED")
        self.assertEqual(
            escalated.json()["ticket"]["escalated_to_role"], "ADMIN"
        )

        self.logout()
        self.login("tech@example.com", "tech-password-123")
        tech_list = self.client.get("/api/support/tickets")
        self.assertEqual(tech_list.status_code, 200, tech_list.text)
        ids = {item["id"] for item in tech_list.json()["items"]}
        self.assertNotIn(ticket["id"], ids)

        self.logout()
        self.login("support-admin@example.com", "admin-password-123")

        takeover = self.client.post(f"/api/support/tickets/{ticket['id']}/takeover")
        self.assertEqual(takeover.status_code,200,takeover.text)

        fixing = self.client.put(
            "/api/support/tickets/{}/status".format(ticket["id"]),
            json={
                "status": "FIX_IN_PROGRESS",
                "note": "Reproduced against the new platform layout.",
            },
        )
        self.assertEqual(fixing.status_code, 200, fixing.text)
        self.assertEqual(fixing.json()["ticket"]["status"], "FIX_IN_PROGRESS")

        ready = self.client.put(
            "/api/support/tickets/{}/status".format(ticket["id"]),
            json={"status": "FIX_READY", "note": "Selector patch ready for QA."},
        )
        self.assertEqual(ready.status_code, 200, ready.text)

        denied = self.client.put(f"/api/support/tickets/{ticket['id']}/status",json={"status":"WAITING_USER"})
        self.assertEqual(denied.status_code,403)
        self.logout();self.login("support@example.com","support-password-123")
        verifying=self.client.put(f"/api/support/tickets/{ticket['id']}/status",json={"status":"VERIFYING"})
        self.assertEqual(verifying.status_code,200,verifying.text)

        # CSKH verifies and communicates the result; technical role cannot bypass closure.
        direct = self.client.post(
            "/api/support/tickets/{}/messages".format(ticket["id"]),
            json={"body": "Developer confirms the issue is fixed.", "visibility": "CUSTOMER"},
        )
        self.assertEqual(direct.status_code, 201, direct.text)
        internal = self.client.post(
            "/api/support/tickets/{}/messages".format(ticket["id"]),
            json={"body": "Private developer diagnostics.", "visibility": "INTERNAL"},
        )
        self.assertEqual(internal.status_code, 201, internal.text)

        resolved=self.client.put(f"/api/support/tickets/{ticket['id']}/status",json={"status":"RESOLVED"})
        self.assertEqual(resolved.status_code,200,resolved.text)
        self.logout()
        self.login("customer@example.com", "customer-password-123")
        customer = self.client.get("/api/support/tickets/{}".format(ticket["id"]))
        self.assertEqual(customer.status_code, 200)
        bodies = [m["body"] for m in customer.json()["ticket"]["messages"]]
        self.assertIn("Developer confirms the issue is fixed.", bodies)
        self.assertNotIn("Private developer diagnostics.", bodies)
        self.assertNotIn("Support triaged: UI/selector issue requires developer.", bodies)

    def test_customer_internal_message_is_forced_public_but_cannot_close_ticket(self):
        ticket = self.create_customer_ticket()
        response = self.client.post(
            "/api/support/tickets/{}/messages".format(ticket["id"]),
            json={"body": "More customer context", "visibility": "INTERNAL"},
        )
        self.assertEqual(response.status_code, 201, response.text)
        latest = response.json()["ticket"]["messages"][-1]
        self.assertEqual(latest["visibility"], "CUSTOMER")

        closed = self.client.put(
            "/api/support/tickets/{}/status".format(ticket["id"]),
            json={"status": "CLOSED"},
        )
        self.assertEqual(closed.status_code, 403, closed.text)
        self.assertEqual(self.client.get('/api/support/tickets/'+ticket['id']).json()['ticket']['status'],'OPEN')

    def test_admin_can_see_all_tickets_and_staff_directory(self):
        first = self.create_customer_ticket()
        self.logout()
        self.login("customer2@example.com", "customer2-password-123")
        second_response = self.client.post(
            "/api/support/tickets",
            json={
                "subject": "Scheduler duplicate issue",
                "category": "SYSTEM_LOGIC",
                "priority": "URGENT",
                "description": "A schedule appeared to run twice.",
            },
        )
        self.assertEqual(second_response.status_code, 201, second_response.text)
        second = second_response.json()["ticket"]

        self.logout()
        self.login("support-admin@example.com", "admin-password-123")
        listed = self.client.get("/api/support/tickets")
        self.assertEqual(listed.status_code, 200, listed.text)
        ids = {item["id"] for item in listed.json()["items"]}
        self.assertEqual(ids, {first["id"], second["id"]})

        staff = self.client.get("/api/support/staff")
        self.assertEqual(staff.status_code, 200, staff.text)
        roles = {item["role"] for item in staff.json()["items"]}
        self.assertEqual(roles, {"ADMIN", "SUPPORT"})

    def test_technician_cannot_read_ticket_escalated_only_to_admin(self):
        ticket = self.create_customer_ticket()
        self.logout()
        self.login("support@example.com", "support-password-123")

        escalated = self.client.post(
            "/api/support/tickets/{}/escalate".format(ticket["id"]),
            json={
                "target_role": "ADMIN",
                "assigned_to_user_id": None,
                "note": "Policy/admin decision required.",
            },
        )
        self.assertEqual(escalated.status_code, 200, escalated.text)
        self.assertEqual(escalated.json()["ticket"]["escalated_to_role"], "ADMIN")

        self.logout()
        self.login("tech@example.com", "tech-password-123")
        listed = self.client.get("/api/support/tickets")
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertNotIn(ticket["id"], {item["id"] for item in listed.json()["items"]})

        detail = self.client.get("/api/support/tickets/{}".format(ticket["id"]))
        self.assertEqual(detail.status_code, 403)

    def test_ticket_persistence_records_messages(self):
        ticket = self.create_customer_ticket()
        with self.SessionLocal() as db:
            row = db.get(SupportTicket, uuid.UUID(ticket["id"]))
            self.assertIsNotNone(row)
            self.assertEqual(row.category, "PLATFORM_UI_CHANGED")
            messages = list(
                db.scalars(
                    select(SupportMessage).where(SupportMessage.ticket_id == row.id)
                ).all()
            )
            self.assertEqual(len(messages), 1)


if __name__ == "__main__":
    unittest.main()
