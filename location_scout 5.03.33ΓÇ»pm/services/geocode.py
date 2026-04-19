from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Dict

import requests

from utils.constants import GEOCODE_CACHE_PATH, MANUAL_GEOCODES, SYDNEY_BOUNDS

USER_AGENT = 'USYD-Location-Scout/2.0'
NOMINATIM = 'https://nominatim.openstreetmap.org/search'


def _inside_sydney(lat: float, lon: float) -> bool:
    return SYDNEY_BOUNDS['min_lat'] <= lat <= SYDNEY_BOUNDS['max_lat'] and SYDNEY_BOUNDS['min_lon'] <= lon <= SYDNEY_BOUNDS['max_lon']


def _load_cache() -> dict:
    if GEOCODE_CACHE_PATH.exists():
        try:
            return json.loads(GEOCODE_CACHE_PATH.read_text())
        except Exception:
            return {}
    return {}


def _save_cache(cache: dict) -> None:
    GEOCODE_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    GEOCODE_CACHE_PATH.write_text(json.dumps(cache, indent=2))


@lru_cache(maxsize=256)
def geocode_location(query: str) -> Dict[str, Any]:
    if not query or not query.strip():
        raise ValueError('Enter a suburb or place name.')
    q = query.strip()
    key = q.lower()
    cache = _load_cache()
    if key in cache:
        return cache[key]

    if key in MANUAL_GEOCODES:
        lat, lon = MANUAL_GEOCODES[key]
        result = {'query': q, 'display_name': q.title(), 'lat': lat, 'lon': lon}
        cache[key] = result
        _save_cache(cache)
        return result

    params = {'q': f'{q}, Sydney, NSW, Australia', 'format': 'jsonv2', 'limit': 5, 'countrycodes': 'au'}
    try:
        r = requests.get(NOMINATIM, params=params, headers={'User-Agent': USER_AGENT}, timeout=12)
        r.raise_for_status()
        data = r.json()
        for item in data:
            lat, lon = float(item['lat']), float(item['lon'])
            if _inside_sydney(lat, lon):
                result = {'query': q, 'display_name': item.get('display_name', q), 'lat': lat, 'lon': lon}
                cache[key] = result
                _save_cache(cache)
                return result
    except Exception:
        pass

    raise ValueError(f'Could not resolve "{q}" to a Sydney location.')
