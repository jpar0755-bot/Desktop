from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from services.area_stats import area_stats_for_point
from services.fsq_places import build_place_metrics
from services.transit_access import haversine_distance_m, transit_metrics_for_point
from services.zoning import zoning_for_point
from utils.constants import COMMERCIAL_ANCHORS, DEFAULT_GRID_SPACING_M, DEFAULT_PLACE_RADIUS_M, INDUSTRIAL_ANCHORS, SYDNEY_HUBS, WATERFRONT_ANCHORS


def _minmax(series: pd.Series, invert: bool = False) -> pd.Series:
    s = pd.to_numeric(series, errors='coerce').fillna(0)
    lo, hi = s.min(), s.max()
    out = pd.Series(0.5, index=series.index) if hi == lo else (s - lo) / (hi - lo)
    if invert:
        out = 1 - out
    return out.clip(0, 1)


def _seed_distance(lat: float, lon: float, anchors: List[Tuple[str, float, float]]) -> float:
    return min(float(haversine_distance_m(lat, lon, a_lat, a_lon)) for _, a_lat, a_lon in anchors)


def _generate_points(center_lat: float, center_lon: float, radius_km: float, spacing_m: float) -> List[Dict[str, float]]:
    search_radius_m = radius_km * 1000.0
    lat_step = spacing_m / 111_000.0
    lon_step = spacing_m / (111_000.0 * max(np.cos(np.radians(center_lat)), 0.2))
    radius_lat = search_radius_m / 111_000.0
    radius_lon = search_radius_m / (111_000.0 * max(np.cos(np.radians(center_lat)), 0.2))
    points = []
    lat_values = np.arange(center_lat - radius_lat, center_lat + radius_lat + lat_step, lat_step)
    lon_values = np.arange(center_lon - radius_lon, center_lon + radius_lon + lon_step, lon_step)
    for lat in lat_values:
        for lon in lon_values:
            dlat = (lat - center_lat) * 111_000.0
            dlon = (lon - center_lon) * 111_000.0 * max(np.cos(np.radians(center_lat)), 0.2)
            if np.sqrt(dlat**2 + dlon**2) <= search_radius_m:
                points.append({'latitude': float(lat), 'longitude': float(lon)})
    return points


def _sydney_seed_points(profile: Dict[str, Any], spacing_m: float) -> List[Dict[str, float]]:
    cls = profile.get('class_group', 'commercial')
    if cls == 'waterfront':
        hubs = [(name, lat, lon) for name, lat, lon, kind in SYDNEY_HUBS if kind == 'waterfront']
        radius_km = 2.2
    elif cls == 'industrial':
        hubs = [(name, lat, lon) for name, lat, lon, kind in SYDNEY_HUBS if kind == 'industrial']
        radius_km = 2.8
    else:
        hubs = [(name, lat, lon) for name, lat, lon, kind in SYDNEY_HUBS if kind == 'commercial']
        radius_km = 2.5
    points = []
    for _, lat, lon in hubs:
        points.extend(_generate_points(lat, lon, radius_km, spacing_m))
    uniq = {(round(p['latitude'], 6), round(p['longitude'], 6)): p for p in points}
    return list(uniq.values())


def _hard_feasibility(profile: Dict[str, Any], zoning: Dict[str, Any], place_metrics: Dict[str, Any], lat: float, lon: float) -> tuple[bool, str, float]:
    cls = profile.get('class_group', 'commercial')
    if cls == 'waterfront':
        water_distance = _seed_distance(lat, lon, WATERFRONT_ANCHORS)
        ok = water_distance <= 1800 or place_metrics['waterfront_related_count'] >= 2 or zoning['dominant_zone'].startswith('W')
        penalty = max(0.0, min(water_distance, 4000.0) / 4000.0)
        return ok, 'Needs real waterfront access.', penalty
    if cls == 'industrial':
        industrial_distance = _seed_distance(lat, lon, INDUSTRIAL_ANCHORS)
        ok = zoning['allowed_zone_share'] >= 0.18 or industrial_distance <= 2200
        penalty = max(0.0, min(industrial_distance, 5000.0) / 5000.0)
        return ok, 'Needs genuinely industrial-feasible land.', penalty
    commercial_distance = _seed_distance(lat, lon, COMMERCIAL_ANCHORS)
    penalty = max(0.0, min(commercial_distance, 6000.0) / 6000.0)
    return True, 'Commercial-facing use.', penalty


def _reason(row: pd.Series) -> str:
    ranked = [
        ('zoning fit', row['zoning_score']),
        ('transport access', row['transport_score']),
        ('economic activity', row['economic_score']),
        ('parking', row['parking_score']),
        ('income fit', row['income_score']),
        ('cost fit', row['cost_score']),
        ('business fit', row['business_fit_score']),
    ]
    return ', '.join(name for name, _ in sorted(ranked, key=lambda x: x[1], reverse=True)[:3])


def score_points(points: List[Dict[str, float]], profile: Dict[str, Any], business_text: str, weights: Dict[str, int], place_radius_m: int = DEFAULT_PLACE_RADIUS_M) -> pd.DataFrame:
    rows = []
    for point in points:
        lat, lon = point['latitude'], point['longitude']
        try:
            area = area_stats_for_point(lat, lon)
            zoning = zoning_for_point(lat, lon, profile['allowed_zone_prefixes'], profile['forbidden_zone_prefixes'])
            transit = transit_metrics_for_point(lat, lon)
            places = build_place_metrics(lat, lon, profile, business_text, place_radius_m)
            feasible, feasibility_note, geo_penalty = _hard_feasibility(profile, zoning, places, lat, lon)
            if not feasible:
                continue
        except Exception:
            continue
        rows.append({
            'latitude': lat,
            'longitude': lon,
            'sa2_name': area['sa2_name'],
            'median_weekly_household_income': area['median_weekly_household_income'],
            'median_cost_proxy': area['median_cost_proxy'],
            'workplace_jobs_density': area['workplace_jobs_density'],
            'allowed_zone_share': zoning['allowed_zone_share'],
            'forbidden_zone_share': zoning['forbidden_zone_share'],
            'dominant_zone': zoning['dominant_zone'],
            'nearby_transit_stops': transit['stop_count'],
            'nearby_transit_services': transit['service_count'],
            'nearest_train_distance_m': transit['nearest_train_distance_m'],
            'nearest_train_name': transit['nearest_train_name'],
            'transit_access_raw': transit['raw_score'],
            'poi_density_per_km2': places['poi_density_per_km2'],
            'poi_count': places['poi_count'],
            'competition_count': places['competition_count'],
            'anchor_count': places['anchor_count'],
            'parking_count': places['parking_count'],
            'waterfront_related_count': places['waterfront_related_count'],
            'top_categories': ', '.join(places['top_categories']),
            'feasibility_note': feasibility_note,
            'geo_penalty': geo_penalty,
        })
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df['zoning_raw'] = (df['allowed_zone_share'] - 0.7 * df['forbidden_zone_share']).clip(lower=0)
    df['economic_raw'] = 0.6 * df['workplace_jobs_density'] + 0.4 * df['poi_density_per_km2']
    df['parking_raw'] = df['parking_count'] + 0.5 * df['nearby_transit_stops']
    df['income_raw'] = df['median_weekly_household_income'].fillna(df['median_weekly_household_income'].median())
    df['cost_raw'] = df['median_cost_proxy'].fillna(df['median_cost_proxy'].median())
    df['business_fit_raw'] = df['anchor_count'] - 0.35 * df['competition_count'] + 0.4 * df['waterfront_related_count']

    if profile.get('class_group') == 'waterfront':
        df['transport_raw'] = 0.3 * df['transit_access_raw'] + 0.7 * _minmax(-pd.Series(df['nearest_train_distance_m']).fillna(3000))
    elif profile.get('class_group') == 'industrial':
        df['transport_raw'] = 0.2 * df['transit_access_raw'] + 0.8 * _minmax(df['nearby_transit_stops'])
    else:
        df['transport_raw'] = df['transit_access_raw']

    df['zoning_score'] = _minmax(df['zoning_raw'])
    df['transport_score'] = _minmax(df['transport_raw'])
    df['economic_score'] = _minmax(df['economic_raw'])
    df['parking_score'] = _minmax(df['parking_raw'])
    df['income_score'] = _minmax(df['income_raw'])
    df['cost_score'] = _minmax(df['cost_raw'], invert=True)
    df['business_fit_score'] = _minmax(df['business_fit_raw'])

    weight_sum = max(1, sum(weights.values()))
    weighted = (
        weights['zoning'] * df['zoning_score'] +
        weights['transport'] * df['transport_score'] +
        weights['economic'] * df['economic_score'] +
        weights['parking'] * df['parking_score'] +
        weights['income'] * df['income_score'] +
        weights['cost'] * df['cost_score'] +
        weights['competition'] * (1 - _minmax(df['competition_count']))
    ) / weight_sum

    df['final_score'] = 100 * (0.78 * weighted + 0.22 * df['business_fit_score']) * (1 - 0.35 * df['geo_penalty'])
    df['final_score'] = df['final_score'].round(1)
    df['why_it_scored_well'] = df.apply(_reason, axis=1)
    df = df.sort_values(['final_score', 'allowed_zone_share', 'business_fit_score'], ascending=[False, False, False]).drop_duplicates(subset=['sa2_name', 'dominant_zone']).reset_index(drop=True)
    return df


def run_local_search(center_lat: float, center_lon: float, radius_km: float, spacing_m: float, profile: Dict[str, Any], business_text: str, weights: Dict[str, int]) -> pd.DataFrame:
    return score_points(_generate_points(center_lat, center_lon, radius_km, spacing_m), profile, business_text, weights)


def run_sydney_wide(profile: Dict[str, Any], business_text: str, weights: Dict[str, int], spacing_m: float = DEFAULT_GRID_SPACING_M) -> pd.DataFrame:
    return score_points(_sydney_seed_points(profile, spacing_m), profile, business_text, weights)
