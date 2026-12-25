#!/usr/bin/env python3
"""Descarga CAMS Europa y genera cams_spain.json para Vigía.
Datos: © Copernicus Atmosphere Monitoring Service.
"""
import json
import math
import os
from datetime import datetime, timezone

import cdsapi
import xarray as xr

AREA = [44.0, -9.5, 35.8, 4.5]  # norte, oeste, sur, este
PASO = 5  # de 0,1 a unos 0,5 grados: JSON ligero para el móvil
NC = "cams_spain_raw.nc"
SALIDA = "cams_spain.json"
VARIABLES = [
    "particulate_matter_2.5um",
    "particulate_matter_10um",
    "nitrogen_dioxide",
    "ozone",
    "dust",
    "olive_pollen",
    "grass_pollen",
    "birch_pollen",
]
MAPA = {
    "pm2p5_conc": "pm2_5",
    "pm10_conc": "pm10",
    "no2_conc": "no2",
    "o3_conc": "o3",
    "dust": "dust",
    "olp_conc": "olive_pollen",
    "gpg_conc": "grass_pollen",
    "bpg_conc": "birch_pollen",
}


def descargar():
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cdsapi.Client().retrieve(
        "cams-europe-air-quality-forecasts",
        {
            "variable": VARIABLES,
            "model": "ensemble",
            "level": "0",
            "date": hoy + "/" + hoy,
            "type": "forecast",
            "time": "00:00",
            "leadtime_hour": ["0"],
            "area": AREA,
            "data_format": "netcdf",
        },
        NC,
    )


def convertir():
    ds = xr.open_dataset(NC)
    # Primer instante/nivel, sea cual sea el nombre de esas dimensiones.
    seleccion = {
        dim: 0
        for dim in ds.dims
        if dim not in ("latitude", "longitude")
    }
    datos = ds.isel(seleccion) if seleccion else ds
    lats = datos["latitude"].values
    lons = datos["longitude"].values
    puntos = []
    for i in range(0, len(lats), PASO):
        for j in range(0, len(lons), PASO):
            punto = {
                "lat": round(float(lats[i]), 2),
                "lon": round(float(lons[j]), 2),
            }
            for nombre_nc, clave in MAPA.items():
                if nombre_nc not in datos.data_vars:
                    continue
                valor = float(datos[nombre_nc].values[i, j])
                if math.isfinite(valor):
                    punto[clave] = round(max(0.0, valor), 1)
            if len(punto) > 2:
                puntos.append(punto)
    if not puntos:
        raise RuntimeError("CAMS no devolvió puntos válidos")
    salida = {
        "fuente": "CAMS-Copernicus",
        "atribucion": "© Copernicus Atmosphere Monitoring Service",
        "generado_utc": datetime.now(timezone.utc).isoformat(),
        "puntos": puntos,
    }
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, separators=(",", ":"))
    ds.close()
    if os.path.exists(NC):
        os.remove(NC)
    print("Generado", SALIDA, "con", len(puntos), "puntos")


if __name__ == "__main__":
    descargar()
    convertir()
