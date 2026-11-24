import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class VietnameseUiContractTests(unittest.TestCase):
    def test_every_portal_loads_dictionary_before_ui_client(self):
        pages = {
            "index.html": "script.js",
            "login.html": None,
            "admin.html": "admin_portal.js",
            "support_user.html": "support_portal.js",
            "support_staff.html": "support_portal.js",
            "technical.html": "support_portal.js",
        }
        for file_name, client_script in pages.items():
            with self.subTest(page=file_name):
                html = (WEB / file_name).read_text(encoding="utf-8")
                self.assertIn('lang="vi"', html)
                self.assertIn('src="/static/vi_locale.js', html)
                if client_script:
                    self.assertLess(html.index('src="/static/vi_locale.js'), html.index('src="/static/' + client_script))
                else:
                    self.assertLess(html.index('src="/static/vi_locale.js'), html.index("<script>"))

    def test_core_dashboard_does_not_display_english_monitoring_labels(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        for text in (
            "Giám sát hoạt động đăng bài", "Thống kê và bộ lọc chi tiết",
            "Lịch đăng theo ngày", "Tình trạng tài khoản mạng xã hội",
            "Tác vụ đăng bài gần đây", "Bộ xử lý nền",
            "Tác vụ đang thử lại", "Lần thực hiện có lỗi",
        ):
            self.assertIn(text, html)
        for legacy_label in ("Monitoring drill-down", "Schedule calendar", "PlatformAccount Health", "Worker runtime"):
            self.assertNotIn(legacy_label, html)

    def test_localization_asset_is_packaged_and_smoke_checked(self):
        spec = (ROOT / "AutoPost_Pro_Test.spec").read_text(encoding="utf-8")
        main = (ROOT / "main.py").read_text(encoding="utf-8")
        self.assertIn('("web", "web")', spec)
        self.assertIn('os.path.join(WEB_DIR, "vi_locale.js")', main)

    def test_status_translation_must_not_mutate_contract_values(self):
        source = (WEB / "support_portal.js").read_text(encoding="utf-8")
        self.assertRegex(source, r"item\.status\s*===\s*wanted")
        self.assertIn("status: 'CLOSED'", source)
        self.assertIn("role !== 'SUPPORT'", source)
        self.assertIn("vi.label(ticket.status)", source)
        html = (WEB / "support_staff.html").read_text(encoding="utf-8")
        self.assertIn('value="IN_PROGRESS">Đang xử lý', html)
        self.assertIn('value="WAITING_USER">Chờ người dùng', html)
        dashboard = (WEB / "script.js").read_text(encoding="utf-8")
        self.assertIn("taskParams.set('status', filters.taskStatus)", dashboard)
        self.assertIn("option.value = value", dashboard)
        self.assertIn("select === monitorErrorCategoryFilter", dashboard)
        self.assertIn("vi.failureCategory(value) : vi.label(value)", dashboard)
        self.assertIn("runtimeData.execution_enabled ? 'CHO PHÉP ĐĂNG' : 'TẮT ĐĂNG BÀI'", dashboard)
        self.assertNotIn("/api/publishing-runtime/tick", dashboard)

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_dictionary_translates_codes_and_preserves_unknown_literals(self):
        source = (WEB / "vi_locale.js").read_text(encoding="utf-8")
        code = (
            "const vm=require('node:vm');"
            "const window={};"
            "vm.runInNewContext("+json.dumps(source)+",{window});"
            "const l=window.AutoPostVi;"
            "const values={open:l.label('OPEN'),support:l.label('SUPPORT'),"
            "retry:l.label('RETRYING'),blocked:l.label('BLOCKED'),"
            "needsReview:l.label('NEEDS_REVIEW'),failure:l.label('USER_INTERVENTION'),"
            "browserMode:l.label('BROWSER_AUTOMATION'),"
            "browserFailure:l.failureCategory('BROWSER_AUTOMATION'),"
            "field:l.field('failure_category'),unmappedField:l.field('custom_diagnostic'),"
            "internal:l.label('INTERNAL'),unknown:l.label('ERR_VENDOR_402'),"
            "auth:l.message('Not authenticated'),other:l.message('Unrecognized service failure')};"
            "process.stdout.write(JSON.stringify(values));"
        )
        result = subprocess.run([shutil.which("node"), "-e", code], check=True,
                                capture_output=True, text=True, encoding="utf-8", timeout=5)
        actual = json.loads(result.stdout)
        self.assertEqual(actual["open"], "Mới tiếp nhận")
        self.assertEqual(actual["support"], "Nhân viên CSKH")
        self.assertEqual(actual["retry"], "Đang thử lại")
        self.assertEqual(actual["blocked"], "Đang bị chặn")
        self.assertEqual(actual["needsReview"], "Cần xem xét")
        self.assertEqual(actual["failure"], "Cần người dùng can thiệp")
        self.assertEqual(actual["browserMode"], "Tự động qua trình duyệt")
        self.assertEqual(actual["browserFailure"], "Lỗi tự động hóa trình duyệt")
        self.assertEqual(actual["field"], "Nhóm lỗi")
        self.assertEqual(actual["unmappedField"], "custom_diagnostic")
        self.assertEqual(actual["internal"], "Nội bộ")
        self.assertEqual(actual["unknown"], "ERR_VENDOR_402")
        self.assertEqual(actual["auth"], "Bạn chưa đăng nhập.")
        self.assertEqual(actual["other"], "Unrecognized service failure")


if __name__ == "__main__":
    unittest.main()
