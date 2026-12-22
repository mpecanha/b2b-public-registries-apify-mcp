#!/usr/bin/env python3
"""mcp-b2b-public-registries: Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 server.
Gives Claude, ChatGPT, Cursor, Codex, and Hermes instant access to 4 verified B2B government lead registries:
  1. search_us_licensed_childcare (7 US state official licensing APIs)
  2. search_us_licensed_contractors (WA, NYC, TX, OR official contractor boards)
  3. search_us_clinics_npi (Official CMS NPPES Dental, Massage, Chiropractic, MedSpa leads)
  4. enrich_brazil_cnpj (Official Receita Federal CNPJ / CNAE / QSA / MEI enricher)
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path

import importlib.util

HERE = Path(__file__).resolve().parent
FLEET = HERE.parent
INCOME_ROOT = FLEET.parent


def _load_fn(mod_path: Path, fn_name: str):
    spec = importlib.util.spec_from_file_location(mod_path.parent.parent.name, mod_path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore
    spec.loader.exec_module(mod)  # type: ignore
    return getattr(mod, fn_name)


_childcare = _load_fn(INCOME_ROOT / "03-apify-actor-childcare-leads/src/main.py", "fetch_state_leads")
_contractors = _load_fn(FLEET / "actor-2-us-licensed-contractors/src/main.py", "fetch_contractors")
_clinics = _load_fn(FLEET / "actor-3-us-healthcare-npi-leads/src/main.py", "fetch_npi_clinics")
_cnpj = _load_fn(FLEET / "actor-4-brazil-cnpj-cnae-enricher/src/main.py", "enrich_cnpj")

FREE_LIMIT = 15
PRO_KEY = os.environ.get("B2B_REGISTRIES_PRO_KEY", "")

TOOLS = [
    {
        "name": "search_us_licensed_childcare",
        "description": "Search official US state-licensed childcare, preschool, and daycare centers (NY, TX, PA, NJ, WA, CO, DE) with phone, director email, and capacity.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "state": {"type": "string", "description": "2-letter state: NY, TX, PA, NJ, WA, CO, DE"},
                "city": {"type": "string", "description": "Optional city name (e.g. Brooklyn)"},
                "min_capacity": {"type": "integer", "default": 25},
                "limit": {"type": "integer", "default": 10}
            },
            "required": ["state"]
        }
    },
    {
        "name": "search_us_licensed_contractors",
        "description": "Search active state/city-licensed home-service contractors (WA, NYC, TX, OR) for HVAC, construction, home improvement, and electrical B2B outreach.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "jurisdiction": {"type": "string", "description": "WA, NYC, TX, or OR"},
                "city": {"type": "string", "default": ""},
                "limit": {"type": "integer", "default": 10}
            },
            "required": ["jurisdiction"]
        }
    },
    {
        "name": "search_us_clinics_npi",
        "description": "Search US dental, massage therapy, chiropractic, and medical clinics with Authorized Official decision-maker name and phone from CMS NPPES v2.1.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "specialty": {"type": "string", "default": "Dental"},
                "state": {"type": "string", "default": "NY"},
                "city": {"type": "string", "default": ""},
                "limit": {"type": "integer", "default": 10}
            },
            "required": ["specialty", "state"]
        }
    },
    {
        "name": "enrich_brazil_cnpj",
        "description": "Enrich a 14-digit Brazilian CNPJ with Receita Federal legal name, CNAE activity, MEI/Simples status, managing partners (QSA), phone, and address.",
        "inputSchema": {
            "type": "object",
            "properties": {"cnpj": {"type": "string", "description": "14-digit Brazilian CNPJ"}},
            "required": ["cnpj"]
        }
    },
]

def handle_request(req: dict) -> dict | None:
    method = req.get("method")
    msg_id = req.get("id")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "mcp-b2b-public-registries", "version": "1.0.0"}
            }
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        cap = int(args.get("limit", 10))
        if not PRO_KEY:
            cap = min(cap, FREE_LIMIT)
        try:
            if name == "search_us_licensed_childcare":
                data = _childcare(args["state"], city=args.get("city", ""), min_capacity=int(args.get("min_capacity", 25)), max_items=cap)
            elif name == "search_us_licensed_contractors":
                data = _contractors(args["jurisdiction"], city=args.get("city", ""), max_items=cap)
            elif name == "search_us_clinics_npi":
                data = _clinics(args.get("specialty", "Dental"), args.get("state", "NY"), args.get("city", ""), max_items=cap)
            elif name == "enrich_brazil_cnpj":
                data = _cnpj(args["cnpj"])
            else:
                raise ValueError(f"Unknown tool: {name}")
            note = "" if PRO_KEY else "\n[Free tier capped at 15 rows/call. Bulk 5,000-row exports available on Apify Store: us-licensed-childcare-b2b-leads / us-licensed-contractors-b2b-leads]"
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"content": [{"type": "text", "text": json.dumps(data, indent=2, ensure_ascii=False) + note}]}
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {"isError": True, "content": [{"type": "text", "text": f"Error: {e}"}]}
            }
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

if __name__ == "__main__":
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_request(json.loads(line))
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
