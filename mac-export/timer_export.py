"""区间导出 on the Mac mini.

Any device's 📊 区间导出 button writes timer_export_req.json ({"ts": ms, "device": ...}) into
the sync gist. This script (launchd, every minute) picks the request up, computes each
task's completions since the previous 区间导出 from timer_data.json, writes the CSV into the
Mac mini's Dropbox folder, then records the new baseline + an ack in timer_export_base.json.

The baseline lives in its own gist file that only this script writes, so it can't be
reverted by a device's stale queue winning a merge. On the very first run it's seeded from
the per-task _expBaseCount / _expBaseSeg fields the page used to keep, so the first export
here continues from the last browser-side 区间导出.

Env: TIMER_GIST_TOKEN (GitHub token with gist scope), optional TIMER_GIST_ID,
TIMER_EXPORT_DIR (default ~/Dropbox/Data/ZW/Daily Task). --force exports even without a
pending request (for testing).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

API = "https://api.github.com"
DESC = "Timer Advanced — task data"
REQ_FILE, BASE_FILE, DATA_FILE = "timer_export_req.json", "timer_export_base.json", "timer_data.json"
SETTLE_MS = 10_000  # give the other devices' 3-second debounced pushes time to land
EXPORT_DIR = os.environ.get("TIMER_EXPORT_DIR") or os.path.expanduser("~/Dropbox/Data/ZW/Daily Task")
LISTS = ["tasks", "bigTasks", "heldTasks", "timeHeldTasks", "dayHeldTasks", "shelvedTasks", "done", "dailyDefs"]


def api(method, path, token, body=None, retries=2):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"token {token}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "timer-export",
    })
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError:
            raise
        except (TimeoutError, urllib.error.URLError):
            if attempt == retries:
                raise
            time.sleep(5)


def find_gist_id(token):
    # Same choice as the page's findGistId(): oldest matching gist among those used lately.
    matches = []
    for page in range(1, 6):
        lst = api("GET", f"/gists?per_page=100&page={page}", token)
        matches += [g for g in lst if g.get("description") == DESC]
        if len(lst) < 100:
            break
    if not matches:
        sys.exit("no 'Timer Advanced — task data' gist found for this token")
    now = time.time()
    ts = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    active = [g for g in matches if now - ts(g["updated_at"]) < 30 * 86400]
    return sorted(active or matches, key=lambda g: ts(g["created_at"]))[0]["id"]


def file_json(gist, name, token):
    f = gist.get("files", {}).get(name)
    if not f:
        return None
    raw = f.get("content")
    if f.get("truncated") or raw is None:  # gist API truncates content past ~1 MB
        req = urllib.request.Request(f["raw_url"], headers={"Authorization": f"token {token}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
    return json.loads(raw)


def collect(data):
    """Tasks in the page's forEachExportableTask() order, one entry per id. Several lists can
    hold a copy of the same task (a stale device's copy, done + defs), so counts take the max."""
    out = {}
    copies = [t for key in LISTS for t in (data.get(key) or [])]
    copies += [s.get("task") for s in (data.get("skippedTasks") or [])]
    for t in copies:
        if not t or t.get("type") == "once" or t.get("id") is None:
            continue
        key = str(t["id"])
        e = out.setdefault(key, {"name": t.get("name", ""), "count": 0, "seg": {},
                                 "base_count": 0, "base_seg": {}})
        e["count"] = max(e["count"], t.get("count") or 0)
        segs = dict(t.get("segCountsTotal") or {})
        for s, n in (t.get("segCounts") or {}).items():  # backfillSegCountsTotal()
            segs[s] = max(segs.get(s, 0), n or 0)
        for s, n in segs.items():
            e["seg"][s] = max(e["seg"].get(s, 0), n or 0)
        e["base_count"] = max(e["base_count"], t.get("_expBaseCount") or 0)
        for s, n in (t.get("_expBaseSeg") or {}).items():
            e["base_seg"][s] = max(e["base_seg"].get(s, 0), n or 0)
    return out


def main():
    token = os.environ.get("TIMER_GIST_TOKEN", "").strip()
    if not token:
        sys.exit("TIMER_GIST_TOKEN not set")
    gist_id = os.environ.get("TIMER_GIST_ID", "").strip() or find_gist_id(token)
    gist = api("GET", f"/gists/{gist_id}", token)
    req = file_json(gist, REQ_FILE, token) or {}
    base_doc = file_json(gist, BASE_FILE, token) or {}
    req_ts = req.get("ts") or 0
    force = "--force" in sys.argv
    if not force:
        if not req_ts or req_ts <= (base_doc.get("reqTs") or 0):
            return  # nothing pending
        if time.time() * 1000 - req_ts < SETTLE_MS:
            return  # just asked: let the asking device's (and others') pushes land first

    data = file_json(gist, DATA_FILE, token)
    if not data:
        sys.exit("timer_data.json missing from gist")
    tasks = collect(data)
    base = base_doc.get("base")  # None on the very first run → seed from the page's old fields

    rows = [["任务名", "小项", "本次统计次数"]]
    new_base = {}
    for tid, e in tasks.items():
        b = (base or {}).get(tid) if base is not None else {"count": e["base_count"], "seg": e["base_seg"]}
        b = b or {}
        parts = e["name"].split("/")
        if len(parts) <= 1:
            rows.append([e["name"], e["name"], e["count"] - (b.get("count") or 0)])
        else:
            bs = b.get("seg") or {}
            rows += [[e["name"], s, e["seg"].get(s, 0) - (bs.get(s) or 0)] for s in parts]
        new_base[tid] = {"count": e["count"], "seg": e["seg"]}
    # Tasks missing from this snapshot (deleted, or only on a device that hasn't pushed) keep
    # their old baseline instead of being reset to 0 and double-counted when they come back.
    for tid, b in (base or {}).items():
        new_base.setdefault(tid, b)

    stamp_src = datetime.fromtimestamp((req_ts or time.time() * 1000) / 1000)
    stamp = stamp_src.strftime("%Y-%m-%d_%H%M%S") + f"{stamp_src.microsecond // 1000:03d}"
    filename = f"任务完成次数_区间_{stamp}.csv"  # from the request's time: a retry overwrites, not duplicates
    os.makedirs(EXPORT_DIR, exist_ok=True)
    csv = "\r\n".join(",".join('"' + str(v).replace('"', '""') + '"' for v in r) for r in rows)
    with open(os.path.join(EXPORT_DIR, filename), "w", encoding="utf-8-sig", newline="") as f:
        f.write(csv)

    doc = {"reqTs": req_ts if not force else max(req_ts, base_doc.get("reqTs") or 0),
           "exportedAt": int(time.time() * 1000), "file": filename, "rows": len(rows) - 1,
           "base": new_base}
    api("PATCH", f"/gists/{gist_id}", token,
        {"files": {BASE_FILE: {"content": json.dumps(doc, ensure_ascii=False)}}})
    print(f"{datetime.now():%F %T} exported {filename} ({len(rows) - 1} rows)")


if __name__ == "__main__":
    main()
