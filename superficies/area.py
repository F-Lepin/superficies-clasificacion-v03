"""Área de un píxel en coordenadas geográficas sobre el elipsoide WGS84."""

from __future__ import annotations

import numpy as np

A_WGS84 = 6378137.0
F_WGS84 = 1 / 298.257223563
E2 = F_WGS84 * (2 - F_WGS84)
E = E2**0.5


def _zona(seno_lat: np.ndarray) -> np.ndarray:
    """Área entre el ecuador y la latitud, por radián de longitud (m²)."""
    return A_WGS84 * A_WGS84 * (1 - E2) * (
        seno_lat / (2 * (1 - E2 * seno_lat * seno_lat))
        + np.arctanh(E * seno_lat) / (2 * E)
    )


def hectareas_por_fila(transform, alto: int) -> np.ndarray:
    """Hectáreas de un píxel en cada fila de un ráster en EPSG:4326."""
    filas = np.arange(alto, dtype=np.float64)
    lat_a = transform.f + filas * transform.e
    lat_b = transform.f + (filas + 1) * transform.e
    dlon = abs(transform.a) * np.pi / 180.0
    zona_a = _zona(np.sin(np.deg2rad(lat_a)))
    zona_b = _zona(np.sin(np.deg2rad(lat_b)))
    return np.abs(zona_a - zona_b) * dlon / 10_000.0
