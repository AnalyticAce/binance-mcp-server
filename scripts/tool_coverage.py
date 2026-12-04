"""Classify every python-binance Client method for MCP and write:

- docs/tool-coverage.md              human-readable coverage matrix
- binance_mcp_server/core/catalog.py  endpoints the generic *_query / *_execute tools expose

Run:   .venv/bin/python scripts/tool_coverage.py
Check: .venv/bin/python scripts/tool_coverage.py --check   (exit 1 if either file is stale)
Re-run after upgrading python-binance or adding a typed tool; rules live in classify().
"""

import importlib.util
import inspect
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import binance
from binance.client import Client

ROOT = Path(__file__).resolve().parent.parent
# Load core/config.py by path: importing the package would build the server, which needs the catalog we generate.
_spec = importlib.util.spec_from_file_location("_config", ROOT / "binance_mcp_server" / "core" / "config.py")
_config = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_config)
TOOLSETS = _config.TOOLSETS

OUT = ROOT / "docs" / "tool-coverage.md"
CATALOG = ROOT / "binance_mcp_server" / "core" / "catalog.py"

API_BASE = {
    "": "/api/v3",  # spot _get/_post/_put/_delete
    "margin": "/sapi",
    "futures": "/fapi",
    "futures_data": "/futures/data",
    "futures_coin": "/dapi",
    "futures_coin_data": "/futures/data",
    "options": "/eapi",
    "papi": "/papi",
    "website": "/bapi(website)",
    "v3": "/api/v3",
}

CALL_RE = re.compile(
    r'_request(?:_(\w+?))?_(?:api|website)\(\s*"(get|post|put|delete)",\s*(f?"[^"]+"|\w+)'
    r'|self\._(get|post|put|delete)\(\s*(f?"[^"]+"|\w+)'
)
SELF_CALL_RE = re.compile(r"self\.(\w+)\(")

FUNDS = re.compile(
    r"withdraw|transfer|borrow|repay|loan_(?!.*history)|subscribe|redeem|purchase|stake|unstake|"
    r"mint|dust|convert_accept|accept_quote|gift_card_(create|redeem)|liability|auto_invest_(one_off|plan_add|redeem)|"
    r"collection|bnb_transfer|wrap|unwrap|claim|deposit_credit|manual_liquidation"
)
UPDATE = re.compile(r"(^|_)(change|toggle|enable|disable|modify|adjust|edit|put|set|keepalive|customize|renew|extend|replace)(_|$)|cancel_replace")

DEPRECATED = {
    "create_margin_loan": "replaced by margin_borrow_repay",
    "repay_margin_loan": "replaced by margin_borrow_repay",
    "get_fixed_activity_project_list": "old Savings product, retired",
    "change_fixed_activity_to_daily_position": "old Savings product, retired",
    "margin_v1_post_lending_daily_purchase": "old Savings product, retired",
    "margin_v1_post_lending_daily_redeem": "old Savings product, retired",
    "margin_v1_post_lending_customized_fixed_purchase": "old Savings product, retired",
    "transfer_history": "replaced by query_universal_transfer_history",
    "new_transfer_history": "replaced by query_universal_transfer_history",
    "get_isolated_margin_tranfer_history": "typo alias; use get_margin_transfer_history",
}

# Toolset (BINANCE_TOOLSETS name) per domain.
TOOLSET = {
    "Spot market data": "spot", "Spot trading": "spot", "Account": "spot", "General": "spot",
    "USDⓈ-M futures": "futures", "COIN-M futures": "futures_coin", "Margin": "margin",
    "Wallet": "wallet", "Convert": "wallet", "Dust & small liability": "wallet", "Fiat": "wallet",
    "Pay & C2C": "wallet", "Travel rule (local entity)": "wallet",
    "Simple Earn": "earn", "Staking": "earn", "Auto-Invest": "earn", "Dual Investment": "earn",
    "Crypto loans": "loans", "Options": "options", "Portfolio Margin": "portfolio_margin",
    "Sub-accounts": "sub_accounts", "Algo orders": "algo", "Mining": "mining",
    "Gift card": "other", "Copy trading": "other",
    "Broker program": "", "User data stream": "", "WebSocket API": "",
}
assert {t for t in TOOLSET.values() if t} == set(TOOLSETS), "TOOLSET values must match core.config.TOOLSETS"

# Phase per domain for methods we plan to build.
PHASE = {
    "Spot market data": 1, "Spot trading": 1, "Account": 1, "General": 1,
    "USDⓈ-M futures": 2,
    "Wallet": 3, "Convert": 3, "Simple Earn": 3, "Staking": 3, "Dust & small liability": 3,
    "Margin": 4, "COIN-M futures": 4, "Options": 4, "Portfolio Margin": 4, "Crypto loans": 4,
    "Sub-accounts": 4,
    "Algo orders": 5, "Auto-Invest": 5, "Dual Investment": 5, "Mining": 5, "Gift card": 5,
    "Copy trading": 5, "Travel rule (local entity)": 5, "Pay & C2C": 5, "Fiat": 5,
}


def endpoint(name, seen=()):
    """(VERB, path) of the REST call a method makes, following self.<method>() wrappers."""
    src = inspect.getsource(getattr(Client, name))
    m = CALL_RE.search(src)
    if not m:
        for callee in SELF_CALL_RE.findall(src):
            if callee != name and callee not in seen and inspect.isfunction(getattr(Client, callee, None)):
                verb, path = endpoint(callee, seen + (name,))
                if verb:
                    return verb, path
        return None, None
    if m.group(2) is not None:
        api, verb, path = m.group(1) or "", m.group(2), m.group(3)
    else:
        api, verb, path = "", m.group(4), m.group(5)
    if path.lstrip("f").startswith('"'):
        path = path.lstrip("f").strip('"')
    else:  # path held in a variable: take its last (non-tld='us') assignment
        vals = re.findall(rf'\b{path}\s*=\s*"([^"]+)"', src)
        path = vals[-1] if vals else "{" + path + "}"
    if "website" in src[m.start():m.start() + 20]:
        api = "website"
    if "version=\"v3\"" in src or 'version="v3"' in src:
        api = "v3"
    base = API_BASE.get(api, f"/{api}")
    return verb.upper(), f"{base}/{path.split('?')[0].lstrip('/')}"


def summary(name):
    doc = inspect.getdoc(getattr(Client, name)) or ""
    line = doc.strip().splitlines()[0] if doc.strip() else ""
    return line.replace("|", "/")[:90]


def domain(name, path):
    p = (path or "").lower()
    n = re.sub(r"^margin_v\d_(get|post|put|delete)_", "", name.lower())  # auto-generated: judge by endpoint
    pairs = [
        (n.startswith("ws_"), "WebSocket API"),
        ("stream" in n and ("listen_key" in n or "keepalive" in n or n.endswith("close")), "User data stream"),
        (n.startswith("papi_") or p.startswith("/papi") or "portfolio" in p, "Portfolio Margin"),
        (n.startswith("options_") or p.startswith("/eapi"), "Options"),
        (n.startswith("futures_coin_") or p.startswith("/dapi"), "COIN-M futures"),
        ("algo" in p or "algo" in n, "Algo orders"),
        ("broker" in p, "Broker program"),
        ("managed-subaccount" in p or "sub-account" in p or "sub_account" in n or "subaccount" in n, "Sub-accounts"),
        ("futures/loan" in p or n.startswith("futures_loan"), "Crypto loans"),
        (n.startswith("futures_") or p.startswith("/fapi") or p.startswith("/futures"), "USDⓈ-M futures"),
        ("mining" in p, "Mining"),
        ("giftcard" in p or "gift_card" in n, "Gift card"),
        ("auto-invest" in p, "Auto-Invest"),
        ("dci" in p, "Dual Investment"),
        ("copytrading" in p.replace("-", ""), "Copy trading"),
        ("localentity" in p, "Travel rule (local entity)"),
        ("simple-earn" in p or "simple_earn" in n or "lending" in p, "Simple Earn"),
        ("staking" in p or "staking" in n or "stake" in n, "Staking"),
        ("/loan" in p, "Crypto loans"),
        ("convert" in p or n.startswith("convert_"), "Convert"),
        ("dust" in n or "liability" in n, "Dust & small liability"),
        ("pay/" in p or "c2c" in p, "Pay & C2C"),
        ("fiat" in p, "Fiat"),
        ("margin" in p or "margin" in n or "isolated" in n, "Margin"),
        ("fee" in n or "commission" in n, "Account"),
        (n == "get_products", "Spot market data"),
        (any(k in p for k in ("capital", "asset/", "/asset", "withdraw", "deposit")) or "transfer" in n
         or "withdraw" in n or "deposit" in n or "funding_wallet" in n or "asset" in n, "Wallet"),
        (any(k in n for k in ("order", "trade", "oco", "sor", "allocation", "prevented", "cancel_replace")) and "ticker" not in n and "order_book" not in n
         and n not in ("get_recent_trades", "get_historical_trades", "get_aggregate_trades", "aggregate_trade_iter"), "Spot trading"),
        (any(k in n for k in ("account", "snapshot", "fee", "commission", "api_", "bnb_burn")), "Account"),
        (any(k in n for k in ("kline", "ticker", "depth", "order_book", "trades", "price", "exchange_info",
                              "symbol_info", "trade_iter", "products", "delist")), "Spot market data"),
    ]
    for cond, d in pairs:
        if cond:
            return d
    return "General"


def crud(name, verb):
    n = name.lower()
    if verb is None and not n.startswith(("order_", "ws_")):
        return "—"
    if verb == "GET" or n.startswith(("get_", "query_")) or "query" in n or "history" in n or n.endswith(("request_quote", "get_quote")) or n == "funding_wallet":
        return "Read"
    if UPDATE.search(n):
        return "Update"
    if verb == "DELETE" or "cancel" in n or "delete" in n or n.endswith("_close"):
        return "Delete"
    return "Create"


def risk(name, op, dom):
    n = name.lower()
    if op in ("Read", "—"):
        return "read" if op == "Read" else "—"
    if FUNDS.search(n) or dom in ("Gift card",):
        return "funds"
    if any(k in n for k in ("order", "oco", "sor", "otoco", "oto", "twap", "vp", "block_trade", "countdown")):
        return "trade"
    return "config"


def classify(name, dom, covered):
    """Return (status, note). status: Covered / Build / Skip."""
    n = name.lower()
    if name in covered:
        return "Covered", ""
    if name in DEPRECATED:
        return "Skip", f"Deprecated: {DEPRECATED[name]}"
    if dom == "WebSocket API":
        return "Skip", "Same endpoint as REST over WebSocket; REST tool covers it"
    if dom == "User data stream":
        return "Skip", "Listen-key plumbing for live streams, not request/response"
    if dom == "Broker program":
        return "Skip", "Binance Broker program accounts only"
    if n in ("close_connection", "convert_to_dict", "encode_uri_component", "uuid22"):
        return "Skip", "Client internals"
    if n.endswith(("_ping", "_time")) or n in ("ping",):
        return "Skip", "Connectivity check; get_server_time / health tool covers it"
    if n.startswith("order_") or n.startswith("ws_order_"):
        return "Skip", "Convenience wrapper; same as create_order with side/type params"
    if n.endswith("_generator") or n.endswith("_iter"):
        return "Skip", "Python generator; the paginated tool covers it"
    if n.endswith("_us"):
        return "Skip", "Binance.US only; add if tld='us' is supported"
    if "ip_restriction" in n or "api_restrictions" in n or "api_permission" in n and "broker" in n:
        return "Skip", "API-key security admin; unsafe for an LLM to change"
    if "download" in n or "_asyn" in n:
        return "Later", "Async CSV export link; low value for chat"
    if "virtual_sub_account" in n:
        return "Skip", "Creates sub-accounts; admin action outside trading scope"
    return "Build", ""


def covered_methods():
    text = "\n".join(p.read_text() for p in (ROOT / "binance_mcp_server").rglob("*.py"))
    return {m for m in re.findall(r"client\(\)\.(\w+)\(", text) if hasattr(Client, m)}


def build():
    covered = covered_methods()
    methods = sorted(m for m in dir(Client) if not m.startswith("_") and inspect.isfunction(getattr(Client, m)))
    rows = []
    for name in methods:
        verb, path = endpoint(name)
        dom = domain(name, path)
        op = crud(name, verb)
        status, note = classify(name, dom, covered)
        phase = PHASE.get(dom, 5) if status == "Build" else ("5" if status == "Later" else "")
        if status == "Later":
            status = "Build"
        if dom not in TOOLSET:
            raise SystemExit(f"Domain {dom!r} of {name} has no toolset; add it to TOOLSET")
        rows.append(dict(name=name, toolset=TOOLSET[dom], verb=verb or "—", path=path or ("(WebSocket API)" if name.startswith("ws_") else "(no HTTP call)"), dom=dom, op=op,
                         risk=risk(name, op, dom), status=status, phase=phase, note=note or summary(name)))

    # Same VERB+endpoint reachable through several methods: expose it once.
    # Keep the covered one, else the hand-written one (auto-generated ones say "Placeholder"), else the shortest name.
    by_ep = defaultdict(list)
    for r in rows:
        if r["verb"] != "—" and r["status"] != "Skip":
            by_ep[(r["verb"], r["path"])].append(r)
    for group in by_ep.values():
        if len(group) < 2:
            continue
        keep = min(group, key=lambda r: (r["status"] != "Covered", "Placeholder" in r["note"],
                                         "historical" in r["name"] or "window" in r["name"], len(r["name"])))
        for r in group:
            if r is not keep and r["status"] != "Covered":
                r.update(status="Skip", phase="", note=f"Same endpoint as `{keep['name']}`; one tool covers both")

    by_dom = defaultdict(list)
    for r in rows:
        by_dom[r["dom"]].append(r)
    status_n = Counter(r["status"] for r in rows)

    out = [
        "# Tool coverage: python-binance → MCP",
        "",
        f"Generated by `scripts/tool_coverage.py` from python-binance **{binance.__version__}**. "
        "Do not edit by hand; change the rules in the script and re-run.",
        "",
        f"**{len(rows)}** public `Client` methods: "
        f"**{status_n['Covered']}** covered, **{status_n['Build']}** to build, **{status_n['Skip']}** skipped as not relevant to MCP.",
        "",
        "## Legend",
        "",
        "- **Status**: `Covered` an existing tool calls it · `Build` relevant, not yet exposed · `Skip` not relevant (reason in Notes).",
        "- **CRUD**: Read (GET) · Create (new order/transfer/subscription) · Update (settings, modify, enable/disable) · Delete (cancel/remove).",
        "- **Risk**: `read` no side effects · `config` changes account settings · `trade` places/cancels orders · `funds` moves or locks money.",
        "- **Phase**: 1 spot core · 2 USDⓈ-M futures · 3 wallet/convert/earn · 4 margin, COIN-M, options, PM, loans, sub-accounts · 5 niche.",
        "",
        "## Summary by domain",
        "",
        "| Domain | Toolset | Total | Covered | Build | Skip | Build: Read / Create / Update / Delete |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for dom in sorted(by_dom, key=lambda d: (PHASE.get(d, 9), d)):
        rs = by_dom[dom]
        c = Counter(r["status"] for r in rs)
        b = Counter(r["op"] for r in rs if r["status"] == "Build")
        out.append(f"| {dom} | {TOOLSET[dom] and f'`{TOOLSET[dom]}`'} | {len(rs)} | {c['Covered']} | {c['Build']} | {c['Skip']} | "
                   f"{b['Read']} / {b['Create']} / {b['Update']} / {b['Delete']} |")
    build = [r for r in rows if r["status"] == "Build"]
    out += ["", "## Build backlog by phase", "",
            "| Phase | Tools | Read | Create | Update | Delete | read / config / trade / funds risk | Hand-written (vs auto-generated placeholder) |",
            "|---|---:|---:|---:|---:|---:|---|---:|"]
    for ph in sorted({str(r["phase"]) for r in build}):
        rs = [r for r in build if str(r["phase"]) == ph]
        o, k = Counter(r["op"] for r in rs), Counter(r["risk"] for r in rs)
        typed = sum("Placeholder" not in r["note"] for r in rs)
        out.append(f"| {ph} | {len(rs)} | {o['Read']} | {o['Create']} | {o['Update']} | {o['Delete']} | "
                   f"{k['read']} / {k['config']} / {k['trade']} / {k['funds']} | {typed} |")
    out += ["", "## Full matrix", ""]
    for dom in sorted(by_dom, key=lambda d: (PHASE.get(d, 9), d)):
        out += [f"### {dom}" + (f" (toolset `{TOOLSET[dom]}`)" if TOOLSET[dom] else ""), "", "| Method | HTTP | Endpoint | CRUD | Risk | Status | Phase | Notes |",
                "|---|---|---|---|---|---|---|---|"]
        for r in sorted(by_dom[dom], key=lambda r: ({"Covered": 0, "Build": 1, "Skip": 2}[r["status"]], r["name"])):
            out.append(f"| `{r['name']}` | {r['verb']} | `{r['path']}` | {r['op']} | {r['risk']} | "
                       f"{r['status']} | {r['phase']} | {r['note']} |")
        out.append("")
    catalog = [
        '"""Endpoints exposed by the generic *_query / *_execute tools.',
        "",
        "Generated by scripts/tool_coverage.py: every relevant python-binance method that no typed tool calls yet.",
        'Do not edit by hand."""',
        "",
        "from typing import NamedTuple",
        "",
        "",
        "class Endpoint(NamedTuple):",
        "    method: str",
        "    toolset: str",
        "    risk: str",
        "    verb: str",
        "    path: str",
        "    summary: str",
        "",
        "",
        "CATALOG = (",
    ]
    for r in sorted(build, key=lambda r: (r["toolset"], r["name"])):
        catalog.append(f"    Endpoint({r['name']!r}, {r['toolset']!r}, {r['risk']!r}, {r['verb']!r}, {r['path']!r}, {r['note']!r}),")
    catalog.append(")")
    return "\n".join(out) + "\n", "\n".join(catalog) + "\n", status_n, rows


def main():
    md, catalog, status_n, rows = build()
    total = len(rows)
    if "--check" in sys.argv:
        stale = [p.relative_to(ROOT) for p, text in ((OUT, md), (CATALOG, catalog))
                 if not p.exists() or p.read_text() != text]
        if stale:
            raise SystemExit(f"Stale: {', '.join(map(str, stale))}. Run: python scripts/tool_coverage.py")
        print("tool coverage is up to date")
        return
    OUT.write_text(md)
    CATALOG.write_text(catalog)
    print(f"wrote {OUT.relative_to(ROOT)} and {CATALOG.relative_to(ROOT)}: {total} methods, {dict(status_n)}")


if __name__ == "__main__":
    main()
