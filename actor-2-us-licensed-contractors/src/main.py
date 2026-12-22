"""US Licensed Home-Service Contractors B2B Leads Actor (WA, NYC, TX, OR Official APIs)."""
from __future__ import annotations
import argparse, asyncio, json, re, urllib.parse, urllib.request
from datetime import datetime, timezone
from typing import Any

ENDPOINTS = {
    "WA": ("https://data.wa.gov/resource/m8qx-ubtq.json", "city", "Washington Dept. of Labor & Industries"),
    "NYC": ("https://data.cityofnewyork.us/resource/w7w3-xahh.json", "address_city", "NYC Dept. of Consumer & Worker Protection"),
    "TX": ("https://data.texas.gov/resource/7358-krk7.json", "business_county", "Texas Dept. of Licensing & Regulation (TDLR)"),
    "OR": ("https://data.oregon.gov/resource/vhbr-cuaq.json", "city", "Oregon Building Codes Division"),
}

def _phone(v: Any) -> str:
    d = re.sub(r"\D", "", str(v or ""))
    if len(d) == 11 and d.startswith("1"):
        d = d[1:]
    return f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else ""

def normalize(jur: str, r: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if jur == "WA":
        rec = {
            "jurisdiction": "WA",
            "license_number": str(r.get("contractorlicensenumber") or ""),
            "business_name": (r.get("businessname") or "").strip(),
            "owner_or_principal": "",
            "trade_specialty": (r.get("specialtycode1desc") or r.get("contractorlicensetypecodedesc") or "").strip(),
            "phone": _phone(r.get("phonenumber")),
            "street_address": (r.get("address1") or "").strip(),
            "city": (r.get("city") or "").strip(),
            "state": (r.get("state") or "WA").strip(),
            "zip_code": str(r.get("zip") or "").strip(),
            "issue_date": str(r.get("licenseeffectivedate") or "")[:10],
            "expiration_date": str(r.get("licenseexpirationdate") or "")[:10],
            "status": (r.get("contractorlicensestatus") or "Active").strip(),
        }
    elif jur == "NYC":
        bldg = (r.get("address_building") or "").strip()
        st_name = (r.get("address_street_name") or "").strip()
        rec = {
            "jurisdiction": "NYC",
            "license_number": str(r.get("license_nbr") or ""),
            "business_name": (r.get("dba_trade_name") or r.get("business_name") or "").strip(),
            "owner_or_principal": (r.get("business_name") or "").strip(),
            "trade_specialty": (r.get("business_category") or "Home Improvement Contractor").strip(),
            "phone": _phone(r.get("contact_phone")),
            "street_address": f"{bldg} {st_name}".strip(),
            "city": (r.get("address_city") or "").strip(),
            "state": (r.get("address_state") or "NY").strip(),
            "zip_code": str(r.get("address_zip") or "").strip(),
            "issue_date": str(r.get("license_creation_date") or "")[:10],
            "expiration_date": str(r.get("lic_expir_dd") or "")[:10],
            "status": (r.get("license_status") or "").strip(),
        }
    elif jur == "TX":
        rec = {
            "jurisdiction": "TX",
            "license_number": str(r.get("license_number") or ""),
            "business_name": (r.get("business_name") or "").strip(),
            "owner_or_principal": (r.get("owner_name") or "").strip(),
            "trade_specialty": (r.get("license_type") or "").strip(),
            "phone": _phone(r.get("business_telephone")),
            "street_address": "",
            "city": (r.get("business_city_state_zip") or r.get("business_county") or "").strip(),
            "state": "TX",
            "zip_code": "",
            "issue_date": "",
            "expiration_date": str(r.get("license_expiration_date_mmddccyy") or ""),
            "status": "Active",
        }
    else:  # OR
        rec = {
            "jurisdiction": "OR",
            "license_number": str(r.get("licnbr") or ""),
            "business_name": (r.get("dba") or r.get("full_name") or "").strip(),
            "owner_or_principal": (r.get("full_name") or "").strip(),
            "trade_specialty": (r.get("profession") or r.get("lictype") or "").strip(),
            "phone": "",
            "street_address": (r.get("addr1") or "").strip(),
            "city": (r.get("city") or "").strip(),
            "state": (r.get("state") or "OR").strip(),
            "zip_code": str(r.get("zipcode") or "").strip(),
            "issue_date": "",
            "expiration_date": str(r.get("expiration_date") or ""),
            "status": (r.get("lic_status") or "").strip(),
        }
    score = 40 + (30 if rec["phone"] else 0) + (20 if rec["issue_date"].startswith(("2025", "2026")) else 10)
    rec["ai_agency_lead_score"] = min(100, score)
    rec["source_authority"] = ENDPOINTS[jur][2]
    rec["extracted_at_utc"] = now
    return rec

def fetch_contractors(jur: str, city: str = "", max_items: int = 50) -> list[dict[str, Any]]:
    j = jur.upper().strip()
    if j not in ENDPOINTS:
        return []
    base_url, city_col, _ = ENDPOINTS[j]
    params: dict[str, str] = {"$limit": str(min(max_items * 2, 1000))}
    wheres = []
    if j == "NYC":
        wheres.append("business_category='Home Improvement Contractor'")
    if city.strip():
        safe = city.strip().replace("'", "''").upper()
        wheres.append(f"upper({city_col}) like '%{safe}%'")
    if wheres:
        params["$where"] = " AND ".join(wheres)
    url = f"{base_url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "USLicensedContractorsActor/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        rows = json.loads(resp.read().decode("utf-8", errors="replace"))
    out = []
    for r in rows:
        n = normalize(j, r)
        if n["business_name"]:
            out.append(n)
            if len(out) >= max_items:
                break
    return out

async def apify_main() -> None:
    from apify import Actor
    async with Actor:
        inp = await Actor.get_input() or {}
        for j in inp.get("jurisdictions") or ["WA", "NYC", "TX", "OR"]:
            leads = fetch_contractors(j, city=inp.get("city", ""), max_items=int(inp.get("maxItemsPerJurisdiction", 100)))
            if leads:
                await Actor.push_data(leads)
            Actor.log.info(f"{j}: pushed {len(leads)} contractor leads")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local-test")
    a = p.parse_args()
    if a.local_test:
        res = []
        for j in ["WA", "NYC", "TX", "OR"]:
            res.extend(fetch_contractors(j, max_items=6))
        Path_out = open(a.local_test, "w", encoding="utf-8")
        json.dump(res, Path_out, indent=2)
        Path_out.close()
        print(f"CONTRACTOR_ACTOR_OK: {len(res)} real licensed contractors -> {a.local_test}")
    else:
        asyncio.run(apify_main())
