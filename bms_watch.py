#!/usr/bin/env python3
"""bms_watch: get pinged when bookings open for a movie on a date at BookMyShow.

Adapted from deCodeIt/book-my-show-notification (GPL-3.0), slimmed down:
one file, one dependency (curl_cffi), phone alerts via Telegram / ntfy.

  python bms_watch.py venues BANG pvr            # find cinema codes
  python bms_watch.py check  --movie "Dhurandhar" --date 20261212 --region BANG --cinema PVBL
  python bms_watch.py watch  --movie "Dhurandhar" --date 20261212 --region BANG --cinema PVBL --cinema INBL

Run it from your own machine/phone (home IP). Cloud/datacenter IPs are often blocked by BMS.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

VENUES_URL = "https://in.bookmyshow.com/api/v2/mobile/venues"
SHOWTIMES_URL = "https://in.bookmyshow.com/api/v3/mobile/showtimes/byvenue"
STATE_FILE = Path(os.environ.get("BMS_STATE", Path.home() / ".bms_watch_state.json"))


def http_get(url, params=None):
    UA = ("Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) "
          "Chrome/126.0 Mobile Safari/537.36")
    try:
        from curl_cffi import requests  # impersonates Chrome TLS so Cloudflare lets us through

        r = requests.get(url, params=params, impersonate="chrome", timeout=30,
                         headers={"Accept": "application/json, text/plain, */*"})
        r.raise_for_status()
        return r.json()
    except ImportError:  # e.g. Termux where curl_cffi won't install: plain urllib, fine on home/mobile IPs
        q = url + ("?" + urllib.parse.urlencode(params) if params else "")
        req = urllib.request.Request(q, headers={"User-Agent": UA, "Accept": "application/json"})
        return json.loads(urllib.request.urlopen(req, timeout=30).read())


def list_venues(region, query=None):
    data = http_get(VENUES_URL, {"regionCode": region, "eventType": "MT"})
    venues = data.get("venues") or data.get("Venues") or []
    if query:
        q = query.lower()
        venues = [v for v in venues
                  if q in v.get("VenueName", "").lower() or q == v.get("VenueCode", "").lower()]
    return venues


def fetch_shows(venue_code, region, date):
    return http_get(SHOWTIMES_URL, {"dateCode": date, "venueCode": venue_code, "regionCode": region})


def find_matches(payload, movie, date, fmt=None, lang=None):
    """Return [(title, format, [showtimes])] for the movie on that date."""
    out = []
    movie = movie.lower()
    for day in payload.get("ShowDetails") or []:
        if day.get("Date") and date and str(day["Date"])[:8] != date:
            continue
        for ev in day.get("Event") or []:
            if movie not in (ev.get("EventTitle") or "").lower():
                continue
            for child in ev.get("ChildEvents") or []:
                dim = child.get("EventDimension") or ""
                if fmt and fmt.lower() != dim.lower():
                    continue
                cl = child.get("EventLanguage") or ""
                if lang and lang.lower() not in cl.lower():
                    continue
                dim = f"{cl} {dim}".strip()
                times = [s.get("ShowDateTime", "") for s in child.get("ShowTimes") or []]
                out.append((ev.get("EventTitle"), dim, child.get("EventName") or "", times))
    return out


# ---------- notifications ----------
def notify(title, message):
    print(f"\n*** {title}: {message}\n")
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        body = urllib.parse.urlencode({"chat_id": chat, "text": f"{title}\n{message}"}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", body, timeout=30)
    topic = os.environ.get("NTFY_TOPIC")
    if topic:
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", message.encode(),
                                     {"Title": title, "Priority": "high"})
        urllib.request.urlopen(req, timeout=30)


# ---------- state (alert once per movie/date/cinema) ----------
def load_state():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {}


def save_state(state):
    STATE_FILE.write_text(json.dumps(state))


def run_check(args, cinemas):
    state, found = load_state(), False
    for code in cinemas:
        key = f"{args.movie.lower()}|{args.date}|{code}|{args.format or ''}|{(args.language or '').lower()}"
        try:
            matches = find_matches(fetch_shows(code, args.region, args.date), args.movie, args.date, args.format, args.language)
        except Exception as e:  # network blip / block: log and carry on, next tick retries
            print(f"[{datetime.now():%H:%M}] {code}: error {e}", file=sys.stderr)
            continue
        if not matches:
            print(f"[{datetime.now():%H:%M}] {code}: not open yet")
            continue
        found = True
        if state.get(key):
            print(f"[{datetime.now():%H:%M}] {code}: open (already alerted)")
            continue
        lines = [f"{t} [{d}] {len(times)} shows, first {times[0] if times else '?'}" for t, d, _, times in matches]
        notify("Bookings OPEN", f"{args.movie} on {args.date} at {code}\n" + "\n".join(lines))
        state[key] = datetime.now().isoformat()
        save_state(state)
    return found


def fmt_time(t):
    return f"{t[8:10]}:{t[10:12]}" if len(t) >= 12 else t


def run_track(args):
    """Alert on NEW showtimes (any movie in --movie, any date in range, any cinema). First run = silent baseline."""
    from datetime import timedelta
    start = datetime.strptime(args.start, "%Y%m%d")
    dates = [(start + timedelta(days=i)).strftime("%Y%m%d") for i in range(args.days)]
    state = load_state()
    seen = set(state.get("seen", []))
    first = "seen" not in state
    new_lines = []
    for code in args.cinema:
        for d in dates:
            try:
                payload = fetch_shows(code, args.region, d)
            except Exception as e:
                print(f"[{datetime.now():%H:%M}] {code} {d}: error {e}", file=sys.stderr)
                continue
            for mv in args.movie:
                for title, dim, _, times in find_matches(payload, mv, d, args.format, args.language):
                    for t in times:
                        k = f"{code}|{d}|{title}|{dim}|{t}"
                        if k not in seen:
                            seen.add(k)
                            new_lines.append(f"{title} {d[6:]}/{d[4:6]} {fmt_time(t)} [{dim}] @ {code}")
    state["seen"] = sorted(seen)
    save_state(state)
    stamp = f"[{datetime.now():%H:%M}]"
    if first:
        print(f"{stamp} baseline saved: {len(seen)} existing shows (no alert)")
        notify("BMS watcher started", f"Tracking {', '.join(args.movie)} from {args.start} for {args.days} days. "
                                      f"{len(seen)} existing shows ignored; you'll be alerted on new ones.")
    elif new_lines:
        notify(f"{len(new_lines)} NEW show(s)!", "\n".join(new_lines[:15]))
    else:
        print(f"{stamp} no new shows ({len(seen)} known)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("venues", help="list cinemas in a region")
    v.add_argument("region")
    v.add_argument("query", nargs="?")
    for name in ("check", "watch"):
        p = sub.add_parser(name)
        p.add_argument("--movie", required=True, help="title substring, e.g. 'avatar'")
        p.add_argument("--date", required=True, help="YYYYMMDD")
        p.add_argument("--region", required=True, help="BMS region code, e.g. BANG, MUMBAI is MUMBAI, HYD")
        p.add_argument("--cinema", action="append", required=True, help="venue code, repeatable")
        p.add_argument("--language", help="e.g. english, tamil, hindi (optional)")
        p.add_argument("--format", help="exact format, e.g. 'IMAX 2D' (optional)")
        if name == "watch":
            p.add_argument("--interval", type=int, default=1800, help="seconds, default 1800 (30 min)")
            p.add_argument("--keep-going", action="store_true", help="don't exit after first alert")
    t = sub.add_parser("track", help="alert on NEW shows across dates/movies (loops)")
    t.add_argument("--movie", action="append", required=True, help="title substring, repeatable")
    t.add_argument("--from", dest="start", required=True, help="first date YYYYMMDD")
    t.add_argument("--days", type=int, default=7, help="how many days to watch from --from")
    t.add_argument("--region", required=True)
    t.add_argument("--cinema", action="append", required=True)
    t.add_argument("--language")
    t.add_argument("--format")
    t.add_argument("--interval", type=int, default=1800)
    a = ap.parse_args()

    if a.cmd == "venues":
        for x in list_venues(a.region, a.query):
            print(f'{x.get("VenueCode"):8} {x.get("VenueName")}')
        return
    if a.cmd == "track":
        while True:
            run_track(a)
            time.sleep(a.interval)
    if a.cmd == "check":
        sys.exit(0 if run_check(a, a.cinema) else 1)
    while True:  # watch
        if run_check(a, a.cinema) and not a.keep_going:
            break
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
