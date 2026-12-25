#!/usr/bin/env python3
"""
Descarga viento a 10 m (componentes U y V) de NOAA GFS (dominio público)
para la Península Ibérica y Baleares y genera viento_spain.json.
"""
import json
import urllib.request
from datetime import datetime, timedelta, timezone

OUT_FILE = "viento_spain.json"

# Área España peninsular + Baleares (aprox. 35N..44N, 10W..5E)
LAT_MIN, LAT_MAX = 35.0, 44.0
LON_MIN, LON_MAX = -10.0, 5.0
STEP = 0.5  # Resolución en grados (equilibrio perfecto peso/fluidez)


def get_latest_gfs_cycle():
    now = datetime.now(timezone.utc) - timedelta(hours=5)
    cycle_hour = (now.hour // 6) * 6
    return now.replace(hour=cycle_hour, minute=0, second=0, microsecond=0)


def fetch_gfs_wind():
    dt = get_latest_gfs_cycle()
    date_str = dt.strftime("%Y%m%d")
    hour_str = dt.strftime("%H")

    # Petición directa al filtro NOMADS de NOAA (GRIB2 ligero solo con UGRD/VGRD 10m)
    base = "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl"
    params = (
        f"?dir=%2Fgfs.{date_str}%2F{hour_str}%2Fatmos"
        f"&file=gfs.t{hour_str}z.pgrb2.0p25.f000"
        f"&var_UGRD=on&var_VGRD=on&lev_10_m_above_ground=on"
        f"&subregion=&toplat={LAT_MAX}&leftlon={LON_MIN}&rightlon={LON_MAX}&bottomlat={LAT_MIN}"
    )
    url = base + params
    print(f"Descargando GFS {date_str} {hour_str}Z...")
    grib_path = "gfs_wind.grib2"
    urllib.request.urlretrieve(url, grib_path)

    # Lectura con xarray + cfgrib (disponibles en GitHub Actions)
    import xarray as xr
    import numpy as np

    ds = xr.open_dataset(grib_path, engine="cfgrib")
    lats = ds["latitude"].values
    lons = ds["longitude"].values
    # Normalizar longitudes a -180..180 si vienen en 0..360
    lons = np.where(lons > 180, lons - 360, lons)

    u = ds["u10"].values
    v = ds["v10"].values

    # Rejilla reducida cada 2 pasos (0.5°) para JSON ultra ligero (~15 KB)
    u_sub = u[::2, ::2]
    v_sub = v[::2, ::2]
    lats_sub = lats[::2]
    lons_sub = lons[::2]

    payload = {
        "source": "NOAA GFS 0.25° (10m wind)",
        "cycle": dt.strftime("%Y-%m-%dT%H:00:00Z"),
        "nx": int(len(lons_sub)),
        "ny": int(len(lats_sub)),
        "lo1": float(lons_sub[0]),
        "la1": float(lats_sub[0]),
        "dx": float(abs(lons_sub[1] - lons_sub[0])),
        "dy": float(abs(lats_sub[1] - lats_sub[0])),
        "u": [round(float(x), 2) for x in u_sub.flatten()],
        "v": [round(float(x), 2) for x in v_sub.flatten()],
    }

    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))
    print(f"Generado {OUT_FILE} ({payload['nx']}x{payload['ny']} puntos)")


if __name__ == "__main__":
    fetch_gfs_wind()
