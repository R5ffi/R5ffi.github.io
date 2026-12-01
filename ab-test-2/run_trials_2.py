"""
Follow-up A/B test (Test 2) for Iowa City Healthy Eats (MKTG:4400, Deliverable 3).

Same two pages as Test 1, but the outcome is a 1-to-7 rating instead of yes/no,
because Test 1 hit a ceiling (100% yes in both versions).

Runs 100 AI-visitor trials (50 A, 50 B) in the random order saved in
assignments.csv. Every trial is a brand-new API call with no memory of earlier
trials. Same model, same settings, same prompt word for word; only the page
text changes.

Writes:
  results.csv   one row per trial (version shown, rating, full raw output)
  analysis.txt  average rating in A and B, the difference, and the statistical tests

If it stops partway, just run it again. It continues where it left off.
Uses only built-in Python, nothing to install.
"""

import csv
import getpass
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))

MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 200
TEMPERATURE = 1.0

PROMPT_TEMPLATE = (
    "You are a University of Iowa student looking for somewhere to eat near campus. "
    "You found this page in a Google search, and you have other options open in other tabs. "
    "Read this web page. On a scale of 1 to 7, how likely are you to click into one of this "
    "site's guides to decide where to eat? 1 = definitely not, 4 = unsure, 7 = definitely. "
    "Be realistic. Reply with the number first, then one sentence of reasoning.\n\n"
    "<page>\n{page}</page>"
)

RESULTS = os.path.join(HERE, "results.csv")
ANALYSIS = os.path.join(HERE, "analysis.txt")
FIELDS = ["trial", "version", "timestamp_utc", "model_requested", "model_returned",
          "temperature", "max_tokens", "rating", "raw_output"]


def load_pages():
    pages = {}
    for v in ("A", "B"):
        with open(os.path.join(HERE, f"page-{v.lower()}.txt"), encoding="utf-8") as f:
            pages[v] = f.read()
    return pages


def load_assignments():
    with open(os.path.join(HERE, "assignments.csv"), encoding="utf-8") as f:
        return [(int(r["trial"]), r["version"]) for r in csv.DictReader(f)]


def done_trials():
    if not os.path.exists(RESULTS):
        return set()
    with open(RESULTS, encoding="utf-8") as f:
        return {int(r["trial"]) for r in csv.DictReader(f)}


def call_model(key, prompt):
    body = json.dumps({
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "temperature": TEMPERATURE,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=body, method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read())
    text = "".join(b.get("text", "") for b in data.get("content", []))
    return text.strip(), data.get("model", "")


def parse_rating(text):
    m = re.search(r"[1-7]", text)
    return m.group(0) if m else "unclear"


def run(key):
    pages = load_pages()
    assignments = load_assignments()
    done = done_trials()
    new_file = not os.path.exists(RESULTS)
    with open(RESULTS, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for trial, version in assignments:
            if trial in done:
                continue
            prompt = PROMPT_TEMPLATE.format(page=pages[version])
            for attempt in range(1, 6):
                try:
                    text, model_returned = call_model(key, prompt)
                    break
                except urllib.error.HTTPError as e:
                    msg = e.read().decode(errors="replace")
                    if e.code in (401, 403):
                        sys.exit(f"\nThe API key was rejected ({e.code}). Check you copied the whole key.\n{msg}")
                    if e.code == 400 and "credit" in msg.lower():
                        sys.exit("\nNo credit on the account. Add credit in Claude Console > Billing, then run again.")
                    print(f"  trial {trial}: error {e.code}, retrying ({attempt}/5)...")
                except Exception as e:
                    print(f"  trial {trial}: {e}, retrying ({attempt}/5)...")
                time.sleep(5 * attempt)
            else:
                sys.exit(f"\nStopped at trial {trial} after 5 failed tries. Run the script again to continue.")
            rating = parse_rating(text)
            w.writerow({
                "trial": trial, "version": version,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "model_requested": MODEL, "model_returned": model_returned,
                "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
                "rating": rating, "raw_output": text,
            })
            f.flush()
            print(f"Trial {trial:3d}/100  version {version}  ->  {rating}")


# ---------- statistics (built-in Python only) ----------

def _betacf(a, b, x):
    qab, qap, qam = a + b, a + 1, a - 1
    c, d = 1.0, 1 - qab * x / qap
    d = 1 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(c) > 1e-300 else 1 + aa / 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1 + aa / c if abs(c) > 1e-300 else 1 + aa / 1e-300
        de = d * c
        h *= de
        if abs(de - 1) < 1e-12:
            break
    return h


def _betainc(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_two_sided_p(t, df):
    return _betainc(df / 2, 0.5, df / (df + t * t))


def mean(x):
    return sum(x) / len(x)


def var(x):
    m = mean(x)
    return sum((v - m) ** 2 for v in x) / (len(x) - 1)


def mann_whitney(x, y):
    """Two-sided Mann-Whitney U test, normal approximation with tie correction."""
    allv = sorted([(v, 0) for v in x] + [(v, 1) for v in y])
    ranks, i, n = {}, 0, len(allv)
    rank_list = [0.0] * n
    tie_term = 0
    while i < n:
        j = i
        while j + 1 < n and allv[j + 1][0] == allv[i][0]:
            j += 1
        r = (i + j + 2) / 2
        for k in range(i, j + 1):
            rank_list[k] = r
        t = j - i + 1
        tie_term += t ** 3 - t
        i = j + 1
    r1 = sum(rank_list[k] for k in range(n) if allv[k][1] == 0)
    n1, n2 = len(x), len(y)
    u1 = r1 - n1 * (n1 + 1) / 2
    mu = n1 * n2 / 2
    sigma = math.sqrt(n1 * n2 / 12 * ((n1 + n2 + 1) - tie_term / ((n1 + n2) * (n1 + n2 - 1))))
    if sigma == 0:
        return u1, None
    z = (u1 - mu) / sigma
    return u1, math.erfc(abs(z) / math.sqrt(2))


def analyze():
    with open(RESULTS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out, data = [], {}
    for v in ("A", "B"):
        r = [x for x in rows if x["version"] == v]
        vals = [int(x["rating"]) for x in r if x["rating"] != "unclear"]
        unclear = len(r) - len(vals)
        data[v] = vals
        dist = ", ".join(f"{k}: {vals.count(k)}" for k in range(1, 8))
        sd = math.sqrt(var(vals)) if len(vals) > 1 else 0
        out.append(f"Version {v}: {len(r)} trials, {unclear} unclear, "
                   f"average rating {mean(vals):.2f} (SD {sd:.2f})")
        out.append(f"  ratings -> {dist}")
    a, b = data["A"], data["B"]
    out.append(f"\nDifference (B minus A): {mean(b) - mean(a):+.2f} points on the 1-7 scale")

    va, vb = var(a) / len(a), var(b) / len(b)
    if va + vb > 0:
        t = (mean(b) - mean(a)) / math.sqrt(va + vb)
        df = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1)) if va * vb > 0 else len(a) + len(b) - 2
        out.append(f"Welch's t-test (primary): t = {t:.2f}, df = {df:.1f}, p = {t_two_sided_p(t, df):.4f}")
    else:
        out.append("Welch's t-test (primary): not possible (every rating was the same)")
    u, p_mw = mann_whitney(a, b)
    if p_mw is None:
        out.append("Mann-Whitney U test (check): not possible (every rating was the same)")
    else:
        out.append(f"Mann-Whitney U test (check): U = {u:.1f}, p = {p_mw:.4f}")
    out.append("\nRule from the plan: support for the hypothesis = B's average rating higher "
               "than A's with p < 0.05 on Welch's t-test.")
    out.append("Unclear answers are left out of the averages and listed above. "
               "Every raw output is in results.csv.")
    report = "\n".join(out)
    with open(ANALYSIS, "w", encoding="utf-8") as f:
        f.write(report + "\n")
    print("\n" + report)


if __name__ == "__main__":
    key = os.environ.get("ANTHROPIC_API_KEY") or getpass.getpass(
        "Paste your API key and press Enter (it stays hidden while you paste): ").strip()
    run(key)
    if len(done_trials()) == 100:
        analyze()
        print(f"\nDone. Saved results.csv and analysis.txt in {HERE}")
