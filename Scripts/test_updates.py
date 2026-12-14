import json
import unittest
from datetime import date
from unittest.mock import patch

import driver_watch as dw
from builder import migration as m, updates as u


class UpdateTest(unittest.TestCase):
    def test_calendar(self):
        for day in ("2026-12-17", "2026-12-20", "2027-01-01", "2027-02-03"):
            self.assertTrue(u.due(date.fromisoformat(day)))
        for day in ("2026-12-14", "2026-12-18", "2027-01-02"):
            self.assertFalse(u.due(date.fromisoformat(day)))

    def test_release(self):
        base = json.loads((u.ROOT / "Config/7299-initial-plugins.json").read_text())
        self.assertEqual(u.changes(base, []), [])
        updated = dict(base, passwall="a"*64)
        self.assertEqual(u.changes(updated, []), ["passwall"])
        updated_oc = dict(base, openclash="b"*64)
        self.assertEqual(u.changes(updated_oc, []), ["openclash"])
        release = {"body": "<!-- 7299-plugins:" + json.dumps(updated) + " -->"}
        self.assertEqual(u.changes(updated, [release]), [])
        with self.assertRaises(ValueError):
            u.changes(updated, [{"body": "<!-- 7299-plugins:{} -->"}])

    @patch("builder.migration.request")
    def test_openclash_release(self, api):
        good = {
            "tag_name": "v0.48.005",
            "draft": False,
            "prerelease": False,
            "published_at": "2026-12-15T00:00:00Z",
            "assets": [{
                "name": "luci-app-openclash_0.48.005_all.ipk",
                "state": "uploaded",
                "id": 999,
                "digest": "sha256:" + "d"*64,
            }],
        }
        api.return_value = json.dumps(good)
        info = m.latest_openclash()
        self.assertEqual(info["version"], "0.48.005")
        self.assertEqual(info["sha256"], "d"*64)
        self.assertEqual(info["asset"], "luci-app-openclash_0.48.005_all.ipk")
        for bad in (
            dict(good, prerelease=True),
            dict(good, tag_name="v0.48.005-beta"),
            dict(good, assets=[dict(good["assets"][0], digest="")]),
        ):
            api.return_value = json.dumps(bad)
            with self.assertRaises(ValueError):
                m.latest_openclash()

    @patch("builder.updates.request")
    def test_paths(self, api):
        tree = {"tree": [{"path": "app", "sha": "a"*40}], "truncated": False}
        def digest():
            api.return_value = json.dumps(tree)
            return u.digest("https://github.com/test/test", "b"*40, ["app"])
        previous = digest()
        tree["tree"].append({"path": "README", "sha": "c"*40})
        self.assertEqual(previous, digest())
        tree["truncated"] = True
        with self.assertRaises(ValueError):
            digest()

    def test_homepage(self):
        raw = ('function read_switch_links(swname) { command("swconfig dev switch0 show 2>/dev/null"); }\n'
               'function is_physical_wired_dev() { command("ip neigh show 2>/dev/null"); }')
        fixed = m.patch_snapshot(raw)
        m.verify_snapshot(fixed)
        for bad in (raw, fixed + 'command("swconfig dev switch0 show");', fixed.replace("get link", "show")):
            with self.assertRaises(ValueError):
                m.verify_snapshot(bad)

    def test_driver_watch_notify(self):
        info = {
            "pinned": {"source": "a"*40, "patches": "b"*40},
            "slugs": {"padavan": "padavanonly/immortalwrt-mt798x-6.6", "patches": "ahuangdadada/openwrt-7dr7299-build"},
            "state": {
                "ahuang_patches": "c"*40,
                "padavan_pr446": "d"*40,
                "padavan_pr446_state": "open",
                "padavan_branch_drivers": "e"*40,
            },
            "updates": {"ahuang_patches": True, "padavan_pr446": True, "padavan_branch_merged": False},
            "has_updates": True,
            "details": {
                "pr_state": "open",
                "pr_updated": "2026-12-09",
                "pr_recent": [{"sha": "ddddddd", "date": "2026-12-09", "subject": "wifi fix"}],
                "patch_recent": [{"sha": "ccccccc", "date": "2026-12-10", "subject": "017 patch"}],
                "branch_recent": [{"sha": "eeeeeee", "date": "2026-12-08", "subject": "mtk drv"}],
            },
        }
        body = dw.format_report(info)
        self.assertEqual(dw.parse_issue_state(body), info["state"])

        with patch.object(dw, "gh_json", side_effect=[{"has_issues": False}]):
            self.assertEqual(dw.notify_issue("o/r", info), "issues-disabled")

        with patch.object(dw, "gh_json", side_effect=[{"has_issues": True}, [{"number": 1, "state": "closed", "body": body}]]):
            self.assertEqual(dw.notify_issue("o/r", info), "unchanged")

        old_body = dw.format_report({**info, "state": {**info["state"], "ahuang_patches": "b"*40}})
        with patch.object(dw, "gh_json", side_effect=[{"has_issues": True}, [{"number": 2, "state": "open", "body": old_body}]]), \
                patch.object(dw.subprocess, "run") as run_mock:
            self.assertEqual(dw.notify_issue("o/r", info), "updated")
            self.assertEqual(run_mock.call_count, 2)

        with patch.object(dw, "gh_json", side_effect=[{"has_issues": True}, []]), \
                patch.object(dw.subprocess, "run") as run_mock:
            self.assertEqual(dw.notify_issue("o/r", info), "created")
            self.assertEqual(run_mock.call_count, 1)


if __name__ == "__main__":
    unittest.main()
