from __future__ import annotations

import math
from collections import Counter
import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List

import pandas as pd

try:
    import duckdb
except Exception:
    duckdb = None

from services.business_profiles import competition_terms
from utils.constants import CACHE_DIR, FSQ_DIR


def _find_first_parquet(keywords: List[str]) -> Path | None:
    if not FSQ_DIR.exists():
        return None
    files = sorted(FSQ_DIR.glob('*.parquet'))
    for path in files:
        name = path.name.lower()
        if all(word in name for word in keywords):
            return path
    return files[0] if files else None


def _safe_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    text = str(value).strip()
    if not text:
        return []
    if text.startswith('[') and text.endswith(']'):
        text = text[1:-1]
    return [part.strip().strip('"').strip("'") for part in text.replace(';', ',').split(',') if part.strip()]


def _first_column(columns: Iterable[str], candidates: List[str]) -> str | None:
    lowered = {str(c).lower(): str(c) for c in columns}
    for candidate in candidates:
        if candidate.lower() in lowered:
            return lowered[candidate.lower()]
    return None


@lru_cache(maxsize=1)
def dataset_paths() -> Dict[str, Path | None]:
    return {
        'places': _find_first_parquet(['place']) or _find_first_parquet(['sydney']) or _find_first_parquet([]),
        'categories': _find_first_parquet(['categor']),
    }


@lru_cache(maxsize=1)
def _column_map() -> Dict[str, str | None]:
    path = dataset_paths()['places']
    if path is None or duckdb is None:
        return {}
    con = duckdb.connect()
    try:
        schema = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path.as_posix()}')").fetchdf()['column_name'].astype(str).tolist()
    finally:
        con.close()
    return {
        'latitude': _first_column(schema, ['latitude', 'lat']),
        'longitude': _first_column(schema, ['longitude', 'lon', 'lng']),
        'name': _first_column(schema, ['name', 'place_name']),
        'category_labels': _first_column(schema, ['fsq_category_labels', 'category_labels']),
        'address': _first_column(schema, ['address', 'formatted_address']),
    }


def _haversine(lat: float, lon: float, lat2: pd.Series, lon2: pd.Series) -> pd.Series:
    import numpy as np
    lat1 = np.radians(lat)
    lon1 = np.radians(lon)
    lat2 = np.radians(pd.to_numeric(lat2, errors='coerce'))
    lon2 = np.radians(pd.to_numeric(lon2, errors='coerce'))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2.0) ** 2
    return pd.Series(6371000 * 2 * np.arcsin(np.sqrt(a)), index=lat2.index)


def _haversine_scalar(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = math.sin(dlat / 2.0) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2.0) ** 2
    return 6371000.0 * 2.0 * math.asin(math.sqrt(a))


@lru_cache(maxsize=1)
def _live_places_cache() -> Dict[str, Any]:
    path = CACHE_DIR / 'live_places_cache.json'
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def _cache_entry_parts(cache_key: str) -> Dict[str, Any] | None:
    parts = cache_key.split('|')
    if len(parts) < 4:
        return None
    try:
        return {
            'lat': float(parts[0]),
            'lon': float(parts[1]),
            'radius_m': int(float(parts[2])),
            'profile_key': parts[3],
            'terms': parts[4:],
        }
    except Exception:
        return None


def nearest_cached_competitors(lat: float, lon: float, profile: Dict[str, Any], radius_m: float, max_results: int = 12) -> List[Dict[str, Any]]:
    candidates = []
    profile_key = str(profile.get('key', '') or '')
    for cache_key, payload in _live_places_cache().items():
        parts = _cache_entry_parts(cache_key)
        if parts is None:
            continue
        if profile_key and parts['profile_key'] != profile_key:
            continue
        examples = payload.get('competitor_examples') or []
        if not examples:
            continue
        distance_to_search = _haversine_scalar(lat, lon, parts['lat'], parts['lon'])
        candidates.append((distance_to_search, parts, payload))
    if not candidates:
        return []
    _, _, payload = min(candidates, key=lambda item: item[0])
    items = []
    for example in payload.get('competitor_examples', []):
        place_lat = example.get('latitude')
        place_lon = example.get('longitude')
        if place_lat is None or place_lon is None:
            continue
        distance_m = _haversine_scalar(lat, lon, float(place_lat), float(place_lon))
        if distance_m > radius_m:
            continue
        items.append({
            'name': str(example.get('name', '')).strip() or 'Matched place',
            'category': str(example.get('category', '')).strip(),
            'distance_note': f"{round(distance_m)} m away",
            'lat': float(place_lat),
            'lon': float(place_lon),
            'maps_url': str(example.get('maps_url', '')).strip(),
        })
    unique = []
    seen = set()
    for item in sorted(items, key=lambda row: (row['distance_note'], row['name'].lower())):
        key = (item['name'].lower(), round(item['lat'], 5), round(item['lon'], 5))
        if key not in seen:
            unique.append(item)
            seen.add(key)
    return unique[:max_results]


def _cached_metrics(lat: float, lon: float, profile: Dict[str, Any], radius_m: float) -> Dict[str, Any] | None:
    competitors = nearest_cached_competitors(lat, lon, profile, radius_m, max_results=50)
    if not competitors:
        return None
    area_km2 = 3.1415926535 * (radius_m / 1000.0) ** 2
    return {
        'poi_count': 0,
        'poi_density_per_km2': 0.0,
        'competition_count': len(competitors),
        'anchor_count': 0,
        'parking_count': 0,
        'waterfront_related_count': 0,
        'top_categories': [],
        'sample_competitors': competitors[:5],
    }


def _query_bbox(min_lat: float, max_lat: float, min_lon: float, max_lon: float) -> pd.DataFrame:
    path = dataset_paths()['places']
    if path is None or duckdb is None:
        return pd.DataFrame()
    cols = _column_map()
    if not cols.get('latitude') or not cols.get('longitude'):
        return pd.DataFrame()
    select_parts = [f"{cols['latitude']} AS latitude", f"{cols['longitude']} AS longitude"]
    select_parts.append(f"{cols['name']} AS place_name" if cols.get('name') else "'' AS place_name")
    select_parts.append(f"{cols['category_labels']} AS category_labels" if cols.get('category_labels') else "'' AS category_labels")
    select_parts.append(f"{cols['address']} AS address" if cols.get('address') else "'' AS address")
    con = duckdb.connect()
    try:
        q = f"SELECT {', '.join(select_parts)} FROM read_parquet('{path.as_posix()}') WHERE {cols['latitude']} BETWEEN {min_lat} AND {max_lat} AND {cols['longitude']} BETWEEN {min_lon} AND {max_lon}"
        return con.execute(q).fetchdf()
    finally:
        con.close()


def build_place_metrics(lat: float, lon: float, profile: Dict[str, Any], business_text: str, radius_m: float) -> Dict[str, Any]:
    lat_buffer = radius_m / 111_000.0
    lon_buffer = radius_m / (111_000.0 * max(abs(math.cos(math.radians(lat))), 0.2))
    places = _query_bbox(lat - lat_buffer, lat + lat_buffer, lon - lon_buffer, lon + lon_buffer)
    if places.empty:
        cached = _cached_metrics(lat, lon, profile, radius_m)
        if cached is not None:
            return cached
        return {'poi_count': 0, 'poi_density_per_km2': 0.0, 'competition_count': 0, 'anchor_count': 0, 'parking_count': 0, 'waterfront_related_count': 0, 'top_categories': [], 'sample_competitors': []}
    places = places.copy()
    places['distance_m'] = _haversine(lat, lon, places['latitude'], places['longitude'])
    places = places[places['distance_m'] <= radius_m].copy()
    if places.empty:
        cached = _cached_metrics(lat, lon, profile, radius_m)
        if cached is not None:
            return cached
        return {'poi_count': 0, 'poi_density_per_km2': 0.0, 'competition_count': 0, 'anchor_count': 0, 'parking_count': 0, 'waterfront_related_count': 0, 'top_categories': [], 'sample_competitors': []}
    places['parsed_categories'] = places['category_labels'].apply(_safe_list)
    places['blob'] = (places['place_name'].fillna('') + ' ' + places['address'].fillna('') + ' ' + places['parsed_categories'].apply(lambda x: ' '.join(x))).str.lower()
    comp_terms = competition_terms(profile, business_text)
    anchor_terms = [t.lower() for t in profile.get('anchor_terms', [])]
    parking_terms = ['parking', 'car park', 'garage']
    waterfront_terms = ['marina', 'harbour', 'foreshore', 'beach', 'wharf', 'boat ramp', 'sailing', 'yacht']

    def matches(terms: List[str]) -> pd.Series:
        return places['blob'].apply(lambda text: any(term.lower() in text for term in terms))

    comp_mask = matches(comp_terms) if comp_terms else pd.Series(False, index=places.index)
    anchor_mask = matches(anchor_terms) if anchor_terms else pd.Series(False, index=places.index)
    park_mask = matches(parking_terms)
    water_mask = matches(waterfront_terms)

    counter = Counter()
    for items in places['parsed_categories']:
        counter.update(items)
    area_km2 = 3.1415926535 * (radius_m / 1000.0) ** 2
    sample_competitors = places.loc[comp_mask, ['place_name', 'address', 'distance_m']].sort_values('distance_m').head(5)
    return {
        'poi_count': int(len(places)),
        'poi_density_per_km2': round(len(places) / area_km2, 3) if area_km2 > 0 else 0.0,
        'competition_count': int(comp_mask.sum()),
        'anchor_count': int(anchor_mask.sum()),
        'parking_count': int(park_mask.sum()),
        'waterfront_related_count': int(water_mask.sum()),
        'top_categories': [name for name, _ in counter.most_common(5)],
        'sample_competitors': sample_competitors.to_dict(orient='records'),
    }
