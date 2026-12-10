#!/usr/bin/env python3
import csv, requests, time, sys, json, os

API_KEY = os.environ.get("SCRAPER_TECH_KEY", "")
API_URL = "https://api.scraper.tech/searchmaps.php"
QUERIES_FILE = "queries.csv"
OUT_FILE = "results_raw.csv"
PROGRESS_FILE = "progress.txt"
MAX_PAGES_PER_QUERY = 15   # 15*20 = up to 300 results per query, safety cap
LIMIT = 20

FIELDS = ["query_industry","query_keyword","query_location","query_country","query_text",
          "business_id","place_id","name","phone_number","full_address","website",
          "rating","review_count","category","city","latitude","longitude",
          "is_permanently_closed","is_temporarily_closed"]

def load_queries():
    rows=[]
    with open(QUERIES_FILE, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows

def load_done():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE) as f:
            return set(int(x) for x in f.read().split() if x.strip())
    return set()

def mark_done(idx):
    with open(PROGRESS_FILE, 'a') as f:
        f.write(str(idx)+"\n")

def fetch_page(query, offset, country):
    try:
        r = requests.get(API_URL, headers={"scraper-key": API_KEY},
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

def main():
    queries = load_queries()
    done = load_done()
    total = len(queries)
    print(f"Total queries: {total}, already done: {len(done)}", flush=True)

    file_exists = os.path.exists(OUT_FILE) and os.path.getsize(OUT_FILE) > 0
    with open(OUT_FILE, 'a', newline='', encoding='utf-8') as outf:
        writer = csv.DictWriter(outf, fieldnames=FIELDS)
        if not file_exists:
            writer.writeheader()

        for idx, row in enumerate(queries):
            if idx in done:
                continue
            qtext = row["Google Search Query"].strip()
            country = "gb"
            offset = 0
            total_rows_this_query = 0
            seen_ids = set()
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
                    writer.writerow({
                        "query_industry": row["Industry"],
                        "query_keyword": row["Keyword"],
                        "query_location": row["Location"],
                        "query_country": row["Country"],
                        "query_text": qtext,
                        "business_id": bid,
                        "place_id": b.get("place_id",""),
                        "name": b.get("name",""),
                        "phone_number": b.get("phone_number",""),
                        "full_address": b.get("full_address",""),
                        "website": b.get("website",""),
                        "rating": b.get("rating",""),
                        "review_count": b.get("review_count",""),
                        "category": ";".join(cats) if cats else "",
                        "city": b.get("city",""),
                        "latitude": b.get("latitude",""),
                        "longitude": b.get("longitude",""),
                        "is_permanently_closed": b.get("is_permanently_closed",""),
                        "is_temporarily_closed": b.get("is_temporarily_closed",""),
                    })
                total_rows_this_query += new_count
                outf.flush()
                if len(businesses) < LIMIT or new_count == 0:
                    break
                offset += LIMIT
                time.sleep(0.3)

            print(f"[{idx+1}/{total}] '{qtext}' -> {total_rows_this_query} businesses", flush=True)
            mark_done(idx)
            time.sleep(0.4)

    print("DONE ALL QUERIES", flush=True)

if __name__ == "__main__":
    main()
