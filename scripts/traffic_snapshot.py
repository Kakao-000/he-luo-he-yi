# -*- coding: utf-8 -*-
"""每日流量快照：用仓库内置 GITHUB_TOKEN 抓取流量数据，写入 stats/traffic.json。

由 .github/workflows/traffic.yml 定时调用；结果随仓库公开，任何人（含定时会话）
直接读 raw 文件即可，无需任何外部 token。
"""
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

REPO = os.environ["REPO"]
TOKEN = os.environ["GH_TOKEN"]
OUT = "stats/traffic.json"
CST = timezone(timedelta(hours=8))


def api(path):
    req = urllib.request.Request(
        "https://api.github.com/repos/%s%s" % (REPO, path),
        headers={
            "Authorization": "Bearer " + TOKEN,
            "Accept": "application/vnd.github+json",
            "User-Agent": "he-luo-he-yi-traffic",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def try_api(path):
    try:
        return api(path), None
    except urllib.error.HTTPError as e:
        return None, "HTTP %s: %s" % (e.code, e.read().decode("utf-8", "ignore")[:200])
    except Exception as e:  # 网络类错误
        return None, "%s: %s" % (type(e).__name__, e)


def main():
    repo, err = try_api("")
    views, err_v = try_api("/traffic/views")
    clones, err_c = try_api("/traffic/clones")
    refs, _ = try_api("/traffic/popular/referrers")
    rels, _ = try_api("/releases")

    entry = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo": None if not repo else {
            "stars": repo["stargazers_count"],
            "forks": repo["forks_count"],
            "watchers": repo["subscribers_count"],
            "open_issues": repo["open_issues_count"],
        },
        "views": None if not views else {
            "count": views["count"],
            "uniques": views["uniques"],
            "daily": [{"date": d["timestamp"][:10], "count": d["count"], "uniques": d["uniques"]}
                      for d in views["views"]],
        },
        "clones": None if not clones else {
            "count": clones["count"],
            "uniques": clones["uniques"],
            "daily": [{"date": d["timestamp"][:10], "count": d["count"], "uniques": d["uniques"]}
                      for d in clones["clones"]],
        },
        "referrers": [] if not refs else [
            {"name": r["referrer"], "count": r["count"], "uniques": r["uniques"]} for r in refs
        ],
        "releases": [] if not rels else [
            {"tag": r["tag_name"], "assets": [
                {"name": a["name"], "downloads": a["download_count"]} for a in r["assets"]]}
            for r in rels
        ],
        "errors": {k: v for k, v in {"repo": err, "views": err_v, "clones": err_c}.items() if v},
    }

    history = []
    if os.path.exists(OUT):
        try:
            with open(OUT, encoding="utf-8") as f:
                history = json.load(f).get("history", [])
        except Exception:
            history = []

    today = datetime.now(CST).strftime("%Y-%m-%d")
    if repo:
        history = [h for h in history if h.get("date") != today]
        history.append({
            "date": today,
            "views_total": entry["views"]["count"] if entry["views"] else None,
            "views_uniques": entry["views"]["uniques"] if entry["views"] else None,
            "clones_total": entry["clones"]["count"] if entry["clones"] else None,
            "clones_uniques": entry["clones"]["uniques"] if entry["clones"] else None,
            "stars": entry["repo"]["stars"],
            "forks": entry["repo"]["forks"],
            "watchers": entry["repo"]["watchers"],
            "issues": entry["repo"]["open_issues"],
        })
    history = history[-180:]

    os.makedirs("stats", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"latest": entry, "history": history}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", OUT, "history days:", len(history), "errors:", entry["errors"])


if __name__ == "__main__":
    main()
