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
        self.assertIn('id="publishing-attention-list"', self.index)
        self.assertIn('id="persistent-attention-count"', self.index)
        self.assertIn('id="persistent-runtime-state"', self.index)
        self.assertIn('id="publishing-schedule-calendar"', self.index)
        self.assertIn('id="monitoring-terminal-published-ratio"', self.index)
        self.assertIn('id="monitoring-intervention-count"', self.index)
        self.assertIn('id="monitoring-retrying-count"', self.index)
        self.assertIn('id="monitoring-attempt-error-count"', self.index)

    def test_panel_explains_local_probe_does_not_verify_live_session(self):
        self.assertIn("không mở trình duyệt", self.index)
        self.assertIn("không truy cập mạng xã hội", self.index)
        self.assertIn("không xác minh phiên đăng nhập thực tế", self.index)
        self.assertIn("không tự kích hoạt đăng bài", self.index)

    def test_dashboard_reads_owner_scoped_monitoring_and_filtered_persistent_apis(self):
        self.assertIn("/api/platform-accounts/health", self.script)
        self.assertIn("/api/platform-accounts/${account.id}/probe", self.script)
        self.assertIn("/api/publishing-monitoring", self.script)
        self.assertIn("new URLSearchParams({ limit: '100' })", self.script)
        self.assertIn("taskParams.set('platform'", self.script)
        self.assertIn("taskParams.set('status'", self.script)
        self.assertIn("taskParams.set('failure_category'", self.script)
        self.assertIn("scheduleParams.set('platform'", self.script)
        self.assertIn("scheduleParams.set('status'", self.script)
        self.assertIn("scheduleParams.set('scheduled_from'", self.script)
        self.assertIn("scheduleParams.set('scheduled_to'", self.script)
        self.assertIn("/api/publish-tasks/${task.id}/resume", self.script)
        self.assertIn("/api/publishing-runtime", self.script)

    def test_monitoring_filter_controls_are_present_and_drive_reload(self):
        for control_id in (
            "monitor-platform-filter",
            "monitor-task-status-filter",
            "monitor-error-category-filter",
            "monitor-schedule-status-filter",
            "monitor-calendar-month",
            "btn-clear-monitoring-filters",
        ):
            self.assertIn('id="' + control_id + '"', self.index)
        self.assertIn("currentMonitoringFilters", self.script)
        self.assertIn("buildPersistentMonitoringUrls", self.script)
        self.assertIn("control.addEventListener('change'", self.script)
        self.assertIn("clearMonitoringFiltersButton?.addEventListener('click'", self.script)
        self.assertIn("renderMonitoringFilterSummary", self.script)

    def test_persistent_panel_is_permission_gated(self):
        self.assertIn("hasPermission(user, 'publish.read')", self.script)
        # Session state goes through one function, so there is no duplicated
        # privilege check at each HTTP callback site.
        self.assertIn("applyAccountSession(response.ok && data.authenticated ? data.user : null)", self.script)
        self.assertIn("if (hasPermission(user, 'publish.read'))", self.script)
        self.assertIn("hasPermission(user, 'platform.manage')", self.script)
        self.assertIn("hasPermission(currentPublishingUser, 'publish.execute')", self.script)
        self.assertIn("setPersistentPanelVisible(false)", self.script)

    def test_dashboard_does_not_expose_runtime_tick_or_execution_enable_action(self):
        self.assertNotIn("/api/publishing-runtime/tick", self.script)
        self.assertNotIn("PUBLISH_EXECUTION_ENABLED=true", self.index)
        self.assertNotIn("PUBLISH_EXECUTION_ENABLED=true", self.script)
        self.assertIn("không tự chạy bộ xử lý nền hay đăng bài", self.index)
        self.assertIn("bảng điều khiển không tự đăng bài", self.script)

    def test_recovery_actions_are_blocked_when_runtime_execution_is_on_or_unverified(self):
        self.assertIn("currentPublishingRuntime?.execution_enabled !== false", self.script)
        self.assertIn("Khôi phục đang được khóa để bảo đảm an toàn", self.script)
        self.assertIn("tránh tự động đăng bài", self.script)

    def test_monitoring_request_sequence_ignores_stale_concurrent_responses(self):
        self.assertIn("persistentPublishingLoadSequence", self.script)
        self.assertIn("const loadSequence = ++persistentPublishingLoadSequence", self.script)
        self.assertIn("loadSequence !== persistentPublishingLoadSequence", self.script)

    def test_new_persistent_ui_renders_api_values_with_dom_text_content(self):
        self.assertIn("platformHealthList.replaceChildren()", self.script)
        self.assertIn("scheduleStatusList.replaceChildren()", self.script)
        self.assertIn("publishTaskStatusList.replaceChildren()", self.script)
        self.assertIn("publishingAttentionList.replaceChildren()", self.script)
        self.assertIn("publishingScheduleCalendar.replaceChildren()", self.script)
        self.assertIn("name.textContent = account.display_name", self.script)
        self.assertIn("description.textContent = key === 'failure_category'", self.script)
        self.assertIn("vi.failureCategory(value)", self.script)
        self.assertIn("vi.label(value) : formatEvidenceValue(value)", self.script)
        self.assertIn("detail.textContent =", self.script)
        self.assertIn("meta.textContent =", self.script)

    def test_attention_queue_renders_persistent_intervention_evidence_and_safe_actions(self):
        self.assertIn("collectPublishingAttention", self.script)
        self.assertIn("renderPublishingAttention", self.script)
        self.assertIn("platform_account_status", self.script)
        self.assertIn("failure_category", self.script)
        self.assertIn("latest_attempt", self.script)
        self.assertIn("Khôi phục tài khoản", self.script)
        self.assertIn("Khôi phục tác vụ", self.script)
        self.assertIn("SELECTOR_OR_UI_CONTRACT", self.script)
        self.assertIn("RETRYING", self.script)
        self.assertIn("không tự ép chạy sớm", self.script)
        self.assertIn("không tự khôi phục", self.script)

    def test_attempt_evidence_history_and_result_drill_down_are_rendered(self):
        self.assertIn("createAttemptHistoryDetails", self.script)
        self.assertIn("Lịch sử thực hiện và bằng chứng", self.script)
        self.assertIn("persistent-evidence-grid", self.script)
        self.assertIn("Kết quả xuất bản", self.script)
        self.assertIn("formatEvidenceValue", self.script)
        self.assertIn("createAttemptHistoryDetails(task)", self.script)

    def test_calendar_groups_persistent_schedules_without_dispatch_action(self):
        self.assertIn("renderScheduleCalendar", self.script)
        self.assertIn("persistent-calendar-day", self.script)
        self.assertIn("persistent-calendar-entry", self.script)
        self.assertNotIn("dispatch-due", self.index)

    def test_persistent_panel_has_responsive_layout_contract(self):
        for selector in (
            ".publishing-health-panel[hidden]",
            ".persistent-summary-grid",
            ".platform-health-grid",
            ".persistent-attention-list",
            ".publishing-attention-item",
            ".persistent-summary-card.is-alert",
            ".persistent-two-column",
            ".persistent-monitoring-metrics",
            ".persistent-monitoring-filters",
            ".persistent-calendar-grid",
            ".persistent-attempt-details",
            ".persistent-evidence-grid",
        ):
            self.assertIn(selector, self.style)


if __name__ == "__main__":
    unittest.main()
