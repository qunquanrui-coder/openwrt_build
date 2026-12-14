#!/usr/bin/env python3
"""Monitor upstream 7DR7299 network/Wi-Fi driver sources and notify via GitHub Issue."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from builder.common import ROOT, read_toml
from builder.sources import request

WATCH_MARKER = "<!-- 7299-driver-watch -->"
STATE_RE = re.compile(r"<!-- 7299-driver-state:(\{[^\r\n]*\}) -->")
ISSUE_TITLE = "[7DR7299] 上游网卡/无线驱动更新提醒"
PADAVAN_PR = 446
PADAVAN_BRANCH = "openwrt-24.10-6.6"


def repo_slug(url):
    slug = url.rstrip("/").removesuffix(".git").removeprefix("https://github.com/")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", slug):
        raise ValueError("Unsupported GitHub repository: " + url)
    return slug


def api_json(endpoint):
    return json.loads(request("https://api.github.com/" + endpoint.lstrip("/")))


def commit_subject(item):
    msg = (item.get("commit", {}).get("message") or "").splitlines()
    return msg[0].strip() if msg else ""


def commit_date(item):
    return (item.get("commit", {}).get("committer", {}).get("date")
            or item.get("commit", {}).get("author", {}).get("date") or "")[:10]


def check_drivers(specs=None):
    specs = specs or read_toml(ROOT / "Config/profiles.toml")
    source = specs["sources"]["padavan-7dr7299"]
    profile = specs["profiles"]["7dr7299-mtk"]
    patches_cfg = profile["driver_patches"]

    padavan_slug = repo_slug(source["repository"])
    patch_slug = repo_slug(patches_cfg["repository"])
    pinned_source = source["pinned_commit"]
    pinned_patches = patches_cfg["commit"]

    pr = api_json(f"repos/{padavan_slug}/pulls/{PADAVAN_PR}")
    pr_head = pr["head"]["sha"]
    pr_state = "merged" if pr.get("merged") else pr.get("state", "unknown")
    pr_updated = (pr.get("updated_at") or "")[:10]

    branch_commits = api_json(f"repos/{padavan_slug}/commits?sha={PADAVAN_BRANCH}&path=package/mtk/drivers&per_page=3")
    branch_head = branch_commits[0]["sha"] if branch_commits else ""

    patch_commits = api_json(f"repos/{patch_slug}/commits?path=patches&per_page=5")
    patch_head = patch_commits[0]["sha"] if patch_commits else pinned_patches

    pr_recent = []
    if pr_head != pinned_source:
        try:
            pr_list = api_json(f"repos/{padavan_slug}/commits?sha={pr_head}&per_page=5")
            pr_recent = [
                dict(sha=c["sha"][:7], date=commit_date(c), subject=commit_subject(c))
                for c in pr_list[:5]
            ]
        except Exception:
            pr_recent = []

    patch_recent = []
    if patch_head != pinned_patches:
        for c in patch_commits:
            if c["sha"] == pinned_patches:
                break
            patch_recent.append(dict(sha=c["sha"][:7], date=commit_date(c), subject=commit_subject(c)))

    branch_recent = [
        dict(sha=c["sha"][:7], date=commit_date(c), subject=commit_subject(c))
        for c in branch_commits[:3]
    ]

    state = {
        "ahuang_patches": patch_head,
        "padavan_pr446": pr_head,
        "padavan_pr446_state": pr_state,
        "padavan_branch_drivers": branch_head,
    }
    updates = {
        "ahuang_patches": patch_head != pinned_patches,
        "padavan_pr446": pr_head != pinned_source,
        "padavan_branch_merged": pr_state == "merged",
    }
    return dict(
        pinned=dict(source=pinned_source, patches=pinned_patches),
        slugs=dict(padavan=padavan_slug, patches=patch_slug),
        state=state,
        updates=updates,
        has_updates=any(updates.values()),
        details=dict(
            pr_state=pr_state,
            pr_updated=pr_updated,
            pr_recent=pr_recent,
            patch_recent=patch_recent,
            branch_recent=branch_recent,
        ),
    )


def format_report(info):
    p = info["pinned"]
    s = info["state"]
    d = info["details"]
    slugs = info["slugs"]
    lines = [
        "### 7DR7299 上游网卡/无线驱动检查报告",
        "",
        "| 监控源 | 当前固件锁定 | 上游最新状态 | 是否有更新 |",
        "| :--- | :--- | :--- | :---: |",
        (f"| 驱动补丁仓 (`{slugs['patches']}` `patches/`) | `{p['patches'][:7]}` | "
         f"`{s['ahuang_patches'][:7]}` | {'🆕 有更新' if info['updates']['ahuang_patches'] else '✅ 无变化'} |"),
        (f"| 底层驱动 (`{slugs['padavan']}` PR #{PADAVAN_PR}) | `{p['source'][:7]}` | "
         f"`{s['padavan_pr446'][:7]}`（{d['pr_state']} · {d['pr_updated']}） | "
         f"{'🆕 有更新' if info['updates']['padavan_pr446'] else '✅ 无变化'} |"),
        (f"| 上游主分支驱动 (`{PADAVAN_BRANCH}` `package/mtk/drivers`) | — | "
         f"`{s['padavan_branch_drivers'][:7]}` | {'参考' if s['padavan_branch_drivers'] else '—'} |"),
        "",
    ]
    if d["patch_recent"]:
        lines.append("#### 驱动补丁仓新增提交（`patches/`）")
        for item in d["patch_recent"]:
            lines.append(f"- `{item['sha']}` ({item['date']}) {item['subject']}")
        lines.append("")
    if d["pr_recent"]:
        lines.append(f"#### `{slugs['padavan']}` PR #{PADAVAN_PR} 最近提交")
        for item in d["pr_recent"]:
            lines.append(f"- `{item['sha']}` ({item['date']}) {item['subject']}")
        lines.append("")
    if d["branch_recent"]:
        lines.append(f"#### `{PADAVAN_BRANCH}` 驱动目录最近提交")
        for item in d["branch_recent"]:
            lines.append(f"- `{item['sha']}` ({item['date']}) {item['subject']}")
        lines.append("")
    lines.extend([
        "> 本任务仅做自动监测与提醒，不会在未经审查的情况下自动更换内核或无线驱动，避免破坏保留配置升级或引入驱动回归。",
        "> 确认需要跟进时，更新 `Config/profiles.toml` 与 `Scripts/builder/hwifi.py` 的锁定版本并通过校验后即可编译发布。",
        "",
        WATCH_MARKER,
        "<!-- 7299-driver-state:" + json.dumps(s, sort_keys=True, separators=(",", ":")) + " -->",
    ])
    return "\n".join(lines) + "\n"


def parse_issue_state(body):
    if not body or WATCH_MARKER not in body:
        return None
    match = STATE_RE.search(body)
    if not match:
        return None
    try:
        data = json.loads(match[1])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def gh_json(endpoint):
    return json.loads(subprocess.check_output(["gh", "api", endpoint], text=True))


def notify_issue(repository, info):
    if not info["has_updates"]:
        print("No upstream 7DR7299 driver updates detected.")
        return "none"
    repo_meta = gh_json("repos/" + repository)
    if not repo_meta.get("has_issues"):
        print("GitHub Issues is disabled on this repository; skipping issue creation.")
        return "issues-disabled"
    issues = gh_json(f"repos/{repository}/issues?state=all&per_page=50")
    tracked = [item for item in issues if "pull_request" not in item and WATCH_MARKER in (item.get("body") or "")]
    for item in tracked:
        if parse_issue_state(item.get("body") or "") == info["state"]:
            print(f"Driver state already reported in issue #{item['number']}; skipping duplicate notification.")
            return "unchanged"
    body = format_report(info)
    open_issue = next((item for item in tracked if item.get("state") == "open"), None)
    if open_issue:
        number = str(open_issue["number"])
        subprocess.run(
            ["gh", "issue", "comment", number, "--repo", repository, "--body", body],
            check=True,
        )
        subprocess.run(
            ["gh", "issue", "edit", number, "--repo", repository, "--body", body],
            check=True,
        )
        print(f"Updated tracking issue #{number} with new driver changes.")
        return "updated"
    subprocess.run(
        ["gh", "issue", "create", "--repo", repository, "--title", ISSUE_TITLE, "--body", body],
        check=True,
    )
    print("Created new driver update notification issue.")
    return "created"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Report driver status without creating/updating issues.")
    args = parser.parse_args()
    info = check_drivers()
    report = format_report(info)
    print(report)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write("\n" + report + "\n")
    if args.dry_run:
        return
    repository = os.environ.get("GITHUB_REPOSITORY")
    if not repository:
        raise ValueError("GITHUB_REPOSITORY is required unless --dry-run is set")
    notify_issue(repository, info)


if __name__ == "__main__":
    main()
