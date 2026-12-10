#!/usr/bin/env python3
import csv, requests, time, os, threading
from concurrent.futures import ThreadPoolExecutor, as_completed

API_KEY = os.environ.get("SCRAPER_TECH_KEY", "")
API_URL = "https://api.scraper.tech/searchmaps.php"
QUERIES_FILE = "queries.csv"
OUT_FILE = "results_raw.csv"
PROGRESS_FILE = "progress.txt"
MAX_PAGES_PER_QUERY = 15
LIMIT = 20
WORKERS = 20

FIELDS = ["query_industry","query_keyword","query_location","query_country","query_text",
          "business_id","place_id","name","phone_number","full_address","website",
          "rating","review_count","category","city","latitude","longitude",
          "is_permanently_closed","is_temporarily_closed"]

write_lock = threading.Lock()
progress_lock = threading.Lock()

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(pool_connections=WORKERS*2, pool_maxsize=WORKERS*2, max_retries=3)
session.mount("https://", adapter)
session.mount("http://", adapter)

def load_queries():
    with open(QUERIES_FILE, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

def load_done():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE) as f:
            return set(int(x) for x in f.read().split() if x.strip())
    return set()

def mark_done(idx):
    with progress_lock:
        with open(PROGRESS_FILE, 'a') as f:
            f.write(str(idx)+"\n")

def fetch_page(query, offset, country):
    try:
        r = session.get(API_URL, headers={"scraper-key": API_KEY},
                          params={"query": query, "limit": LIMIT, "offset": offset,
                                   "country": country, "lang": "en"},
                          timeout=30)
        if r.status_code != 200:
            return None, f"http_{r.status_code}"
        data = r.json()
        if data.get("status") != "ok":
            return None, data.get("status","unknown")
        return data.get("data", []), None
    except Exception as e:
        return None, f"error:{str(e)[:60]}"

def process_query(idx, row, total):
    qtext = row["Google Search Query"].strip()
    country = "gb"
    offset = 0
    seen_ids = set()
    out_rows = []
    for page in range(MAX_PAGES_PER_QUERY):
        businesses, err = fetch_page(qtext, offset, country)
        if err:
            print(f"[{idx+1}/{total}] '{qtext}' page {page} ERROR: {err}", flush=True)
            break
        if not businesses:
            break
        new_count = 0
        for b in businesses:
            bid = b.get("business_id","")
            if bid in seen_ids:
                continue
            seen_ids.add(bid)
            new_count += 1
            cats = b.get("types", [])
            out_rows.append({
                "query_industry": row["Industry"], "query_keyword": row["Keyword"],
                "query_location": row["Location"], "query_country": row["Country"],
                "query_text": qtext, "business_id": bid, "place_id": b.get("place_id",""),
                "name": b.get("name",""), "phone_number": b.get("phone_number",""),
                "full_address": b.get("full_address",""), "website": b.get("website",""),
                "rating": b.get("rating",""), "review_count": b.get("review_count",""),
                "category": ";".join(cats) if cats else "", "city": b.get("city",""),
                "latitude": b.get("latitude",""), "longitude": b.get("longitude",""),
                "is_permanently_closed": b.get("is_permanently_closed",""),
                "is_temporarily_closed": b.get("is_temporarily_closed",""),
            })
        if len(businesses) < LIMIT or new_count == 0:
            break
        offset += LIMIT
        time.sleep(0.15)

    with write_lock:
        file_exists = os.path.exists(OUT_FILE) and os.path.getsize(OUT_FILE) > 0
        with open(OUT_FILE, 'a', newline='', encoding='utf-8') as outf:
            writer = csv.DictWriter(outf, fieldnames=FIELDS)
            if not file_exists:
                writer.writeheader()
            writer.writerows(out_rows)
    mark_done(idx)
    print(f"[{idx+1}/{total}] '{qtext}' -> {len(out_rows)} businesses", flush=True)
    return len(out_rows)

def main():
    queries = load_queries()
    done = load_done()
    total = len(queries)
    todo = [(i, r) for i, r in enumerate(queries) if i not in done]
    print(f"Total queries: {total}, already done: {len(done)}, remaining: {len(todo)}", flush=True)

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = [ex.submit(process_query, idx, row, total) for idx, row in todo]
        for f in as_completed(futures):
            f.result()

    print("DONE ALL QUERIES", flush=True)

if __name__ == "__main__":
    main()
