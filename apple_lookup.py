"""Fetch Apple Music NZ release lists for Release Radar's Apple-matched artists
and hand the raw results to the Radar. The Radar does all matching and saving."""
import json, os, sys, time, urllib.request, urllib.error

RADAR = os.environ["RADAR_URL"].rstrip("/")
TOKEN = os.environ["INGEST_TOKEN"]
BATCH, PER_ARTIST, PAUSE = 50, 25, 3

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
            raise SystemExit(f"HTTP {e.code} from {url.split('?')[0]}: {e.read()[:300]!r}")
        except urllib.error.URLError as e:
            if n < tries - 1:
                time.sleep(10); continue
            raise SystemExit(f"Network error on {url.split('?')[0]}: {e}")

ids = call(RADAR + "/ingest/apple/ids", auth=True)["ids"]
print(f"{len(ids)} Apple-matched artists")
sent = recent = 0
for i in range(0, len(ids), BATCH):
    chunk = ids[i:i + BATCH]
    res = call(f"https://itunes.apple.com/lookup?id={','.join(chunk)}&entity=album"
               f"&limit={PER_ARTIST}&sort=recent&country=nz")
    keep = ("wrapperType", "artistId", "artistName", "collectionId", "collectionName", "collectionType",
            "releaseDate", "trackCount", "collectionViewUrl", "artworkUrl100")
    results = [{k: r[k] for k in keep if k in r} for r in res.get("results", [])]
    out = call(RADAR + "/ingest/apple", json.dumps({"market": "nz", "ids": chunk, "results": results}).encode(), auth=True)
    sent += out.get("queued", 0); recent += out.get("recent_releases", 0)
    print(f"batch {i // BATCH + 1}: {out}")
    time.sleep(PAUSE)
print(f"done: {sent} artists sent, {recent} releases from the last 14 days")
if sent == 0:
    sys.exit("Nothing was accepted by the Radar")
