# US Licensed Childcare & Preschool B2B Leads (7 Official State Registries)

Extract normalized, high-intent B2B childcare, preschool, and early-learning center leads directly from **7 official US state government open-data licensing APIs** (`NY`, `TX`, `PA`, `NJ`, `WA`, `CO`, `DE`) in seconds.

## Why Agencies & SaaS Teams Use This Actor
- **Official Government Sources Only:** Pulls live active records directly from NYS OCFS, Texas HHSC, Pennsylvania DHS, New Jersey DCF, Washington DCYF, Colorado CDEC, and Delaware OEL.
- **Direct Decision-Maker Contacts:** Includes direct facility/director email addresses (`PA`, `WA`), formatted phone numbers (`NY`, `PA`, `NJ`, `DE`, `TX`), primary contact/director names (`NY`, `WA`, `PA`), physical addresses, licensed child capacities, and operating hours (`TX`, `DE`).
- **Built-In B2B Fit Score (`after_hours_ai_fit_score`, 0–100):** Automatically scores centers by licensed capacity and direct contactability so B2B childcare SaaS, AI voice receptionist agencies, commercial cleaning services, playground/supply vendors, and insurance brokers can prioritize 40–150+ child commercial centers immediately.
- **Zero Proxy Cost:** Uses official public Socrata JSON APIs — runs fast on minimal memory (256 MB) with **$0 proxy overhead**.

---

## Publishing & Monetization Setup (For Maki — 3 Minutes, $0 Cost)

1. Create a free developer account at `https://console.apify.com` (complete payout tax profile with your US details while in Brooklyn).
2. Install Apify CLI or push directly from this folder:
   ```bash
   cd /home/mpecanha/workspace/income-launch-2026-12-22/03-apify-actor-childcare-leads
   npx apify-cli login
   npx apify-cli push
   ```
3. In **Apify Console → Actors → US Licensed Childcare & Preschool B2B Leads → Publication → Monetization**:
   - Choose **Pay per event (PPE)** (recommended for AI/MCP agent compatibility in 2026–2027) or **Pay per result**:
     - Set **$4.00 per 1,000 results** (`$0.004 / result`).
     - Because compute is ~2–4 seconds per 1,000 records and proxy cost is **$0.00**, your net developer payout after Apify's 20% commission is **~78–80% pure margin**.
