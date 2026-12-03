import re, json, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

CHANNELS = [
    {"id": "UCbHff2V8pE55rMurkrYZSBg", "name": "الأحوال الجوية مع فؤاد"},
    {"id": "UCYugGbD2jJw3rMZR50XmJCg", "name": "طقس الفلاح المغربي"},
    {"id": "UCm9tejd_R9BtrsDw-qbsaXA", "name": "meteo com"},
]
NS = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}

def fetch_feed(channel_id):
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
    return data

def parse_feed(data, channel_name):
    root = ET.fromstring(data)
    out = []
    for entry in root.findall("atom:entry", NS):
        vid_el = entry.find("yt:videoId", NS)
        title_el = entry.find("atom:title", NS)
        pub_el = entry.find("atom:published", NS)
        if vid_el is None or title_el is None or pub_el is None:
            continue
        vid = vid_el.text.strip()
        title = title_el.text.strip()
        pub = pub_el.text.strip()
        out.append({"vid": vid, "title": title, "published": pub, "channel": channel_name})
    return out

def main():
    all_videos = []
    for ch in CHANNELS:
        try:
            data = fetch_feed(ch["id"])
            vids = parse_feed(data, ch["name"])
            all_videos.extend(vids)
        except Exception as e:
            print(f"WARN: fail {ch['id']}: {e}", file=sys.stderr)
    # sort newest first
    def parse_dt(s):
        try:
            return datetime.fromisoformat(s.replace("Z","+00:00"))
        except:
            return datetime.min.replace(tzinfo=timezone.utc)
    all_videos.sort(key=lambda v: parse_dt(v["published"]), reverse=True)
    all_videos = all_videos[:9]  # keep only 9 newest total from feeds

    path = "index.html"
    html = open(path, encoding="utf-8").read()
    m = re.search(r"(const NEWS\s*=\s*\[)(.*?)(\];\s*const WIRE)", html, re.DOTALL)
    if not m:
        print("NEWS block not found", file=sys.stderr)
        sys.exit(1)
    head, body, tail = m.group(1), m.group(2), m.group(3)
    existing_vids = set(re.findall(r'vid:"([^"]+)"', body))
    print(f"existing={len(existing_vids)} fetched={len(all_videos)}")

    new_items = []
    for v in all_videos:
        if v["vid"] in existing_vids:
            continue
        dt = parse_dt(v["published"])
        date_str = dt.strftime("%d/%m/%Y")
        title = v["title"]
        obj = {
            "vid": v["vid"],
            "date": date_str,
            "src": v["channel"],
            "tAr": title,
            "tFr": title,
            "dAr": f"فيديو جديد من {v['channel']} : {title} — شاهد آخر التطورات على طقس المغرب.",
            "dFr": f"Nouvelle vidéo de {v['channel']} : {title} — suivez les dernières prévisions météo au Maroc.",
        }
        line = "  {" + ", ".join(f"{k}:{json.dumps(val, ensure_ascii=False)}" for k,val in obj.items()) + "},"
        new_items.append(line)
        existing_vids.add(v["vid"])

    if not new_items:
        print("No new videos. Nothing to do.")
        return
    print(f"Adding {len(new_items)} new videos")
    # body starts with newline then entries; prepend new
    # keep everything, but cap list: remove oldest extras beyond 9 total
    # Count existing entries (each line with vid:)
    existing_lines = [ln for ln in body.splitlines() if 'vid:"' in ln]
    keep = max(0, 9 - len(new_items))
    kept = existing_lines[:keep]
    new_body = "\n" + "\n".join(new_items + kept) + "\n"
    new_html = html[:m.start()] + head + new_body + tail + html[m.end():]
    open(path, "w", encoding="utf-8").write(new_html)
    print("Updated index.html")

if __name__ == "__main__":
    main()
