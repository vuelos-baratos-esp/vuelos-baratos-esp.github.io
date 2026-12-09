#!/usr/bin/env python3
"""Precios de TODAS las aerolíneas (vuelos directos) desde Alicante con la Data API de Travelpayouts.
Uso: TP_TOKEN=xxxx python3 scripts/fetch_tp.py data.json
Ida: ALC -> destino cada día de febrero 2027. Vuelta: destino -> ALC del 1 feb al 10 mar.
Cada trayecto es independiente, así que ida y vuelta pueden ser de aerolíneas distintas."""
import json, os, sys, time, math, urllib.request, urllib.parse, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cities import C, TP_CODE, COUNTRY
TOKEN = os.environ.get("TP_TOKEN", "").strip()
if not TOKEN: sys.exit("Falta TP_TOKEN")
API = "https://api.travelpayouts.com/aviasales/v3/grouped_prices"
def grouped(origin, dest, month):
    q = urllib.parse.urlencode({"origin": origin, "destination": dest, "departure_at": month, "group_by": "departure_at",
                                "direct": "true", "currency": "eur", "market": "es"})
    for i in range(3):
        try:
            req = urllib.request.Request(f"{API}?{q}", headers={"X-Access-Token": TOKEN, "Accept-Encoding": "identity"})
            j = json.load(urllib.request.urlopen(req, timeout=40))
            return j.get("data") or {}
        except Exception as e:
            print("reintento", origin, dest, month, e, file=sys.stderr); time.sleep(2 + i * 3)
    return {}
def leg(v):
    dep = v.get("departure_at", "")  # 2027-02-10T08:10:00+01:00
    hhmm = dep[11:16]; arr = ""
    if v.get("duration") and hhmm:
        t = dt.datetime.strptime(hhmm, "%H:%M") + dt.timedelta(minutes=int(v["duration"]))
        arr = t.strftime("%H:%M")  # hora aproximada (sin cambio de zona horaria)
    return {"p": round(float(v["price"]), 2), "dep": hhmm, "arr": arr, "al": v.get("airline", ""),
            "fn": f'{v.get("airline","")}{v.get("flight_number","")}', "ap": v.get("destination_airport") or v.get("origin_airport", "")}
def km(a, b, c, d):
    p = math.radians; x = math.sin(p(c-a)/2)**2 + math.cos(p(a))*math.cos(p(c))*math.sin(p(d-b)/2)**2
    return round(2*6371*math.asin(math.sqrt(x)), 1)
prev = {}
try:
    for c in json.load(open(sys.argv[1]))["cities"]:
        prev[c["k"]] = ({d: v["p"] for d, v in c["days"].items()}, {d: v["p"] for d, v in c.get("ret", {}).items()})
except Exception: pass
cities = []
for key, (name, tag, note, sights, hotels) in C.items():
    code = TP_CODE.get(key, key)
    days, ret = {}, {}
    for k, v in grouped("ALC", code, "2027-02").items():
        d = int(k[8:10]); days[str(d)] = leg(v); days[str(d)]["ap"] = v.get("destination_airport", code)
    time.sleep(0.25)
    for month, off, lim in (("2027-02", 0, 28), ("2027-03", 28, 10)):
        for k, v in grouped(code, "ALC", month).items():
            d = int(k[8:10])
            if d > lim: continue
            ret[str(d + off)] = leg(v); ret[str(d + off)]["ap"] = v.get("origin_airport", code)
        time.sleep(0.25)
    if not days: continue
    pd, pr = prev.get(key, ({}, {}))
    for src, pp in ((days, pd), (ret, pr)):
        for d, v in src.items():
            if d in pp and abs(pp[d] - v["p"]) > .009: v["pp"] = pp[d]
    country, cc = COUNTRY[key]
    cities.append({"q": code, "k": key, "city": name, "country": country, "cc": cc, "tag": tag, "note": note, "lat": sights[0][1], "lon": sights[0][2],
        "sights": [s[0] for s in sights],
        "hotels": [{"n": h[0], "z": h[1], "t": h[2], "d": [km(h[3], h[4], s[1], s[2]) for s in sights]} for h in hotels],
        "days": days, "ret": ret})
    print(key, len(days), len(ret), file=sys.stderr)
if len(cities) < 10: sys.exit(f"Solo {len(cities)} destinos: no sobrescribo data.json")
json.dump({"updated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
           "source": "Travelpayouts / Aviasales (vuelos directos, todas las aerolíneas)", "cities": cities},
          open(sys.argv[1], "w"), ensure_ascii=False, separators=(",", ":"))
print(len(cities), "destinos")
