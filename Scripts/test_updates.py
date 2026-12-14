import json
import unittest
from datetime import date
from unittest.mock import patch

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


if __name__ == "__main__":
    unittest.main()
