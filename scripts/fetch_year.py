#!/usr/bin/env python3
"""Precios de vuelos directos desde ORIGIN (ALC por defecto) para los próximos 12 meses.
Combina la Data API de Travelpayouts (todas las aerolíneas, necesita TP_TOKEN) con las tarifas de Ryanair.
Escribe data/cities.json, data/AAAA-MM.json (out = ALC->destino, ret = destino->ALC) y data/index.json.
Uso: python3 scripts/fetch_year.py [all|AAAA-MM,AAAA-MM]   (sin argumento: mes actual, el siguiente y uno rotatorio)"""
import json, os, sys, time, math, calendar, urllib.request, urllib.parse, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cities import C, TP_CODE, COUNTRY
TOKEN = os.environ.get("TP_TOKEN", "").strip()
USE_FR = os.environ.get("USE_RYANAIR", "1") == "1"
ORIGIN = os.environ.get("ORIGIN", "ALC").upper()
ALIAS = {"MXP": "BGY", "VCE": "TSF", "GLA": "PIK", "LGW": "STN", "LTN": "STN", "MME": "NCL"}
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
ROOT = os.path.join(DATA, ORIGIN)
os.makedirs(ROOT, exist_ok=True)
today = dt.date.today()
def month_list():
    y, m = today.year, today.month; out = []
    for i in range(12):
        out.append(f"{y}-{m:02d}"); m += 1
        if m > 12: y, m = y + 1, 1
    return out
MONTHS = month_list()
arg = sys.argv[1] if len(sys.argv) > 1 else ""
if arg == "all": todo = MONTHS
elif arg: todo = [m for m in arg.split(",") if m in MONTHS]
else: todo = MONTHS[:2] + [MONTHS[2 + dt.datetime.utcnow().hour % 10]]
def get(url, headers=None):
    for i in range(3):
        try:
            h = {"User-Agent": "Mozilla/5.0", "Accept-Encoding": "identity"}; h.update(headers or {})
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=40))
        except Exception as e:
            print("reintento", url[:90], e, file=sys.stderr); time.sleep(2 + 3 * i)
    return {}
def put(store, key, day, leg):
    cur = store.setdefault(key, {}).get(day)
    if cur is None or leg["p"] < cur["p"]: store[key][day] = leg
def hm_add(hhmm, mins):
    t = dt.datetime.strptime(hhmm, "%H:%M") + dt.timedelta(minutes=int(mins)); return t.strftime("%H:%M")
def past(month, d):
    return dt.date(int(month[:4]), int(month[5:]), d) < today
def tp_month(month, out, ret):
    if not TOKEN: return
    api = "https://api.travelpayouts.com/aviasales/v3/grouped_prices"
    for key in C:
        code = TP_CODE.get(key, key)
        for o, d, store in ((ORIGIN, code, out), (code, ORIGIN, ret)):
            q = urllib.parse.urlencode({"origin": o, "destination": d, "departure_at": month, "group_by": "departure_at", "direct": "true", "currency": "eur", "market": "es"})
            for k, v in (get(f"{api}?{q}", {"X-Access-Token": TOKEN}).get("data") or {}).items():
                day = int(k[8:10])
                if past(month, day) or not v.get("price"): continue
                dep = (v.get("departure_at") or "")[11:16]
                put(store, key, str(day), {"p": round(float(v["price"]), 2), "dep": dep, "arr": hm_add(dep, v["duration"]) if dep and v.get("duration") else "",
                    "al": v.get("airline", ""), "fn": f'{v.get("airline","")}{v.get("flight_number","")}', "ap": v.get("destination_airport") if o == ORIGIN else v.get("origin_airport")})
            time.sleep(0.15)
def fr_month(month, out, ret):
    if not USE_FR: return
    y, m = int(month[:4]), int(month[5:]); last = calendar.monthrange(y, m)[1]
    frm = max(dt.date(y, m, 1), today).isoformat(); to = dt.date(y, m, last).isoformat()
    if frm > to: return
    disc = get(f"https://services-api.ryanair.com/farfnd/v4/oneWayFares?departureAirportIataCode={ORIGIN}&outboundDepartureDateFrom={frm}&outboundDepartureDateTo={to}&currency=EUR&market=es-es&language=es")
    airports = {f["outbound"]["arrivalAirport"]["iataCode"] for f in disc.get("fares", [])}
    for a in sorted(airports):
        key = ALIAS.get(a, a)
        if key not in C: continue
        for o, d, store in ((ORIGIN, a, out), (a, ORIGIN, ret)):
            j = get(f"https://services-api.ryanair.com/farfnd/v4/oneWayFares/{o}/{d}/cheapestPerDay?outboundMonthOfDate={month}-01&currency=EUR")
            for f in (j.get("outbound") or {}).get("fares", []):
                day = int(f["day"][8:10])
                if past(month, day) or not f.get("price") or f.get("unavailable") or f.get("soldOut"): continue
                put(store, key, str(day), {"p": f["price"]["value"], "dep": f["departureDate"][11:16], "arr": f["arrivalDate"][11:16], "al": "FR", "fn": "FR", "ap": a})
            time.sleep(0.3)
def mark_changes(path, out, ret):
    try: old = json.load(open(path))
    except Exception: return
    for new, prev in ((out, old.get("out", {})), (ret, old.get("ret", {}))):
        for k, days in new.items():
            for d, v in days.items():
                pp = prev.get(k, {}).get(d, {}).get("p")
                if pp is not None and abs(pp - v["p"]) > .009: v["pp"] = pp
def km(a, b, c, d):
    p = math.radians; x = math.sin(p(c-a)/2)**2 + math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2
    return round(2*6371*math.asin(math.sqrt(x)), 1)
now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")
idx_path = os.path.join(ROOT, "index.json")
try: idx = json.load(open(idx_path))
except Exception: idx = {"months": {}}
for month in todo:
    out, ret = {}, {}
    fr_month(month, out, ret); tp_month(month, out, ret)
    n = len(out)
    print(month, "destinos ida:", n, "vuelta:", len(ret), file=sys.stderr)
    if n == 0 and idx["months"].get(month): continue  # no machacar un mes bueno con uno vacío
    path = os.path.join(ROOT, f"{month}.json")
    mark_changes(path, out, ret)
    json.dump({"month": month, "updated": now, "out": out, "ret": ret}, open(path, "w"), ensure_ascii=False, separators=(",", ":"))
    idx["months"][month] = now
idx["months"] = {m: idx["months"][m] for m in MONTHS if m in idx["months"]}
for f in os.listdir(ROOT):  # borra meses pasados
    if f[:4].isdigit() and f[:7] not in MONTHS: os.remove(os.path.join(ROOT, f))
idx.update({"updated": now, "source": "Travelpayouts / Aviasales + tarifas de Ryanair (vuelos directos)"})
json.dump(idx, open(idx_path, "w"), separators=(",", ":"))
cities = [{"k": k, "q": TP_CODE.get(k, k), "city": n, "country": COUNTRY[k][0], "cc": COUNTRY[k][1], "tag": t, "note": note,
           "lat": s[0][1], "lon": s[0][2], "sights": [x[0] for x in s],
           "hotels": [{"n": h[0], "z": h[1], "t": h[2], "d": [km(h[3], h[4], x[1], x[2]) for x in s]} for h in hs]}
          for k, (n, t, note, s, hs) in C.items()]
json.dump(cities, open(os.path.join(DATA, "cities.json"), "w"), ensure_ascii=False, separators=(",", ":"))
print("ok", ORIGIN, todo)
