"""Tests for Remote MCP Prompts, IssueClient packaging, and AdminConsole HTTP API."""

from __future__ import annotations

import asyncio
import json
import subprocess
import tempfile
import threading
import unittest
import urllib.request
import zipfile
from pathlib import Path
from unittest import mock

from Server import AdminConsole, App, Auth, IssueClient, Mailer, Onboarding, Prompts


class ServerPromptsTests(unittest.TestCase):
    def test_catalog_and_aliases(self):
        cat = Prompts.list_catalog()
        prompts = set(cat["prompts"])
        self.assertIn("guide/Init Script CN", prompts)
        self.assertIn("guide/Init Script EN", prompts)
        self.assertIn("guide/Workflow Script CN", prompts)
        self.assertIn("guide/Workflow Script EN", prompts)
        self.assertIn("installation/cn", prompts)
        self.assertIn("installation/en", prompts)

        self.assertIn("你好", Prompts.get_prompt("guide/Init Script.cn"))
        self.assertIn("English", Prompts.get_prompt("guide/Init Script.en"))
        name_cn, _ = Prompts.get_template("Pending.cn.md")
        name_en, _ = Prompts.get_template("Pending.en.md")
        self.assertEqual(name_cn, "Pending CN.md")
        self.assertEqual(name_en, "Pending EN.md")


class IssueClientPackagingTests(unittest.TestCase):
    def test_build_client_zip_injects_key_into_mcp_and_installation_guides(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp)
            with mock.patch.object(IssueClient, "DIST_DIR", dist):
                zp = IssueClient.build_client_zip("Alice", "js_live_test_123456")
                self.assertTrue(zp.is_file())
                with zipfile.ZipFile(zp, "r") as zf:
                    names = set(zf.namelist())
                    self.assertIn("Job Seeker/.mcp.json", names)
                    self.assertIn("Job Seeker/.cursor/mcp.json", names)
                    self.assertIn("Job Seeker/.gemini/settings.json", names)
                    self.assertIn("Job Seeker/Start Here.html", names)
                    self.assertIn("Job Seeker/Setup Mac.command", names)
                    self.assertIn("Job Seeker/Setup Windows.bat", names)
                    self.assertIn("Job Seeker/Installation and Update CN.md", names)
                    self.assertIn("Job Seeker/Installation and Update EN.md", names)

                    mac_info = zf.getinfo("Job Seeker/Setup Mac.command")
                    self.assertTrue((mac_info.external_attr >> 16) & 0o111)

                    mcp_data = json.loads(zf.read("Job Seeker/.mcp.json").decode("utf-8"))
                    self.assertIn("js_live_test_123456", mcp_data["mcpServers"]["job-seeker"]["url"])

                    cursor_data = json.loads(zf.read("Job Seeker/.cursor/mcp.json").decode("utf-8"))
                    self.assertIn("js_live_test_123456", cursor_data["mcpServers"]["job-seeker"]["url"])

                    gemini_data = json.loads(zf.read("Job Seeker/.gemini/settings.json").decode("utf-8"))
                    self.assertIn("js_live_test_123456", gemini_data["mcpServers"]["job-seeker"]["httpUrl"])

                    inst_cn = zf.read("Job Seeker/Installation and Update CN.md").decode("utf-8")
                    inst_en = zf.read("Job Seeker/Installation and Update EN.md").decode("utf-8")
                    self.assertIn("js_live_test_123456", inst_cn)
                    self.assertIn("js_live_test_123456", inst_en)
                    self.assertNotIn("YOUR_API_KEY", inst_cn)
                    self.assertNotIn("YOUR_API_KEY", inst_en)

    def test_build_delivery_message(self):
        zh = IssueClient.build_delivery_message("Alice", "js_live_abc", "2027-01-01", "zh")
        en = IssueClient.build_delivery_message("Alice", "js_live_abc", "2027-01-01", "en")
        self.assertIn("js_live_abc", zh)
        self.assertIn("/start?api_key=js_live_abc", zh)
        self.assertIn("js_live_abc", en)
        self.assertIn("/start?api_key=js_live_abc", en)


class OnboardingTests(unittest.TestCase):
    def test_mac_setup_script_passes_bash_syntax_check(self):
        script = Onboarding.render_mac_setup_script("js_live_test_123456", owner="Alice")
        proc = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("js_live_test_123456", script)

    def test_win_and_start_page_render_cleanly(self):
        win = Onboarding.render_win_setup_script("js_live_test_123456", owner="Alice")
        self.assertIn("js_live_test_123456", win)
        page = Onboarding.render_start_page("js_live_test_123456", owner="Alice<script>", expires="2027-01-01")
        self.assertIn("js_live_test_123456", page)
        self.assertNotIn("Alice<script>", page)
        self.assertIn("Alice&lt;script&gt;", page)

    def test_asgi_onboarding_routes_require_valid_key(self):
        async def _call(path: str, qs: str = ""):
            sent: list[dict] = []
            scope = {
                "type": "http",
                "method": "GET",
                "path": path,
                "query_string": qs.encode("ascii"),
                "headers": [(b"host", b"example.com"), (b"x-forwarded-proto", b"https")],
            }
            async def receive():
                return {"type": "http.request", "body": b""}
            async def send(msg):
                sent.append(msg)
            await App.app(scope, receive, send)
            status = sent[0]["status"]
            body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
            return status, body

        st_unauth, _ = asyncio.run(_call("/start"))
        self.assertEqual(st_unauth, 401)

        rec = Auth.KeyRecord(key="js_live_test_123456", owner="Alice", expires="", active=True)
        with mock.patch.object(App, "verify_key_string", return_value=rec):
            for route in ("/start", "/setup/mac", "/setup/win", "/download/client.zip"):
                st, body = asyncio.run(_call(route, "api_key=js_live_test_123456"))
                self.assertEqual(st, 200, route)
                self.assertTrue(len(body) > 100, route)


class AdminConsoleHttpTests(unittest.TestCase):
    def test_admin_console_serves_html_and_keys_api(self):
        fake_keys = {
            "js_live_demo_001": {
                "owner": "Demo User",
                "expires": "2027-06-01",
                "active": True,
                "notes": "VIP",
                "last_seen": "2026-12-10T08:00:00Z",
                "call_count": 12,
                "last_tool": "run_script:2 Radar/RunRadar",
            }
        }
        server = AdminConsole.start_server("127.0.0.1", 0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("Job Seeker 后台控制台", html)

            with mock.patch.object(IssueClient, "list_keys", return_value=fake_keys):
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/keys", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(data["ok"])
                    self.assertEqual(len(data["keys"]), 1)
                    self.assertEqual(data["keys"][0]["owner"], "Demo User")
                    self.assertEqual(data["keys"][0]["call_count"], 12)
                    self.assertFalse(data["keys"][0]["is_email"])

            with tempfile.TemporaryDirectory() as tmp:
                cfg_path = Path(tmp) / ".mail_config.json"
                with mock.patch.object(Mailer, "MAIL_CONFIG_PATH", cfg_path):
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/api/mail/config",
                        data=json.dumps({
                            "smtp_host": "smtp.gmail.com",
                            "smtp_port": 465,
                            "username": "you@example.com",
                            "password": "abcd efgh ijkl mnop",
                            "from_name": "Job Seeker",
                            "reply_to": "you@example.com",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        saved = json.loads(resp.read().decode("utf-8"))
                        self.assertTrue(saved["ok"])
                        self.assertTrue(saved["config"]["has_password"])
                        self.assertNotIn("abcd", saved["config"]["masked_password"])

            with mock.patch.object(IssueClient, "list_keys", return_value={"k1": {"owner": "alice@example.com", "expires": "", "active": True, "notes": ""}}), \
                 mock.patch.object(IssueClient, "update_client_owner") as mock_owner, \
                 mock.patch.object(Mailer, "send_deploy_email") as mock_send_deploy:
                req_owner = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/keys/action",
                    data=json.dumps({"api_key": "k1", "action": "owner", "owner": "bob@example.com"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_owner, timeout=5) as resp:
                    self.assertTrue(json.loads(resp.read().decode("utf-8"))["ok"])
                mock_owner.assert_called_once()

                req_mail = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/keys/action",
                    data=json.dumps({"api_key": "k1", "action": "send_deploy_email"}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req_mail, timeout=5) as resp:
                    self.assertTrue(json.loads(resp.read().decode("utf-8"))["ok"])
                mock_send_deploy.assert_called_once_with("bob@example.com" if False else "alice@example.com", "k1", "")
        finally:
            server.shutdown()
            server.server_close()


class MailerTests(unittest.TestCase):
    def test_deploy_and_update_email_builders_include_bilingual_and_both_guides(self):
        self.assertTrue(Mailer.is_valid_email("alice@example.com"))
        self.assertFalse(Mailer.is_valid_email("Betty"))

        subj, body, html_body, atts = Mailer.build_deploy_email("alice@example.com", "js_live_123", "2027-01-01")
        self.assertNotIn("alice@example.com", body)
        self.assertNotIn("alice@example.com", html_body)
        self.assertIn("Your Job Seeker Access Is Ready", subj)
        self.assertIn(">安装引导页</a>", html_body)
        self.assertIn(">Setup Page</a>", html_body)
        self.assertNotIn(">下载最新安装包</a>", html_body)
        self.assertNotIn(">Download Latest Package</a>", html_body)
        self.assertNotIn("/download/client.zip", body)
        self.assertNotIn("/download/client.zip", html_body)
        self.assertTrue(body.endswith("\n\n\n"))
        self.assertIn("&nbsp;</p><p style=\"margin:0;line-height:1.65;\">&nbsp;</p></body>", html_body)
        self.assertEqual([p.name for p in atts], ["Installation and Update CN.md", "Installation and Update EN.md"])

        usubj, ubody, uhtml, uatts = Mailer.build_update_email("alice@example.com", "js_live_123", notes="Fixed CV layout")
        self.assertNotIn("alice@example.com", ubody)
        self.assertNotIn("alice@example.com", uhtml)
        self.assertIn("Fixed CV layout", ubody)
        self.assertIn("Fixed CV layout", uhtml)
        self.assertIn("Job Seeker Updated", usubj)
        self.assertIn(">安装引导页</a>", uhtml)
        self.assertIn(">Setup Page</a>", uhtml)
        self.assertNotIn(">下载最新安装包</a>", uhtml)
        self.assertNotIn(">Download Latest Package</a>", uhtml)
        self.assertNotIn("/download/client.zip", ubody)
        self.assertNotIn("/download/client.zip", uhtml)
        self.assertTrue(ubody.endswith("\n\n\n"))
        self.assertEqual([p.name for p in uatts], ["Installation and Update CN.md", "Installation and Update EN.md"])

        tsubj, tbody, thtml, tatts = Mailer.build_test_email()
        self.assertIn("SMTP Test Email", tsubj)
        self.assertTrue(tbody.endswith("\n\n\n"))
        self.assertEqual([p.name for p in tatts], ["Installation and Update CN.md", "Installation and Update EN.md"])

    def test_notify_active_customers_filters_active_valid_emails(self):
        keys = {
            "k_active_1": {"owner": "alice@example.com", "expires": "2099-01-01", "active": True},
            "k_active_2": {"owner": "bob@example.com", "expires": "", "active": True},
            "k_non_email": {"owner": "Betty", "expires": "", "active": True},
            "k_expired": {"owner": "old@example.com", "expires": "2020-01-01", "active": True},
            "k_disabled": {"owner": "off@example.com", "expires": "", "active": False},
        }
        sent_to: list[str] = []
        seen_html: list[str] = []
        with mock.patch.object(
            Mailer,
            "send_email",
            side_effect=lambda to, s, b, a=None, html_body=None, **kw: (sent_to.append(to), seen_html.append(html_body or "")),
        ):
            res = Mailer.notify_active_customers(keys, notes="Release v2")
        self.assertEqual(sorted(sent_to), ["alice@example.com", "bob@example.com"])
        self.assertTrue(all(">安装引导页</a>" in h for h in seen_html))
        self.assertEqual(sorted(res["sent"]), ["alice@example.com", "bob@example.com"])
        self.assertEqual(len(res["skipped"]), 3)
        self.assertEqual(res["failed"], [])

    def test_issue_client_skips_zip_by_default_and_builds_on_demand(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dist = Path(tmp) / "Dist"
            with mock.patch.object(IssueClient, "DIST_DIR", tmp_dist), \
                 mock.patch.object(IssueClient, "save_key") as mock_save:
                res = IssueClient.issue_client("alice@example.com", 30)
                mock_save.assert_called_once()
                self.assertEqual(res["zip_path"], "")
                self.assertFalse(tmp_dist.exists())

                zp = IssueClient.build_client_zip("alice@example.com", res["api_key"])
                self.assertTrue(zp.is_file())
                self.assertEqual(zp.parent, tmp_dist)
