"""US Dental, Massage & Wellness Clinic B2B Leads Actor (Official CMS NPPES Registry API v2.1)."""
from __future__ import annotations
import argparse, asyncio, json, urllib.parse, urllib.request
from typing import Any

def fetch_npi_clinics(specialty: str = "Dental", state: str = "NY", city: str = "", max_items: int = 50) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    skip = 0
    while len(out) < max_items and skip < 1000:
        batch = min(200, max_items - len(out))
        params = {
            "version": "2.1",
            "taxonomy_description": specialty,
            "state": state.upper().strip(),
            "limit": str(batch),
            "skip": str(skip),
        }
        if city.strip():
            params["city"] = city.strip().upper()
        url = f"https://npiregistry.cms.hhs.gov/api/?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={"User-Agent": "USClinicNPILeadsActor/1.0"})
        with urllib.request.urlopen(req, timeout=25) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
        rows = data.get("results") or []
        if not rows:
            break
        for it in rows:
            basic = it.get("basic") or {}
            addrs = it.get("addresses") or []
            loc = next((a for a in addrs if a.get("address_purpose") == "LOCATION"), addrs[0] if addrs else {})
            taxs = it.get("taxonomies") or [{}]
            org_name = basic.get("organization_name") or f"{basic.get('first_name','')} {basic.get('last_name','')} {basic.get('credential','')}".strip()
            auth_first = basic.get("authorized_official_first_name") or basic.get("first_name") or ""
            auth_last = basic.get("authorized_official_last_name") or basic.get("last_name") or ""
            out.append({
                "npi_number": str(it.get("number") or ""),
                "entity_type": "Organization/Clinic" if it.get("enumeration_type") == "NPI-2" else "Solo Practitioner",
                "clinic_or_provider_name": org_name,
                "decision_maker_name": f"{auth_first} {auth_last}".strip(),
                "decision_maker_title": basic.get("authorized_official_title_or_position") or basic.get("credential") or "",
                "decision_maker_phone": basic.get("authorized_official_telephone_number") or loc.get("telephone_number") or "",
                "practice_phone": loc.get("telephone_number") or "",
                "practice_fax": loc.get("fax_number") or "",
                "street_address": loc.get("address_1") or "",
                "city": loc.get("city") or "",
                "state": loc.get("state") or "",
                "zip_code": str(loc.get("postal_code") or "")[:5],
                "primary_specialty": taxs[0].get("desc") or specialty,
                "enumeration_date": basic.get("enumeration_date") or "",
            })
            if len(out) >= max_items:
                break
        if len(rows) < batch:
            break
        skip += batch
    return out

async def apify_main() -> None:
    from apify import Actor
    async with Actor:
        inp = await Actor.get_input() or {}
        leads = fetch_npi_clinics(
            specialty=inp.get("specialty", "Dental"),
            state=inp.get("state", "NY"),
            city=inp.get("city", ""),
            max_items=int(inp.get("maxItems", 100)),
        )
        if leads:
            await Actor.push_data(leads)
        Actor.log.info(f"Pushed {len(leads)} verified CMS NPI clinic leads.")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local-test")
    a = p.parse_args()
    if a.local_test:
        res = fetch_npi_clinics("Dental", "NY", "BROOKLYN", 10) + fetch_npi_clinics("Massage Therapist", "NY", "BROOKLYN", 10)
        with open(a.local_test, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)
        print(f"NPI_CLINIC_ACTOR_OK: {len(res)} Brooklyn dental & massage leads -> {a.local_test}")
    else:
        asyncio.run(apify_main())
