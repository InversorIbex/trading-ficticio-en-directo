#!/usr/bin/env python3
"""Refresh public portfolio valuation from CNBC quotes.

Preserves cash, positions (shares/avg cost), trades and lastCheck.
Only quote-derived fields are recomputed. Exits quietly outside the
New York regular session so scheduled runs do not create noise commits.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data.json")
NY = ZoneInfo("America/New_York")


def market_open(now=None):
    now = now or datetime.now(NY)
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    return 9 * 60 + 30 <= minutes < 16 * 60


def fetch_quotes(symbols):
    joined = "|".join(symbols)
    url = (
        "https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol"
        "?symbols=" + urllib.parse.quote(joined)
        + "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json"
    )
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        payload = json.load(response)
    quotes = {}
    for quote in payload.get("FormattedQuoteResult", {}).get("FormattedQuote", []):
        try:
            price = float(str(quote["last"]).replace(",", ""))
            pct = float(str(quote.get("change_pct", "0")).replace("%", "").replace("+", ""))
        except (KeyError, TypeError, ValueError):
            continue
        quotes[quote["symbol"]] = {
            "price": price,
            "dayChangePercent": pct,
            "lastTime": quote.get("last_time"),
        }
    return quotes


def main():
    force = "--force" in sys.argv
    if not force and not market_open():
        print("Market closed; nothing to update.")
        return 0
    with open(DATA, encoding="utf-8") as fh:
        data = json.load(fh)
    symbols = [p["symbol"] for p in data.get("positions", [])]
    symbols += [b["symbol"] for b in data.get("benchmarks", [])]
    quotes = fetch_quotes(sorted(set(symbols)))
    if not quotes:
        print("No quotes returned; keeping previous data.", file=sys.stderr)
        return 1

    positions_value = 0.0
    for position in data.get("positions", []):
        quote = quotes.get(position["symbol"])
        if not quote:
            positions_value += position.get("value", 0)
            continue
        position["price"] = round(quote["price"], 2)
        position["dayChangePercent"] = round(quote["dayChangePercent"], 2)
        position["value"] = round(position["shares"] * quote["price"], 2)
        cost = position["shares"] * position["avgCost"]
        position["pnl"] = round(position["value"] - cost, 2)
        position["pnlPercent"] = round((position["value"] / cost - 1) * 100, 2) if cost else 0
        positions_value += position["value"]

    total = round(data.get("cash", 0) + positions_value, 2)
    for position in data.get("positions", []):
        position["weightPercent"] = round(position["value"] / total * 100, 2) if total else 0
    for bench in data.get("benchmarks", []):
        quote = quotes.get(bench["symbol"])
        if quote:
            bench["price"] = round(quote["price"], 2)
            bench["dayChangePercent"] = round(quote["dayChangePercent"], 2)

    data["positionsValue"] = round(positions_value, 2)
    data["totalValue"] = total
    data["totalPnl"] = round(total - data.get("initialCash", 20000), 2)
    data["totalPnlPercent"] = round(data["totalPnl"] / data.get("initialCash", 20000) * 100, 2)
    if data.get("risk") is not None:
        data["risk"]["positionCount"] = len(data.get("positions", []))
        data["risk"]["largestPositionPercent"] = max(
            (p["weightPercent"] for p in data.get("positions", [])), default=0
        )
        data["risk"]["cashPercent"] = round(data.get("cash", 0) / total * 100, 2) if total else 0

    today = datetime.now(NY).date().isoformat()
    snapshots = data.setdefault("snapshots", [])
    if snapshots and snapshots[-1].get("day") == today:
        snapshots[-1]["totalValue"] = total
    else:
        snapshots.append({"day": today, "totalValue": total})

    quote_times = [q["lastTime"] for q in quotes.values() if q.get("lastTime")]
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data["generatedAt"] = now_iso
    data["quotesAsOf"] = max(quote_times) if quote_times else now_iso

    with open(DATA, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print(f"Updated valuation: {total:.2f} USD at {data['quotesAsOf']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
