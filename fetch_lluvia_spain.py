#!/usr/bin/env python3
"""Genera lluvia_acumulada.json para Vigía.

Cada día guarda la lluvia prevista para las próximas 24 h en una
cuadrícula de España (MET Norway, CC BY 4.0) y suma 7/30 días solo
cuando ya hay días suficientes. Es una estimación zonal diaria,
no un pluviómetro.
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timezone

HIST = "lluvia_hist_30d.json"
SALIDA = "lluvia_acumulada.json"
LATS = [36, 37, 38, 39, 40, 41, 42, 43, 44]
LONS = list(range(-9, 5))


def lluvia_24h(lat, lon):
    url = (
        "https://api.met.no/weatherapi/locationforecast/2.0/compact"
        "?lat=" + str(lat) + "&lon=" + str(lon)
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "VigiaDatos/1.0 (uso personal; GitHub Actions)"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        datos = json.load(r)
    serie = datos["properties"]["timeseries"]
    total = 0.0
    horas = 0
    for paso in serie:
        detalle = paso.get("data", {}).get("next_1_hours", {}).get("details", {})
        if "precipitation_amount" in detalle:
            total += float(detalle["precipitation_amount"])
            horas += 1
            if horas >= 24:
                break
    if horas == 0:
        for paso in serie[:4]:
            detalle = paso.get("data", {}).get("next_6_hours", {}).get("details", {})
            total += float(detalle.get("precipitation_amount", 0.0))
    return round(max(0.0, total), 1)


def cargar():
    if os.path.exists(HIST):
        with open(HIST, encoding="utf-8") as f:
            return json.load(f)
    return {"dias": {}}


def main():
    hist = cargar()
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    puntos_hoy = []
    for lat in LATS:
        for lon in LONS:
            puntos_hoy.append(
                {"lat": lat, "lon": lon, "mm": lluvia_24h(lat, lon)}
            )
            time.sleep(0.15)  # no saturar MET Norway
    hist["dias"][hoy] = puntos_hoy
    fechas = sorted(hist["dias"])[-30:]
    hist["dias"] = {f: hist["dias"][f] for f in fechas}
    with open(HIST, "w", encoding="utf-8") as f:
        json.dump(hist, f, ensure_ascii=False, separators=(",", ":"))

    salida_puntos = []
    for idx, p in enumerate(puntos_hoy):
        def suma(n):
            return round(
                sum(hist["dias"][f][idx]["mm"] for f in fechas[-n:]), 1
            )

        salida_puntos.append(
            {
                "lat": p["lat"],
                "lon": p["lon"],
                "h24": p["mm"],
                "d7": suma(7) if len(fechas) >= 7 else None,
                "d30": suma(30) if len(fechas) >= 30 else None,
            }
        )
    salida = {
        "fuente": "MET Norway",
        "atribucion": "Estimación zonal diaria · MET Norway (CC BY 4.0)",
        "generado_utc": datetime.now(timezone.utc).isoformat(),
        "dias_disponibles": len(fechas),
        "puntos": salida_puntos,
    }
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))
    print("Generado", SALIDA, "con", len(fechas), "días")


if __name__ == "__main__":
    main()
