from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Iterable, List

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

from utils.constants import COST_PROXY_PATH, INCOME_PATH, SA2_BOUNDARIES_PATH, WORKING_POP_PATH


def _detect_column(columns: Iterable[str], candidates: List[str]) -> str | None:
    lowered = {str(column).lower(): str(column) for column in columns}
    for candidate in candidates:
        if candidate.lower() in lowered:
            return lowered[candidate.lower()]
    return None


def _find_column_by_keywords(columns: Iterable[str], required: List[str], optional: List[str] | None = None) -> str | None:
    optional = optional or []
    best_column = None
    best_score = -1
    for column in [str(c) for c in columns]:
        name = column.lower()
        if not all(term in name for term in required):
            continue
        score = sum(term in name for term in optional)
        if score > best_score:
            best_column = column
            best_score = score
    return best_column


@lru_cache(maxsize=1)
def load_sa2_reference() -> gpd.GeoDataFrame:
    gdf = gpd.read_file(SA2_BOUNDARIES_PATH)
    code_col = _detect_column(gdf.columns, ['SA2_CODE21', 'SA2_CODE_2021', 'SA2_CODE'])
    name_col = _detect_column(gdf.columns, ['SA2_NAME21', 'SA2_NAME_2021', 'SA2_NAME'])
    gdf = gdf[[code_col, name_col, 'geometry']].copy().rename(columns={code_col: 'sa2_code', name_col: 'sa2_name'})
    if gdf.crs is None:
        gdf = gdf.set_crs(4326)
    gdf = gdf.to_crs(3857)
    gdf['area_km2'] = gdf.geometry.area / 1_000_000.0

    jobs = load_working_population()
    income = load_income_reference()
    cost = load_cost_reference()
    out = gdf.merge(jobs, on='sa2_code', how='left').merge(income, on='sa2_code', how='left').merge(cost, on='sa2_code', how='left')
    out['workplace_jobs_density'] = out['workplace_jobs'].fillna(0) / out['area_km2'].replace(0, np.nan)
    out['workplace_jobs_density'] = out['workplace_jobs_density'].replace([np.inf, -np.inf], np.nan).fillna(0)
    return out


@lru_cache(maxsize=1)
def load_working_population() -> pd.DataFrame:
    if not WORKING_POP_PATH.exists():
        return pd.DataFrame(columns=['sa2_code', 'workplace_jobs'])
    df = pd.read_csv(WORKING_POP_PATH)
    code_col = _detect_column(df.columns, ['SA2_CODE21', 'SA2_CODE_2021', 'SA2_CODE'])
    value_col = _detect_column(df.columns, ['workplace_jobs', 'working_population', 'jobs'])
    if value_col is None:
        value_col = _find_column_by_keywords(df.columns, ['job'], ['work'])
    if code_col is None or value_col is None:
        return pd.DataFrame(columns=['sa2_code', 'workplace_jobs'])
    out = df[[code_col, value_col]].copy()
    out.columns = ['sa2_code', 'workplace_jobs']
    out['sa2_code'] = out['sa2_code'].astype(str)
    out['workplace_jobs'] = pd.to_numeric(out['workplace_jobs'], errors='coerce')
    return out.groupby('sa2_code', as_index=False)['workplace_jobs'].sum()


@lru_cache(maxsize=1)
def load_income_reference() -> pd.DataFrame:
    if not INCOME_PATH.exists():
        return pd.DataFrame(columns=['sa2_code', 'median_weekly_household_income'])
    df = pd.read_csv(INCOME_PATH)
    code_col = _detect_column(df.columns, ['SA2_CODE21', 'SA2_CODE_2021', 'SA2_CODE'])
    value_col = _detect_column(df.columns, ['median_weekly_household_income'])
    if value_col is None:
        value_col = _find_column_by_keywords(df.columns, ['median', 'income'], ['weekly'])
    if code_col is None or value_col is None:
        return pd.DataFrame(columns=['sa2_code', 'median_weekly_household_income'])
    out = df[[code_col, value_col]].copy()
    out.columns = ['sa2_code', 'median_weekly_household_income']
    out['sa2_code'] = out['sa2_code'].astype(str)
    out['median_weekly_household_income'] = pd.to_numeric(out['median_weekly_household_income'], errors='coerce')
    return out.groupby('sa2_code', as_index=False)['median_weekly_household_income'].median()


@lru_cache(maxsize=1)
def load_cost_reference() -> pd.DataFrame:
    if not COST_PROXY_PATH.exists():
        return pd.DataFrame(columns=['sa2_code', 'median_cost_proxy'])
    df = pd.read_csv(COST_PROXY_PATH)
    code_col = _detect_column(df.columns, ['SA2_CODE21', 'SA2_CODE_2021', 'SA2_CODE'])
    value_col = _detect_column(df.columns, ['median_cost_proxy', 'median_price_per_m2', 'median_rent_per_m2'])
    if value_col is None:
        value_col = _find_column_by_keywords(df.columns, ['median'], ['m2', 'sqm', 'cost', 'rent'])
    if code_col is None or value_col is None:
        return pd.DataFrame(columns=['sa2_code', 'median_cost_proxy'])
    out = df[[code_col, value_col]].copy()
    out.columns = ['sa2_code', 'median_cost_proxy']
    out['sa2_code'] = out['sa2_code'].astype(str)
    out['median_cost_proxy'] = pd.to_numeric(out['median_cost_proxy'], errors='coerce')
    return out.groupby('sa2_code', as_index=False)['median_cost_proxy'].median()


@lru_cache(maxsize=2048)
def area_stats_for_point(lat: float, lon: float) -> Dict[str, Any]:
    sa2 = load_sa2_reference()
    point = gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(3857).iloc[0]
    subset = sa2[sa2.geometry.distance(point) < 40000]
    containing = subset[subset.contains(point)] if not subset.empty else pd.DataFrame()
    row = containing.iloc[0] if not containing.empty else sa2.iloc[sa2.geometry.distance(point).argmin()]
    return {
        'sa2_code': str(row['sa2_code']),
        'sa2_name': str(row['sa2_name']),
        'workplace_jobs_density': float(row.get('workplace_jobs_density', 0) or 0),
        'median_weekly_household_income': None if pd.isna(row.get('median_weekly_household_income')) else float(row['median_weekly_household_income']),
        'median_cost_proxy': None if pd.isna(row.get('median_cost_proxy')) else float(row['median_cost_proxy']),
    }
