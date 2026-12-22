"""US Licensed Childcare & Preschool B2B Leads Actor (7 Official State Registries).

Works both inside Apify Cloud (via `apify.Actor`, charging Pay-Per-Event per lead)
and standalone via CLI (`python3 -m src.main --local-test out.json`) with zero external deps.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

STATE_ENDPOINTS: dict[str, dict[str, str]] = {
    "NY": {
        "url": "https://data.ny.gov/resource/cb42-qumz.json",
        "city_field": "city",
        "source_authority": "NYS Office of Children and Family Services (OCFS)",
    },
    "TX": {
        "url": "https://data.texas.gov/resource/bc5r-88dy.json",
        "city_field": "city",
        "source_authority": "Texas Health and Human Services Commission (HHSC)",
    },
    "PA": {
        "url": "https://data.pa.gov/resource/ajn5-kaxt.json",
        "city_field": "facility_city",
        "source_authority": "Pennsylvania DHS Office of Child Development & Early Learning",
    },
    "NJ": {
        "url": "https://data.nj.gov/resource/cru5-4rmm.json",
        "city_field": "city",
        "source_authority": "New Jersey DCF Office of Licensing",
    },
    "WA": {
        "url": "https://data.wa.gov/resource/was8-3ni8.json",
        "city_field": "physicalcity",
        "source_authority": "Washington Dept. of Children, Youth & Families (DCYF)",
    },
    "CO": {
        "url": "https://data.colorado.gov/resource/a9rr-k8mu.json",
        "city_field": "city",
        "source_authority": "Colorado Dept. of Early Childhood (CDEC)",
    },
    "DE": {
        "url": "https://data.delaware.gov/resource/iuzd-3dbt.json",
        "city_field": "site_city",
        "source_authority": "Delaware Office of Early Learning (OEL)",
    },
}


def _to_int(val: Any) -> int:
    if val is None:
        return 0
    s = re.sub(r"[^\d]", "", str(val))
    return int(s) if s else 0


def _clean_phone(val: Any) -> str:
    if not val:
        return ""
    digits = re.sub(r"\D", "", str(val))
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    return str(val).strip()


def _clean_email(val: Any) -> str:
    if not val:
        return ""
    s = str(val).strip().lower()
    return s if "@" in s and "." in s.split("@")[-1] else ""


def _score_b2b_fit(rec: dict[str, Any]) -> int:
    """0-100 B2B SaaS / AI-Receptionist lead quality score based on capacity, contactability & center status."""
    score = 20
    cap = rec["licensed_capacity"]
    if cap >= 80:
        score += 35
    elif cap >= 40:
        score += 28
    elif cap >= 20:
        score += 18
    if rec["email"]:
        score += 25
    if rec["phone"]:
        score += 15
    if rec["contact_name"]:
        score += 5
    return min(100, score)


def normalize_row(state: str, raw: dict[str, Any]) -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if state == "NY":
        rec = {
            "state": "NY",
            "license_id": str(raw.get("facility_id", "")),
            "facility_name": (raw.get("facility_name") or "").strip(),
            "contact_name": (raw.get("provider_name") or "").strip(),
            "email": "",
            "phone": _clean_phone(raw.get("phone_number")),
            "street_address": (raw.get("street_name") or "Address on file with NYS OCFS").strip(),
            "city": (raw.get("city") or "").strip(),
            "county": (raw.get("county") or "").strip(),
            "zip_code": str(raw.get("zip_code") or "").strip(),
            "licensed_capacity": _to_int(raw.get("total_capacity")) or (
                _to_int(raw.get("infant_capacity"))
                + _to_int(raw.get("toddler_capacity"))
                + _to_int(raw.get("preschool_capacity"))
                + _to_int(raw.get("school_age_capacity"))
            ),
            "ages_served": (raw.get("capacity_description") or "").strip(),
            "operating_hours": "",
            "program_type": (raw.get("program_type") or "").strip(),
            "license_status": (raw.get("facility_status") or "").strip(),
        }
    elif state == "TX":
        rec = {
            "state": "TX",
            "license_id": str(raw.get("operation_number") or raw.get("operation_id") or ""),
            "facility_name": (raw.get("operation_name") or "").strip(),
            "contact_name": "",
            "email": _clean_email(raw.get("email_address")),
            "phone": _clean_phone(raw.get("phone_number")),
            "street_address": (raw.get("address_line") or raw.get("location_address") or "").strip(),
            "city": (raw.get("city") or "").strip(),
            "county": (raw.get("county") or "").strip(),
            "zip_code": str(raw.get("zipcode") or "").strip(),
            "licensed_capacity": _to_int(raw.get("total_capacity")),
            "ages_served": (raw.get("licensed_to_serve_ages") or "").strip(),
            "operating_hours": f"{raw.get('days_of_operation', '')} {raw.get('hours_of_operation', '')}".strip(),
            "program_type": (raw.get("operation_type") or "").strip(),
            "license_status": (raw.get("operation_status") or raw.get("type_of_issuance") or "").strip(),
        }
    elif state == "PA":
        rec = {
            "state": "PA",
            "license_id": str(raw.get("mpi_id") or raw.get("license_number") or ""),
            "facility_name": (raw.get("facility_name") or "").strip(),
            "contact_name": (raw.get("legal_entity_name") or "").strip(),
            "email": _clean_email(raw.get("facility_email")),
            "phone": _clean_phone(raw.get("facility_phone")),
            "street_address": (raw.get("facility_address") or "").strip(),
            "city": (raw.get("facility_city") or "").strip(),
            "county": (raw.get("facility_county") or "").strip(),
            "zip_code": str(raw.get("facility_zip_code") or "").strip(),
            "licensed_capacity": _to_int(raw.get("capacity")),
            "ages_served": "",
            "operating_hours": "",
            "program_type": (raw.get("provider_type") or "").strip(),
            "license_status": (raw.get("star_level") or "Active").strip(),
        }
    elif state == "NJ":
        insp = raw.get("inspections") if isinstance(raw.get("inspections"), dict) else {}
        rec = {
            "state": "NJ",
            "license_id": (insp.get("url") or "").split("/")[-1].replace(".shtml", ""),
            "facility_name": (raw.get("center") or "").strip(),
            "contact_name": "",
            "email": "",
            "phone": _clean_phone(raw.get("phone")),
            "street_address": (raw.get("addr1") or "").strip(),
            "city": (raw.get("city") or "").strip(),
            "county": (raw.get("county") or "").strip(),
            "zip_code": str(raw.get("zip") or "").strip(),
            "licensed_capacity": _to_int(raw.get("capacity")),
            "ages_served": (raw.get("ages") or "").strip(),
            "operating_hours": "",
            "program_type": "Licensed Child Care Center",
            "license_status": "Licensed",
        }
    elif state == "WA":
        rec = {
            "state": "WA",
            "license_id": str(raw.get("sspsprovidernumber") or raw.get("famlinkid") or ""),
            "facility_name": (raw.get("doingbusinessas") or raw.get("providername") or "").strip(),
            "contact_name": (raw.get("primarycontactpersonname") or "").strip(),
            "email": _clean_email(raw.get("primarycontactemail")),
            "phone": _clean_phone(raw.get("primarycontactphone")),
            "street_address": (raw.get("physicalstreetaddress") or "").strip(),
            "city": (raw.get("physicalcity") or "").strip(),
            "county": (raw.get("physicalcounty") or "").strip(),
            "zip_code": str(raw.get("physicalzip") or "").strip(),
            "licensed_capacity": _to_int(raw.get("licensecapacity")),
            "ages_served": f"{raw.get('startingage', '')} to {raw.get('endingage', '')}".strip(" to"),
            "operating_hours": "",
            "program_type": (raw.get("facilitytypegeneric") or "").strip(),
            "license_status": (raw.get("latestoperatingstatus") or "").strip(),
        }
    elif state == "CO":
        rec = {
            "state": "CO",
            "license_id": str(raw.get("provider_id") or ""),
            "facility_name": (raw.get("provider_name") or "").strip(),
            "contact_name": (raw.get("governing_body") or "").strip(),
            "email": "",
            "phone": "",
            "street_address": (raw.get("street_address") or "").strip(),
            "city": (raw.get("city") or "").strip(),
            "county": (raw.get("county") or "").strip(),
            "zip_code": str(raw.get("zip") or "").strip(),
            "licensed_capacity": _to_int(raw.get("total_licensed_capacity")),
            "ages_served": "",
            "operating_hours": "",
            "program_type": (raw.get("provider_service_type") or "").strip(),
            "license_status": "Licensed",
        }
    else:  # DE
        rec = {
            "state": "DE",
            "license_id": str(raw.get("resource_id") or ""),
            "facility_name": (raw.get("resource_name") or "").strip(),
            "contact_name": "",
            "email": "",
            "phone": _clean_phone(raw.get("phone_number")),
            "street_address": (raw.get("site_street_address") or "").strip(),
            "city": (raw.get("site_city") or "").strip(),
            "county": (raw.get("site_county") or "").strip(),
            "zip_code": str(raw.get("site_zip_code") or "").strip(),
            "licensed_capacity": _to_int(raw.get("capacity")),
            "ages_served": (raw.get("age_range") or raw.get("age_group") or "").strip(),
            "operating_hours": f"{raw.get('site_opens_at', '')} - {raw.get('site_closes_at', '')}".strip(" -"),
            "program_type": (raw.get("resource_type") or "").strip(),
            "license_status": "Licensed",
        }

    rec["source_authority"] = STATE_ENDPOINTS[state]["source_authority"]
    rec["extracted_at_utc"] = now_iso
    rec["after_hours_ai_fit_score"] = _score_b2b_fit(rec)
    return rec


def fetch_state_leads(
    state: str,
    city: str = "",
    min_capacity: int = 20,
    require_contact: bool = True,
    max_items: int = 100,
) -> list[dict[str, Any]]:
    st = state.upper().strip()
    if st not in STATE_ENDPOINTS:
        return []
    cfg = STATE_ENDPOINTS[st]
    results: list[dict[str, Any]] = []
    offset = 0
    batch_size = min(max(max_items * 3, 100), 1000)

    while len(results) < max_items and offset < 10000:
        params: dict[str, str] = {"$limit": str(batch_size), "$offset": str(offset)}
        if city.strip():
            safe_city = city.strip().replace("'", "''").upper()
            params["$where"] = f"upper({cfg['city_field']}) like '%{safe_city}%'"
        url = f"{cfg['url']}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "USChildcareLeadsActor/1.0"})
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw_rows = json.loads(resp.read().decode("utf-8", errors="replace"))
        if not raw_rows:
            break
        for r in raw_rows:
            norm = normalize_row(st, r)
            if not norm["facility_name"]:
                continue
            if norm["licensed_capacity"] < min_capacity:
                continue
            if require_contact and not (norm["phone"] or norm["email"]):
                continue
            results.append(norm)
            if len(results) >= max_items:
                break
        if len(raw_rows) < batch_size:
            break
        offset += batch_size

    return results


async def apify_main() -> None:
    from apify import Actor  # type: ignore

    async with Actor:
        inp = await Actor.get_input() or {}
        states = inp.get("states") or ["NY", "PA", "WA", "NJ", "TX"]
        city = inp.get("city") or ""
        min_cap = int(inp.get("minCapacity", 20))
        req_contact = bool(inp.get("requireDirectContact", True))
        max_per = int(inp.get("maxItemsPerState", 100))

        total_pushed = 0
        for st in states:
            Actor.log.info(f"Extracting official licensing leads for state={st} (minCapacity={min_cap})...")
            leads = fetch_state_leads(st, city=city, min_capacity=min_cap, require_contact=req_contact, max_items=max_per)
            if leads:
                await Actor.push_data(leads)
                total_pushed += len(leads)
            Actor.log.info(f"State {st}: pushed {len(leads)} verified leads.")
        Actor.log.info(f"Run complete. Total verified B2B leads pushed: {total_pushed}")


def cli_test(out_path: str) -> None:
    all_leads: list[dict[str, Any]] = []
    for st in ["NY", "PA", "WA", "NJ", "DE"]:
        city_q = "Brooklyn" if st == "NY" else ""
        batch = fetch_state_leads(st, city=city_q, min_capacity=25, require_contact=True, max_items=6)
        all_leads.extend(batch)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_leads, f, indent=2, ensure_ascii=False)
    print(f"Verified live test: extracted {len(all_leads)} real licensed centers across 5 states -> {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-test", help="Run standalone live extraction test to JSON path")
    args = parser.parse_args()
    if args.local_test:
        cli_test(args.local_test)
    else:
        asyncio.run(apify_main())
