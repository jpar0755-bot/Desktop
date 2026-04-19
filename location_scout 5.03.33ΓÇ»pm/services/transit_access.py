from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Set
from zipfile import ZipFile

import numpy as np
import pandas as pd

from utils.constants import DEFAULT_TRANSIT_RADIUS_M, GTFS_DIR


def haversine_distance_m(lat1: float, lon1: float, lat2, lon2):
    lat1_rad = np.radians(lat1)
    lon1_rad = np.radians(lon1)
    lat2_rad = np.radians(lat2)
    lon2_rad = np.radians(lon2)
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    c = 2 * np.arcsin(np.sqrt(a))
    return 6371000 * c


def _find_gtfs_zip() -> Path | None:
    files = sorted(GTFS_DIR.glob('*.zip')) if GTFS_DIR.exists() else []
    return files[0] if files else None


def _read_csv_from_zip(zip_path: Path, filename: str, usecols=None) -> pd.DataFrame:
    with ZipFile(zip_path) as zf:
        with zf.open(filename) as fp:
            return pd.read_csv(fp, usecols=usecols, dtype=str)


def _route_type_to_int(value):
    try:
        return int(float(str(value).strip()))
    except Exception:
        return None


def _is_train(value) -> bool:
    n = _route_type_to_int(value)
    return n in {1, 2} or (n is not None and (100 <= n < 200 or 400 <= n < 500))


@lru_cache(maxsize=1)
def load_stop_summary() -> pd.DataFrame:
    zip_path = _find_gtfs_zip()
    if zip_path is None:
        return pd.DataFrame(columns=['stop_id', 'stop_name', 'stop_lat', 'stop_lon', 'is_train', 'service_count'])

    routes = _read_csv_from_zip(zip_path, 'routes.txt', usecols=['route_id', 'route_type'])
    trips = _read_csv_from_zip(zip_path, 'trips.txt', usecols=['trip_id', 'route_id'])
    stops = _read_csv_from_zip(zip_path, 'stops.txt', usecols=['stop_id', 'stop_name', 'stop_lat', 'stop_lon', 'location_type', 'parent_station'])

    route_to_type = dict(zip(routes['route_id'], routes['route_type']))
    trips['route_type'] = trips['route_id'].map(route_to_type)
    trip_to_type = dict(zip(trips['trip_id'], trips['route_type']))
    train_stop_ids: Set[str] = set()
    service_counts: Dict[str, int] = {}

    with ZipFile(zip_path) as zf:
        with zf.open('stop_times.txt') as fp:
            for chunk in pd.read_csv(fp, usecols=['trip_id', 'stop_id'], dtype=str, chunksize=300000):
                chunk['route_type'] = chunk['trip_id'].map(trip_to_type)
                train_stop_ids.update(chunk.loc[chunk['route_type'].map(_is_train), 'stop_id'].dropna().tolist())
                counts = chunk['stop_id'].value_counts()
                for stop_id, count in counts.items():
                    service_counts[stop_id] = service_counts.get(stop_id, 0) + int(count)

    stops['stop_lat'] = pd.to_numeric(stops['stop_lat'], errors='coerce')
    stops['stop_lon'] = pd.to_numeric(stops['stop_lon'], errors='coerce')
    stops = stops.dropna(subset=['stop_lat', 'stop_lon']).copy()
    stops['location_type'] = stops['location_type'].fillna('0')
    stops = stops[stops['location_type'].isin(['0', '1', ''])].copy()
    stops['parent_station'] = stops['parent_station'].fillna('').astype(str)
    stops['group_id'] = np.where(stops['parent_station'].str.strip() != '', stops['parent_station'], stops['stop_id'])
    stops['is_train'] = stops['stop_id'].isin(train_stop_ids)
    stops['service_count'] = stops['stop_id'].map(service_counts).fillna(0).astype(int)
    grouped = (
        stops.groupby('group_id', as_index=False)
        .agg(stop_name=('stop_name', 'first'), stop_lat=('stop_lat', 'mean'), stop_lon=('stop_lon', 'mean'), is_train=('is_train', 'max'), service_count=('service_count', 'sum'))
        .rename(columns={'group_id': 'stop_id'})
    )
    return grouped


def transit_metrics_for_point(lat: float, lon: float, radius_m: float = DEFAULT_TRANSIT_RADIUS_M) -> Dict[str, Any]:
    stops = load_stop_summary()
    if stops.empty:
        return {'stop_count': 0, 'service_count': 0, 'nearest_train_distance_m': None, 'nearest_train_name': '', 'raw_score': 0.0}
    lat_buffer = radius_m / 111_000.0
    lon_buffer = radius_m / (111_000.0 * max(np.cos(np.radians(lat)), 0.2))
    subset = stops[(stops['stop_lat'].between(lat - lat_buffer, lat + lat_buffer)) & (stops['stop_lon'].between(lon - lon_buffer, lon + lon_buffer))].copy()
    if subset.empty:
        return {'stop_count': 0, 'service_count': 0, 'nearest_train_distance_m': None, 'nearest_train_name': '', 'raw_score': 0.0}
    subset['distance_m'] = haversine_distance_m(lat, lon, subset['stop_lat'].to_numpy(), subset['stop_lon'].to_numpy())
    subset = subset[subset['distance_m'] <= radius_m].copy()
    if subset.empty:
        return {'stop_count': 0, 'service_count': 0, 'nearest_train_distance_m': None, 'nearest_train_name': '', 'raw_score': 0.0}
    train_subset = subset[subset['is_train']].copy()
    nearest_train_distance = None
    nearest_train_name = ''
    if not train_subset.empty:
        best = train_subset.sort_values(['distance_m', 'service_count'], ascending=[True, False]).iloc[0]
        nearest_train_distance = float(best['distance_m'])
        nearest_train_name = str(best['stop_name'])
    rail_component = 0.0 if nearest_train_distance is None else max(0.0, 1.0 - min(nearest_train_distance, 2500.0) / 2500.0)
    stop_component = min(len(subset), 20) / 20.0
    service_component = min(float(subset['service_count'].sum()), 2500.0) / 2500.0
    raw_score = 0.45 * rail_component + 0.25 * stop_component + 0.30 * service_component
    return {
        'stop_count': int(len(subset)),
        'service_count': int(subset['service_count'].sum()),
        'nearest_train_distance_m': round(nearest_train_distance, 1) if nearest_train_distance is not None else None,
        'nearest_train_name': nearest_train_name,
        'raw_score': round(raw_score, 4),
    }
