"""Regression contracts for role-aware portal navigation (no live database)."""
import unittest
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader, select_autoescape


WEB = Path(__file__).resolve().parents[1] / 'web'
JINJA = Environment(
    loader=FileSystemLoader(str(WEB)),
    autoescape=select_autoescape(['html']),
)


class PortalNavigationTests(unittest.TestCase):
    def render(self, name, role):
        principal = SimpleNamespace(role_name=role, full_name='QA demo', email='demo@example.invalid')
        return JINJA.get_template(name).render(principal=principal)

    def test_admin_has_dashboard_current_admin_and_ticket_links(self):
        html = self.render('admin.html', 'ADMIN')
        self.assertIn('href="/"', html)
        self.assertIn('href="/admin" aria-current="page"', html)
        self.assertIn('href="/admin/support"', html)
        self.assertIn('aria-label="Điều hướng quản trị"', html)

    def test_admin_ticket_view_has_deterministic_return_to_admin(self):
        html = self.render('support_staff.html', 'ADMIN')
        self.assertIn('id="back-to-admin"', html)
        self.assertIn('href="/admin">← Quay lại quản trị</a>', html)
        self.assertIn('href="/admin/support" aria-current="page"', html)
        self.assertIn('value="FIX_IN_PROGRESS"', html)
        self.assertIn('value="FIX_READY"', html)
        self.assertNotIn('id="escalate-admin"', html)

    def test_support_cannot_access_admin_link_or_developer_only_statuses(self):
        html = self.render('support_staff.html', 'SUPPORT')
        self.assertIn('href="/staff/support" aria-current="page"', html)
        self.assertIn('id="escalate-admin"', html)
        self.assertNotIn('href="/admin"', html)
        self.assertNotIn('id="back-to-admin"', html)
        self.assertNotIn('value="FIX_IN_PROGRESS"', html)

    def test_user_support_has_home_link_but_no_staff_or_admin(self):
        html = self.render('support_user.html', 'USER')
        self.assertIn('href="/"', html)
        self.assertIn('href="/support" aria-current="page"', html)
        self.assertNotIn('href="/admin"', html)
        self.assertNotIn('href="/staff/support"', html)

    def test_legacy_technician_portal_has_role_aware_navigation(self):
        html = self.render('technical.html', 'TECHNICIAN')
        self.assertIn('href="/staff/technical" aria-current="page"', html)
        self.assertNotIn('href="/admin"', html)
        admin_html = self.render('technical.html', 'ADMIN')
        self.assertIn('href="/admin">← Quay lại quản trị</a>', admin_html)

    def test_links_are_deterministic_not_history_back(self):
        for name in ('admin.html','support_staff.html','support_user.html','technical.html'):
            source = (WEB / name).read_text(encoding='utf-8')
            with self.subTest(page=name):
                self.assertNotIn('history.back(', source)
                self.assertRegex(source, r'/static/portal\.css\?v=\d+\.\d+\.\d+')


if __name__ == '__main__':
    unittest.main()
