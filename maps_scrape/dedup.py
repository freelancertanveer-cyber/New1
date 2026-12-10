#!/usr/bin/env python3
import csv, re

IN_FILE = "results_raw.csv"
OUT_FILE = "results_deduped.csv"

def norm_name(name):
    n = name.lower().strip()
    n = re.sub(r'[^a-z0-9]+', ' ', n)
    n = re.sub(r'\s+', ' ', n).strip()
    # strip common branch/location suffixes like "- manchester", "(oldham)"
    n = re.sub(r'\b(branch|store|shop|location)\b', '', n).strip()
    return n

def norm_phone(phone):
    return re.sub(r'\D', '', phone or '')

def main():
    seen_business_id = set()
    seen_name_city = set()   # (normalized_name, city) -> dedup same brand within same city only
    seen_phone = set()
    rows = []
    total_in = 0

    with open(IN_FILE, newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            total_in += 1
            bid = row.get('business_id','').strip()
            name = row.get('name','').strip()
            phone = norm_phone(row.get('phone_number',''))
            city = (row.get('city') or '').strip().lower()

            if bid and bid in seen_business_id:
                continue
            key_name_city = (norm_name(name), city)
            if name and key_name_city in seen_name_city:
                continue
            if phone and phone in seen_phone:
                continue

            if bid: seen_business_id.add(bid)
            if name: seen_name_city.add(key_name_city)
            if phone: seen_phone.add(phone)
            rows.append(row)

    with open(OUT_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Input rows: {total_in}")
    print(f"After dedup (business_id + name+city + phone): {len(rows)}")
    print(f"Removed as duplicates: {total_in - len(rows)}")

if __name__ == "__main__":
    main()
