from __future__ import annotations

from functools import lru_cache
from typing import Dict, Iterable, List

import geopandas as gpd
from shapely.geometry import Point

from utils.constants import LAND_ZONING_PATH


def _detect_column(columns: Iterable[str], candidates: List[str]) -> str | None:
    lowered = {c.lower(): c for c in map(str, columns)}
    for candidate in candidates:
        if candidate.lower() in lowered:
            return lowered[candidate.lower()]
    return None


@lru_cache(maxsize=1)
def load_zoning() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(LAND_ZONING_PATH)
    zone_col = _detect_column(gdf.columns, ['SYM_CODE', 'ZONE_CODE', 'LAND_ZONE', 'ZONE'])
    if gdf.crs is None:
        gdf = gdf.set_crs(4326)
    out = gdf[[zone_col, 'geometry']].copy().rename(columns={zone_col: 'zone'})
    out['zone'] = out['zone'].astype(str).str.strip().str.upper()
    return out.to_crs(3857)


def zoning_for_point(lat: float, lon: float, allowed_prefixes: List[str], forbidden_prefixes: List[str], radius_m: float = 700) -> Dict[str, float | str]:
    gdf = load_zoning()
    point = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(3857).iloc[0]
    circle = point.buffer(radius_m)
    subset = gdf[gdf.intersects(circle)].copy()
    if subset.empty:
        nearest_idx = gdf.geometry.distance(point).argmin()
        nearest_zone = str(gdf.iloc[nearest_idx]['zone'])
        return {'allowed_zone_share': 0.0, 'forbidden_zone_share': 0.0, 'dominant_zone': nearest_zone}
    subset['intersect_area'] = subset.geometry.intersection(circle).area
    total = subset['intersect_area'].sum() or 1.0
    subset['share'] = subset['intersect_area'] / total
    allowed = subset[subset['zone'].apply(lambda z: any(str(z).startswith(p) for p in allowed_prefixes))]['share'].sum()
    forbidden = subset[subset['zone'].apply(lambda z: any(str(z).startswith(p) for p in forbidden_prefixes))]['share'].sum()
    dominant = subset.sort_values('share', ascending=False).iloc[0]['zone']
    return {'allowed_zone_share': float(allowed), 'forbidden_zone_share': float(forbidden), 'dominant_zone': str(dominant)}
