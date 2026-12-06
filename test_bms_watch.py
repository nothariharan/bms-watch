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
