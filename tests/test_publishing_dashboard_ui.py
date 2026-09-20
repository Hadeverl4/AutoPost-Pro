import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "web" / "index.html"
SCRIPT = ROOT / "web" / "script.js"
STYLE = ROOT / "web" / "style.css"


class PublishingDashboardUiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = INDEX.read_text(encoding="utf-8")
        cls.script = SCRIPT.read_text(encoding="utf-8")
        cls.style = STYLE.read_text(encoding="utf-8")

    def test_persistent_panel_is_hidden_by_default_and_has_required_sections(self):
        self.assertIn('id="publishing-health-panel"', self.index)
        self.assertIn('class="panel publishing-health-panel glass" hidden', self.index)
        self.assertIn('id="platform-health-list"', self.index)
        self.assertIn('id="schedule-status-list"', self.index)
        self.assertIn('id="publish-task-status-list"', self.index)
        self.assertIn('id="persistent-runtime-state"', self.index)

    def test_panel_explains_local_probe_does_not_verify_live_session(self):
        self.assertIn("không mở Chrome", self.index)
        self.assertIn("không gọi nền tảng", self.index)
        self.assertIn("không xác nhận phiên đăng nhập live", self.index)

    def test_dashboard_reads_persistent_health_schedule_task_and_runtime_apis(self):
        self.assertIn("/api/platform-accounts/health", self.script)
        self.assertIn("/api/platform-accounts/${account.id}/probe", self.script)
        self.assertIn("/api/publish-schedules?limit=12", self.script)
        self.assertIn("/api/publish-tasks?limit=12", self.script)
        self.assertIn("/api/publishing-runtime", self.script)

    def test_persistent_panel_is_permission_gated(self):
        self.assertIn("hasPermission(user, 'publish.read')", self.script)
        self.assertIn("hasPermission(data.user, 'publish.read')", self.script)
        self.assertIn("hasPermission(user, 'platform.manage')", self.script)
        self.assertIn("setPersistentPanelVisible(false)", self.script)

    def test_dashboard_does_not_expose_runtime_tick_or_execution_enable_action(self):
        self.assertNotIn("/api/publishing-runtime/tick", self.script)
        self.assertNotIn("PUBLISH_EXECUTION_ENABLED=true", self.index)
        self.assertNotIn("PUBLISH_EXECUTION_ENABLED=true", self.script)

    def test_new_persistent_ui_renders_api_values_with_dom_text_content(self):
        self.assertIn("platformHealthList.replaceChildren()", self.script)
        self.assertIn("scheduleStatusList.replaceChildren()", self.script)
        self.assertIn("publishTaskStatusList.replaceChildren()", self.script)
        self.assertIn("name.textContent = account.display_name", self.script)
        self.assertIn("meta.textContent =", self.script)

    def test_persistent_panel_has_responsive_layout_contract(self):
        self.assertIn(".publishing-health-panel[hidden]", self.style)
        self.assertIn(".persistent-summary-grid", self.style)
        self.assertIn(".platform-health-grid", self.style)
        self.assertIn(".persistent-two-column", self.style)


if __name__ == "__main__":
    unittest.main()
