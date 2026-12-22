"""Brazil CNPJ + CNAE + QSA Partners B2B Enricher Actor."""
from __future__ import annotations
import argparse, asyncio, json, re, time, urllib.request
from typing import Any

def enrich_cnpj(cnpj_raw: str) -> dict[str, Any] | None:
    digits = re.sub(r"\D", "", cnpj_raw)
    if len(digits) != 14:
        return None
    url = f"https://brasilapi.com.br/api/cnpj/v1/{digits}"
    req = urllib.request.Request(url, headers={"User-Agent": "BrazilCNPJEnricherActor/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read().decode("utf-8", errors="replace"))
    partners = [f"{p.get('nome_socio','')} ({p.get('qualificacao_socio','')})" for p in (d.get("qsa") or [])[:5]]
    return {
        "cnpj": digits,
        "legal_name_razao_social": d.get("razao_social") or "",
        "trade_name_fantasia": d.get("nome_fantasia") or "",
        "registration_status": d.get("descricao_situacao_cadastral") or "",
        "primary_cnae_code": str(d.get("cnae_fiscal") or ""),
        "primary_cnae_description": d.get("cnae_fiscal_descricao") or "",
        "is_mei": bool(d.get("opcao_pelo_mei")),
        "is_simples_nacional": bool(d.get("opcao_pelo_simples")),
        "share_capital_brl": d.get("capital_social") or 0,
        "phone_1": d.get("ddd_telefone_1") or "",
        "email": (d.get("email") or "").lower(),
        "city": d.get("municipio") or "",
        "state_uf": d.get("uf") or "",
        "zip_cep": d.get("cep") or "",
        "street_address": f"{d.get('logradouro','')} {d.get('numero','')} {d.get('bairro','')}".strip(),
        "managing_partners_qsa": partners,
        "founded_date": d.get("data_inicio_atividade") or "",
    }

async def apify_main() -> None:
    from apify import Actor
    async with Actor:
        inp = await Actor.get_input() or {}
        for c in inp.get("cnpjs") or []:
            rec = enrich_cnpj(c)
            if rec:
                await Actor.push_data(rec)
            time.sleep(0.35)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local-test")
    a = p.parse_args()
    if a.local_test:
        out = [enrich_cnpj(c) for c in ["00.000.000/0001-91", "33.000.167/0001-01", "60.746.948/0001-12"]]
        out = [x for x in out if x]
        with open(a.local_test, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        print(f"BRAZIL_CNPJ_ACTOR_OK: {len(out)} enriched Brazilian entities -> {a.local_test}")
    else:
        asyncio.run(apify_main())
