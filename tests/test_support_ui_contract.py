import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class SupportUiContractTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8").lower()

    def test_login_has_guest_login_and_public_user_registration(self):
        html = self.read("web/login.html")
        self.assertIn("tiếp tục với tư cách khách", html)
        self.assertIn("/api/auth/login", html)
        self.assertIn("/api/auth/register", html)
        self.assertIn("tạo tài khoản người dùng", html)
        self.assertIn("case 'support'", html)
        self.assertIn("case 'technician'", html)
        self.assertIn("case 'admin'", html)

    def test_main_dashboard_exposes_optional_account_controls(self):
        html = self.read("web/index.html")
        script = self.read("web/script.js")
        self.assertIn('id="account-login-link"', html)
        self.assertIn('id="account-portal-link"', html)
        self.assertIn('id="account-logout"', html)
        self.assertIn("/api/auth/session", script)
        self.assertIn("/api/auth/logout", script)
        self.assertIn("/staff/support", script)
        self.assertIn("/staff/technical", script)
        self.assertIn("/support", script)

    def test_guest_ui_never_displays_hidden_account_actions(self):
        html = self.read("web/index.html")
        style = self.read("web/style.css")
        script = self.read("web/script.js")
        self.assertRegex(html, r'id="account-portal-link"[^>]*\bhidden\b')
        self.assertRegex(html, r'id="account-logout"[^>]*\bhidden\b')
        # Author-defined inline-flex must not override the HTML hidden state.
        self.assertRegex(
            style,
            r"\.account-actions\s+\[hidden\]\s*\{\s*display:\s*none\s*!important\s*;",
        )
        # All session outcomes use one centralized UI update function. Both
        # guest branches must clear the authenticated-only controls.
        start = script.index("function applyaccountsession(")
        end = script.index("async function loadaccountsession()", start)
        update = script[start:end]
        # Native central account view leaves the one role-labeled account
        # trigger visible, while hiding unrelated Local auth action controls.
        self.assertIn("accountloginlink.hidden = !nativecentralidentity && boolean(user);", update)
        self.assertIn("accountportallink.hidden = nativecentralidentity || !user;", update)
        self.assertIn("accountuserchip.hidden = nativecentralidentity || !user;", update)
        self.assertIn("accountlogout.hidden = nativecentralidentity || !user;", update)
        session_loader = script[end:script.index("accountlogout?.addeventlistener", end)]
        self.assertIn("applyaccountsession(response.ok && data.authenticated ? data.user : null)", session_loader)
        self.assertIn("applyaccountsession(null)", session_loader)

    def test_role_portals_are_real_static_resources_with_shared_support_client(self):
        for relative in (
            "web/support_user.html",
            "web/support_staff.html",
            "web/technical.html",
        ):
            html = self.read(relative)
            self.assertIn("support_portal.js", html)
            self.assertIn("portal.css", html)

        admin = self.read("web/admin.html")
        self.assertIn("admin_portal.js", admin)
        self.assertIn("portal.css", admin)

        support_js = self.read("web/support_portal.js")
        self.assertIn("/api/support/tickets", support_js)
        self.assertIn("/messages", support_js)
        self.assertIn("/escalate", support_js)
        self.assertIn("internal", support_js)
        self.assertIn("diagnostic_context", support_js)

    def test_admin_portal_manages_users_roles_and_support_overview(self):
        html = self.read("web/admin.html")
        script = self.read("web/admin_portal.js")
        self.assertIn('value="support"', html)
        self.assertNotIn('value="technician"', html)
        self.assertIn("developer / quản trị", html)
        self.assertIn("filter(role", script)
        self.assertIn("/admin/support?ticket_id=", script)
        self.assertIn("/api/auth/users", script)
        self.assertIn("/api/auth/roles", script)
        self.assertIn("/api/support/tickets", script)

    def test_support_only_escalates_to_admin_developer(self):
        html = self.read("web/support_staff.html")
        script = self.read("web/support_portal.js")
        self.assertIn('id="escalate-admin"', html)
        self.assertNotIn('id="escalate-tech"', html)
        self.assertIn("escalate('admin')", script)
        self.assertNotIn("escalate('technician')", script)

    def test_guest_access_flag_is_documented_in_env_example(self):
        env = self.read(".env.example")
        self.assertIn("guest_tool_access_enabled=true", env)


if __name__ == "__main__":
    unittest.main()
