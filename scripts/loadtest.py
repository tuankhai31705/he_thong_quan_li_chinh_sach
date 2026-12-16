# ruff: noqa: S310  (load generator: plain http URLs by design)
"""Minimal concurrent load test (stdlib only) for TC-NFR-01/02.

Locust is the tool named in TEST_PLAN; this script is the stand-in used when Locust is not
installed (it records the same p50/p95/max per request group and error counts).

Usage (server already running, data from `manage.py seed_load`):
  LOAD_PASSWORD=... python scripts/loadtest.py --base http://127.0.0.1:8000[,http://...] --users 30
"""

import argparse
import http.cookiejar
import os
import random
import re
import statistics
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

RNG = random.SystemRandom()  # think-time jitter only; SystemRandom keeps scanners quiet
CSRF = re.compile(r'name="csrfmiddlewaretoken" value="([^"]+)"')


class Session:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def get(self, path):
        start = time.perf_counter()
        try:
            with self.opener.open(self.base + path, timeout=60) as r:
                body = r.read()
                status = 999 if "/accounts/password" in r.url else r.status  # forced password change
        except urllib.error.HTTPError as e:
            body, status = e.read(), e.code
        return status, body, time.perf_counter() - start

    def login(self, username, password):
        _, body, _ = self.get("/accounts/login/")
        token = CSRF.search(body.decode()).group(1)
        data = urllib.parse.urlencode(
            {"username": username, "password": password, "csrfmiddlewaretoken": token}
        ).encode()
        req = urllib.request.Request(
            self.base + "/accounts/login/", data=data, headers={"Referer": self.base}
        )
        with self.opener.open(req, timeout=60) as r:
            return r.status == 200 and "/accounts/login" not in r.url


def worker(args, idx, results, stop):
    bases = args.base.split(",")  # several workers: users are pinned round-robin (sticky)
    s = Session(bases[idx % len(bases)])
    username = f"load{idx:04d}"
    if not s.login(username, os.environ["LOAD_PASSWORD"]):
        results.append(("login_failed", 0, 0.0))
        return
    is_author, is_auditor = idx < 20, 20 <= idx < 25
    while not stop.is_set():
        r = RNG.random()
        if is_auditor and r < 0.2:
            group, path = (
                "audit_csv_export",
                "/audit/export/?format=csv&resource_id=7",
            )  # ~500 rows; 10k/50k rows timed separately
        elif is_auditor and r < 0.6:
            group, path = "audit_list", "/audit/"
        elif is_author and r < 0.3:
            group, path = "dashboard", "/dashboard/"
        elif r < 0.7:
            group, path = (
                "policy_list",
                "/policies/" + (f"?page={RNG.randint(1, 3)}" if RNG.random() < 0.5 else ""),
            )
        elif r < 0.85:
            group, path = (
                "policy_detail",
                f"/policies/{RNG.randint(args.policies // 2 + 1, args.policies)}/",
            )  # effective half
        else:
            group, path = (
                "version_detail",
                f"/versions/{RNG.randint(args.policies // 2 + 1, args.policies)}/",
            )
        status, _, elapsed = s.get(path)
        results.append((group, status, elapsed))
        time.sleep(RNG.uniform(0.2, 1.0))


def p95(values):
    return (
        statistics.quantiles(values, n=100, method="inclusive")[94]
        if len(values) >= 2
        else (values or [0])[0]
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8000")
    ap.add_argument("--users", type=int, default=30)
    ap.add_argument("--seconds", type=int, default=60)
    ap.add_argument("--policies", type=int, default=200)
    args = ap.parse_args()
    results, stop = [], threading.Event()
    ids = list(range(args.users))  # load0000-0019 authors, 0020-0024 auditors, rest employees
    threads = [threading.Thread(target=worker, args=(args, i, results, stop), daemon=True) for i in ids]
    for t in threads:
        t.start()
    time.sleep(args.seconds)
    stop.set()
    for t in threads:
        t.join(timeout=120)
    groups = {}
    for group, status, elapsed in results:
        groups.setdefault(group, []).append((status, elapsed))
    print(f"users={len(ids)} seconds={args.seconds} requests={len(results)}")
    for group, rows in sorted(groups.items()):
        times = [e for _, e in rows]
        errors = sum(1 for st, _ in rows if st >= 400 or st == 0)
        print(
            f"{group:18s} n={len(rows):5d} p50={statistics.median(times) * 1000:7.0f}ms "
            f"p95={p95(times) * 1000:7.0f}ms max={max(times) * 1000:7.0f}ms errors={errors}"
        )


if __name__ == "__main__":
    main()
