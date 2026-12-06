import os, bms_watch as b, types
os.environ["BMS_STATE"] = "/tmp/st.json"
b.STATE_FILE = b.Path("/tmp/st.json"); b.STATE_FILE.unlink(missing_ok=True)
payload = {"ShowDetails": [{"Date": "20261212", "Event": [{"EventTitle": "Avatar: Fire and Ash",
  "ChildEvents": [{"EventDimension": "IMAX 3D", "EventLanguage": "English", "EventName": "x", "ShowTimes": [{"ShowDateTime": "1000"}, {"ShowDateTime": "1400"}]}]}]}]}
assert b.find_matches(payload, "avatar", "20261212")
assert b.find_matches(payload, "avatar", "20261212", "imax 3d")
assert not b.find_matches(payload, "avatar", "20261212", "2D")
assert not b.find_matches(payload, "avatar", "20261213")
assert b.find_matches(payload, "avatar", "20261212", None, "english")
assert not b.find_matches(payload, "avatar", "20261212", None, "tamil")
assert not b.find_matches({"ShowDetails": []}, "avatar", "20261212")
sent = []; b.notify = lambda t, m: sent.append(m)
b.fetch_shows = lambda *a: payload
args = types.SimpleNamespace(movie="avatar", date="20261212", region="BANG", format=None, language=None)
assert b.run_check(args, ["PVBL"]) and len(sent) == 1
assert b.run_check(args, ["PVBL"]) and len(sent) == 1   # deduped
b.fetch_shows = lambda *a: {"ShowDetails": []}
assert not b.run_check(types.SimpleNamespace(movie="avatar", date="20261212", region="BANG", format=None, language=None), ["OTHER"])
print("all ok")

# --- track mode ---
import types as T
b.STATE_FILE = b.Path("/tmp/st2.json"); b.STATE_FILE.unlink(missing_ok=True)
sent.clear()
def mk(times, d="20261217"): return {"ShowDetails":[{"Date":d,"Event":[{"EventTitle":"Avengers: Doomsday","ChildEvents":[{"EventDimension":"3D","EventLanguage":"English","ShowTimes":[{"ShowDateTime":t} for t in times]}]}]}]}
cur = {"t": ["202612171310"]}
b.fetch_shows = lambda c, r, d: mk(cur["t"] if d == "20261217" else [], d)
a = T.SimpleNamespace(start="20261217", days=3, movie=["doomsday","dune"], cinema=["PGMV"], region="CHEN", language="english", format=None)
b.run_track(a); assert len(sent) == 1 and "Tracking" in sent[0]      # baseline, startup ping only
b.run_track(a); assert len(sent) == 1                                 # nothing new
cur["t"] = ["202612171310", "202612172020"]
b.run_track(a); assert len(sent) == 2 and "20:20" in sent[1]          # new show alerts
b.run_track(a); assert len(sent) == 2
print("track ok")
