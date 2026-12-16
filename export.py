"""Hämtar försäljningssummor från CleverApps (rapporten "Daglig försäljning").

Loggar in, öppnar rapporten, sätter samma filter som man gör för hand:
  - AO: allt utom Arbetskläder, Klubb, Sport & träning och Övrigt
  - Per månad: en månad i taget (innevarande och föregående)
och skriver resultatet som JSON till stdout.

Inloggning läses från miljövariablerna CA_COMPANY, CA_USER och CA_PASSWORD.

Körning:
    python export.py                 # innevarande + föregående månad
    python export.py --months 202611 # valfria månader (YYYYMM)
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import TimeoutError as PwTimeout
from playwright.sync_api import sync_playwright

BASE = "https://lanna.cleverapps.se"
REPORT_ID = 188  # "Daglig försäljning" under Mina rapporter
REPORT_NAME = "Daglig försäljning"
EXCLUDE_AO = [
    "ao.[arb arbetskläder]",
    "ao.[klu klubb]",
    "ao.[s&t sport & träning]",
    "ao.[övr övrigt]",
]
TZ = ZoneInfo("Europe/Stockholm")
LOAD_TIMEOUT_S = 8 * 60


def default_months():
    now = datetime.now(TZ)
    cur = now.year * 100 + now.month
    prev = (now.year - 1) * 100 + 12 if now.month == 1 else cur - 1
    return [str(prev), str(cur)]


def fail(msg, code=1):
    print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False))
    sys.exit(code)


def login(page):
    company = os.environ.get("CA_COMPANY", "lanna")
    user = os.environ.get("CA_USER")
    password = os.environ.get("CA_PASSWORD")
    if not user or not password:
        fail("CA_USER och CA_PASSWORD saknas i miljön.")

    page.goto(f"{BASE}/#/login", wait_until="domcontentloaded")
    page.get_by_placeholder("Företag").fill(company)
    page.get_by_placeholder("Användarnamn").fill(user)
    page.get_by_placeholder("Lösenord").fill(password)
    page.get_by_role("button", name="Logga in").click()
    try:
        page.wait_for_function("() => !location.hash.includes('login')", timeout=30_000)
    except PwTimeout:
        fail("Inloggningen misslyckades (sidan stannade på inloggningen). Kontrollera användarnamn och lösenord.")


def open_report(page):
    # Efter inloggningen skickar appen en stund senare vidare till Dashboard,
    # och då kan den skriva över vår adress. Försök igen tills rapportsidan
    # faktiskt visas, och ladda om sidan om vyn inte byts.
    mina = page.get_by_role("link", name="Mina rapporter")
    try:
        page.wait_for_function("() => location.hash.includes('dashboard')", timeout=20_000)
    except PwTimeout:
        pass
    for attempt in range(5):
        page.goto(f"{BASE}/#/analysis/userReports", wait_until="domcontentloaded")
        try:
            mina.wait_for(timeout=20_000)
            break
        except PwTimeout:
            page.reload(wait_until="domcontentloaded")
            try:
                mina.wait_for(timeout=20_000)
                break
            except PwTimeout:
                continue
    else:
        fail("Kom inte fram till sidan Mina rapporter i CleverApps (appen stannade på Dashboard).")
    # Vänta tills appens laddningssnurra är borta, annars fångar den klicket.
    try:
        page.wait_for_function(
            "() => !document.querySelector('.load-spinner.loading')", timeout=180_000
        )
    except PwTimeout:
        pass
    mina.click(timeout=120_000)
    # Klicka på Visa-knappen i rätt rad. OBS: klick på själva raden öppnar
    # redigeringsrutan (Spara/Ta bort) – därför riktas klicket mot knappen.
    btn = page.locator(f"#report_{REPORT_ID} button", has_text="Visa")
    if btn.count() == 0:
        btn = page.locator(".list-group-item", has=page.locator("span", has_text=REPORT_NAME)).locator(
            "button", has_text="Visa"
        )
    if btn.count() == 0:
        fail(f"Hittade inte rapporten '{REPORT_NAME}' under Mina rapporter.")
    btn.first.click()

    deadline = time.time() + LOAD_TIMEOUT_S
    ready_js = """() => {
        try {
            const r = flexmonster.getReport();
            return !!r && flexmonster.getMembers('AO').length > 0;
        } catch (e) { return false; }
    }"""
    while time.time() < deadline:
        if page.evaluate(ready_js):
            return
        time.sleep(5)
    fail("Rapporten laddades inte klart inom 8 minuter.")


def read_totals(page, months):
    # setFilter är asynkront: vänta på pivotens 'update'-händelse innan
    # summan läses, annars läses det ofiltrerade värdet.
    js = """async ([exclude, months]) => {
        const applied = (action) => new Promise(res => {
            let done = false;
            const finish = () => {
                if (done) return;
                done = true;
                flexmonster.off('update', finish);
                setTimeout(res, 500);
            };
            flexmonster.on('update', finish);
            setTimeout(finish, 20000);
            action();
        });
        const r = flexmonster.getReport();
        const butik = (r.slice.reportFilters || []).find(f => f.uniqueName === 'Butik');
        const check = {
            rows: (r.slice.rows || []).map(x => x.uniqueName),
            butik: butik && butik.filter ? butik.filter.members : null,
        };
        const aoMembers = flexmonster.getMembers('AO').map(m => m.uniqueName);
        const missingAo = exclude.filter(x => !aoMembers.includes(x));
        await applied(() => flexmonster.setFilter('AO', {exclude: exclude}));
        const available = flexmonster.getMembers('Per månad').map(m => m.uniqueName);
        const out = {};
        for (const ym of months) {
            const u = 'per månad.[' + ym + ']';
            if (!available.includes(u)) { out[ym] = null; continue; }
            await applied(() => flexmonster.setFilter('Per månad', {members: [u]}));
            let row = -1;
            for (let i = 0; i < 300; i++) {
                const c = flexmonster.getCell(i, 0);
                if (c && c.label === 'Grand total') { row = i; break; }
            }
            if (row < 0) { out[ym] = 'nototal'; continue; }
            const v = [1, 2, 3, 4].map(col => flexmonster.getCell(row, col).value);
            out[ym] = {fsg_ex: v[0], kostpris: v[1], brv_kr: v[2], brv_pct: v[3]};
        }
        return {check, missingAo, out};
    }"""
    for attempt in range(3):
        res = page.evaluate(js, [EXCLUDE_AO, months])
        if all(v != "nototal" for v in res["out"].values()):
            return res
        time.sleep(3)
    fail("Hittade ingen Grand total-rad i rapporten.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", nargs="*", help="Månader som YYYYMM")
    ap.add_argument("--headed", action="store_true", help="Visa webbläsaren (felsökning)")
    args = ap.parse_args()
    months = args.months or default_months()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.headed)
        page = browser.new_page(viewport={"width": 1400, "height": 1000}, locale="sv-SE")
        page.set_default_timeout(30_000)
        login(page)
        open_report(page)
        res = read_totals(page, months)
        browser.close()

    check = res["check"]
    if check["rows"][:1] != ["AO"] or check["butik"] != ["butik.[99 e-com]"]:
        fail(f"Rapporten ser inte ut som väntat: {check}")

    vals = [json.dumps(v, sort_keys=True) for v in res["out"].values() if v]
    if len(vals) > 1 and len(set(vals)) == 1:
        fail("Alla månader fick samma summa – filtret slog troligen inte igenom. Inget skrivs.")

    rows = []
    for ym in months:
        v = res["out"].get(ym)
        if v is None:
            continue
        rows.append(
            {
                "month": f"{ym[:4]}-{ym[4:]}",
                "butik": "99 E-Com",
                "fsg_ex": round(v["fsg_ex"], 2),
                "kostpris": round(v["kostpris"], 2),
                "brv_kr": round(v["brv_kr"], 2),
                "brv_pct": round(v["brv_pct"], 2),
            }
        )

    print(
        json.dumps(
            {
                "ok": True,
                "fetched": datetime.now(TZ).strftime("%Y-%m-%d %H:%M"),
                "rows": rows,
                "warnings": [f"AO saknas i CleverApps: {x}" for x in res["missingAo"]],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
