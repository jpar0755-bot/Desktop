from __future__ import annotations

from typing import Any, Dict, List
from urllib.parse import quote_plus

import requests

from services.business_profiles import competition_terms
from services.fsq_places import nearest_cached_competitors

OVERPASS_URL = 'https://overpass-api.de/api/interpreter'


def _gmaps_link(name: str, lat: float | None = None, lon: float | None = None) -> str:
    if lat is not None and lon is not None:
        return f'https://www.google.com/maps/search/?api=1&query={lat},{lon}'
    return f'https://www.google.com/maps/search/?api=1&query={quote_plus(name)}'


def live_competition_scan(lat: float, lon: float, business_text: str, profile: Dict[str, Any], radius_m: int = 2500) -> List[Dict[str, Any]]:
    terms = competition_terms(profile, business_text)[:4]
    fallback = nearest_cached_competitors(lat, lon, profile, radius_m)
    if not terms:
        return fallback
    regex = '|'.join(term.replace('"', '').replace("'", '') for term in terms if term)
    profile_queries = []
    class_group = str(profile.get('class_group', '') or '')
    if class_group == 'waterfront':
        profile_queries.extend([
            f'node(around:{radius_m},{lat},{lon})["club"~"yacht|sailing|rowing",i];',
            f'node(around:{radius_m},{lat},{lon})["leisure"~"marina|sports_centre",i];',
            f'node(around:{radius_m},{lat},{lon})["sport"~"sailing|rowing",i];',
            f'way(around:{radius_m},{lat},{lon})["club"~"yacht|sailing|rowing",i];',
            f'way(around:{radius_m},{lat},{lon})["leisure"~"marina|sports_centre",i];',
            f'way(around:{radius_m},{lat},{lon})["sport"~"sailing|rowing",i];',
        ])
    elif class_group == 'industrial':
        profile_queries.extend([
            f'node(around:{radius_m},{lat},{lon})["industrial"];',
            f'way(around:{radius_m},{lat},{lon})["industrial"];',
            f'node(around:{radius_m},{lat},{lon})["landuse"="industrial"];',
            f'way(around:{radius_m},{lat},{lon})["landuse"="industrial"];',
        ])
    else:
        profile_queries.extend([
            f'node(around:{radius_m},{lat},{lon})["amenity"~"restaurant|cafe|bar|fast_food|food_court",i];',
            f'node(around:{radius_m},{lat},{lon})["shop"];',
            f'way(around:{radius_m},{lat},{lon})["amenity"~"restaurant|cafe|bar|fast_food|food_court",i];',
            f'way(around:{radius_m},{lat},{lon})["shop"];',
        ])
    query = f'''
    [out:json][timeout:18];
    (
      node(around:{radius_m},{lat},{lon})[name~"{regex}",i];
      way(around:{radius_m},{lat},{lon})[name~"{regex}",i];
      relation(around:{radius_m},{lat},{lon})[name~"{regex}",i];
      {' '.join(profile_queries)}
    );
    out center tags;
    '''
    try:
        r = requests.get(OVERPASS_URL, params={'data': query}, timeout=25)
        r.raise_for_status()
        payload = r.json()
    except Exception:
        return fallback

    results: List[Dict[str, Any]] = []
    for el in payload.get('elements', []):
        tags = el.get('tags', {})
        name = tags.get('name')
        if not name:
            continue
        place_lat = el.get('lat', el.get('center', {}).get('lat'))
        place_lon = el.get('lon', el.get('center', {}).get('lon'))
        if place_lat is None or place_lon is None:
            continue
        category = ', '.join([f'{k}={v}' for k, v in tags.items() if k in {'amenity', 'club', 'leisure', 'sport', 'tourism', 'shop'}])
        results.append({
            'name': name,
            'category': category,
            'distance_note': 'live map result',
            'lat': float(place_lat),
            'lon': float(place_lon),
            'maps_url': _gmaps_link(name, float(place_lat), float(place_lon)),
        })
    unique = []
    seen = set()
    for item in results:
        key = (item['name'].lower(), round(item['lat'], 5), round(item['lon'], 5))
        if key not in seen:
            unique.append(item)
            seen.add(key)
    if unique:
        return unique[:12]
    return fallback
