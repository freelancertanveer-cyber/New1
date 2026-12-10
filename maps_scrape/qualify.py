#!/usr/bin/env python3
import csv, re
from collections import defaultdict

IN_FILE = "results_raw.csv"
OUT_FILE = "QUALIFIED_FINAL.csv"
RATING_MIN = 1.5
RATING_MAX = 4.2

def norm_name(name):
    n = (name or '').lower().strip()
    n = re.sub(r'[^a-z0-9]+', ' ', n)
    n = re.sub(r'\s+', ' ', n).strip()
    return n

def norm_phone(phone):
    return re.sub(r'\D', '', phone or '')

def main():
    with open(IN_FILE, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    total_extracted = len(rows)
    print(f"1. Total raw extracted: {total_extracted}")

    # Step 1: dedupe exact business_id (overlap between pages/queries)
    seen_bid = set()
    step1 = []
    for r in rows:
        bid = r.get('business_id','').strip()
        if bid and bid in seen_bid:
            continue
        if bid: seen_bid.add(bid)
        step1.append(r)

    # Step 1b: dedupe exact same phone number (same physical listing, diff business_id)
    seen_phone = set()
    step1b = []
    for r in step1:
        phone = norm_phone(r.get('phone_number',''))
        if phone and phone in seen_phone:
            continue
        if phone: seen_phone.add(phone)
        step1b.append(r)

    # Step 2: detect chains = same normalized name appears with 2+ distinct business_ids (multiple locations)
    name_to_bids = defaultdict(set)
    for r in step1b:
        nm = norm_name(r.get('name',''))
        bid = r.get('business_id','').strip()
        if nm:
            name_to_bids[nm].add(bid)

    chain_names = {nm for nm, bids in name_to_bids.items() if len(bids) > 1}
    print(f"   Chain brands detected (removed entirely): {len(chain_names)}")

    step2 = [r for r in step1b if norm_name(r.get('name','')) not in chain_names]
    removed_as_chain = len(step1b) - len(step2)
    print(f"   Rows removed as chain/multi-branch: {removed_as_chain}")
    print(f"   Rows after dedup + chain removal: {len(step2)}")

    # Step 3: require website
    step3 = [r for r in step2 if r.get('website','').strip()]
    print(f"\n3. With website (non-empty): {len(step3)}")

    # Step 4: rating qualification 1.5-4.2
    def rating_ok(r):
        try:
            rt = float(r.get('rating') or 0)
        except ValueError:
            return False
        return RATING_MIN <= rt <= RATING_MAX

    qualified = [r for r in step3 if rating_ok(r)]
    print(f"\n2. Qualified (rating {RATING_MIN}-{RATING_MAX}): {len(qualified)}")

    # Write final
    fieldnames = list(rows[0].keys()) if rows else []
    with open(OUT_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(qualified)

    print(f"\n=== FINAL SUMMARY ===")
    print(f"1. Total extracted (raw):        {total_extracted}")
    print(f"   After dedup + chain removal:  {len(step2)}")
    print(f"   With website:                 {len(step3)}")
    print(f"2. Qualified (rating 1.5-4.2):   {len(qualified)}")
    print(f"3. FINAL non-duplicate, website-only, qualified: {len(qualified)}")
    print(f"\nSaved to: {OUT_FILE}")

if __name__ == "__main__":
    main()
