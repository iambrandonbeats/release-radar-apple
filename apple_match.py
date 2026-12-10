"""Propose Apple Music IDs for Release Radar artists that have no firm Apple match.
For each artist: take up to 5 releases from their Deezer page, look the barcodes (UPCs)
up on Apple, and send what Apple returns to the Radar. The Radar counts the votes and
stores a proposal only; nothing is switched on until it is reviewed."""
import json, os, sys, time, urllib.request, urllib.error

RADAR = os.environ["RADAR_URL"].rstrip("/")
TOKEN = os.environ["INGEST_TOKEN"]
PER_RUN = int(os.environ.get("MATCH_PER_RUN", "50"))

def call(url, data=None, auth=False, tries=3):
    for n in range(tries):
        req = urllib.request.Request(url, data=data, method="POST" if data else "GET")
        req.add_header("User-Agent", "ReleaseRadar-GitHub/1.0")
        if auth:
            req.add_header("Authorization", "Bearer " + TOKEN)
        if data:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and n < tries - 1:
                time.sleep(20 * (n + 1)); continue
            raise SystemExit(f"HTTP {e.code} from {url.split('?')[0]}")
        except urllib.error.URLError as e:
            if n < tries - 1:
                time.sleep(10); continue
            raise SystemExit(f"Network error on {url.split('?')[0]}: {e}")

todo = call(f"{RADAR}/ingest/match/todo?limit={PER_RUN}", auth=True)["todo"]
print(f"{len(todo)} artists to match")
out = []
for a in todo:
    albums = (call(f"https://api.deezer.com/artist/{a['deezer_id']}/albums?limit=25") or {}).get("data") or []
    albums.sort(key=lambda x: (x.get("record_type") == "single", x.get("release_date") or ""), reverse=False)
    upcs = []
    for al in albums[:8]:
        d = call(f"https://api.deezer.com/album/{al['id']}") or {}
        if d.get("upc") and d["upc"] not in upcs:
            upcs.append(d["upc"])
        if len(upcs) >= 5:
            break
        time.sleep(0.25)
    apple = []
    if upcs:
        r = call(f"https://itunes.apple.com/lookup?upc={','.join(upcs)}&country=nz")
        apple = [{"wrapperType": x.get("wrapperType"), "artistId": x.get("artistId"),
                  "artistName": x.get("artistName"), "collectionName": x.get("collectionName")}
                 for x in r.get("results", [])]
        time.sleep(3)
    out.append({"artist_id": a["artist_id"], "deezer_id": a["deezer_id"], "upcs": upcs, "apple": apple})
    if len(out) >= 25:
        print(call(RADAR + "/ingest/match", json.dumps({"results": out}).encode(), auth=True)); out = []
if out:
    print(call(RADAR + "/ingest/match", json.dumps({"results": out}).encode(), auth=True))
print("done")
