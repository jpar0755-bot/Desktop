from __future__ import annotations

from urllib.parse import quote_plus

import pandas as pd
import streamlit as st

try:
    import pydeck as pdk
except Exception:
    pdk = None

from services.business_profiles import PROFILES, competition_terms, infer_profile
from services.competition import live_competition_scan
from services.geocode import geocode_location
from services.site_scoring import run_local_search, run_sydney_wide
from utils.constants import DEFAULT_GRID_SPACING_M, DEFAULT_LOCAL_RADIUS_KM, WEIGHT_OPTIONS, WEIGHT_TO_VALUE

st.set_page_config(page_title='Location Scout', page_icon='📍', layout='wide')

HELP = {
    'zoning': 'How much legally/planning-compatible land matters for this business.',
    'transport': 'Public transport convenience and station access. For waterfront uses this is softened so it does not overpower geography.',
    'economic': 'Local activity and employment density. Useful for customer-facing or service businesses.',
    'parking': 'Parking practicality and vehicle access.',
    'income': 'Local household-income fit. Useful for premium or discretionary uses.',
    'cost': 'Preference for lower site-cost pressure.',
    'competition': 'Whether nearby direct competitors should penalise the score heavily.',
}


def _maps_link(name: str, lat: float, lon: float) -> str:
    return f'https://www.google.com/maps/search/?api=1&query={lat},{lon}'


def _format_place_name(row: pd.Series) -> str:
    rank = row.get('rank_label', '')
    return f"Recommended site {rank}".strip()


def _weight_input(label: str, key: str, widget_key: str):
    return st.select_slider(label, options=WEIGHT_OPTIONS, value='Medium', help=HELP[key], key=widget_key)


def _weights_panel(prefix: str) -> dict:
    col1, col2 = st.columns(2)
    with col1:
        zoning = _weight_input('Industrial / planning zoning', 'zoning', f'{prefix}zoning')
        transport = _weight_input('Public transport access', 'transport', f'{prefix}transport')
        economic = _weight_input('Economic activity', 'economic', f'{prefix}economic')
        parking = _weight_input('Parking', 'parking', f'{prefix}parking')
    with col2:
        income = _weight_input('Median area income', 'income', f'{prefix}income')
        cost = _weight_input('Median $/m² / site cost', 'cost', f'{prefix}cost')
        competition = _weight_input('Competition pressure', 'competition', f'{prefix}competition')
    return {
        'zoning': WEIGHT_TO_VALUE[zoning],
        'transport': WEIGHT_TO_VALUE[transport],
        'economic': WEIGHT_TO_VALUE[economic],
        'parking': WEIGHT_TO_VALUE[parking],
        'income': WEIGHT_TO_VALUE[income],
        'cost': WEIGHT_TO_VALUE[cost],
        'competition': WEIGHT_TO_VALUE[competition],
    }


def _render_map(search_lat: float, search_lon: float, radius_km: float, scored: pd.DataFrame, competition: list[dict], mode: str):
    if scored.empty:
        return
    top = scored.head(8).copy()
    top['rank_label'] = [f'#{i+1}' for i in range(len(top))]
    top['label'] = [f"{row['rank_label']} recommendation" for _, row in top.iterrows()]
    center_df = pd.DataFrame([{'latitude': search_lat, 'longitude': search_lon, 'label': 'Search location'}])
    comp_df = pd.DataFrame(competition) if competition else pd.DataFrame(columns=['lat', 'lon', 'name'])
    map_points = pd.concat(
        [
            center_df[['latitude', 'longitude']],
            top[['latitude', 'longitude']],
            comp_df.rename(columns={'lat': 'latitude', 'lon': 'longitude'})[['latitude', 'longitude']] if not comp_df.empty else pd.DataFrame(columns=['latitude', 'longitude']),
        ],
        ignore_index=True,
    )

    if pdk is None:
        st.map(map_points, latitude='latitude', longitude='longitude', size=18, zoom=11 if mode == 'local' else 9)
        return

    try:
        layers = [
            pdk.Layer('ScatterplotLayer', data=center_df, get_position='[longitude, latitude]', get_radius=120, get_fill_color=[40, 120, 255], pickable=True),
            pdk.Layer('ScatterplotLayer', data=top, get_position='[longitude, latitude]', get_radius=90, get_fill_color=[0, 180, 90], pickable=True),
            pdk.Layer('TextLayer', data=top, get_position='[longitude, latitude]', get_text='label', get_size=12, get_alignment_baseline='bottom'),
        ]
        if not comp_df.empty:
            comp_df = comp_df.rename(columns={'lat': 'latitude', 'lon': 'longitude'})
            layers.append(pdk.Layer('ScatterplotLayer', data=comp_df, get_position='[longitude, latitude]', get_radius=70, get_fill_color=[220, 70, 70], pickable=True))
        circle_color = [255, 165, 0] if mode == 'local' else [170, 80, 220]
        circle_radius = radius_km * 1000
        layers.append(
            pdk.Layer('ScatterplotLayer', data=center_df, get_position='[longitude, latitude]', get_radius=circle_radius, stroked=True, filled=False, get_line_color=circle_color, line_width_min_pixels=2)
        )
        view_state = pdk.ViewState(latitude=search_lat, longitude=search_lon, zoom=10.8 if mode == 'local' else 9.4, pitch=0)
        tooltip = {'html': '<b>{label}</b>'}
        st.pydeck_chart(
            pdk.Deck(map_provider='carto', map_style='light', layers=layers, initial_view_state=view_state, tooltip=tooltip),
            width='stretch',
        )
    except Exception:
        st.map(map_points, latitude='latitude', longitude='longitude', size=18, zoom=11 if mode == 'local' else 9)


def _table_for_display(scored: pd.DataFrame) -> pd.DataFrame:
    if scored.empty:
        return pd.DataFrame()
    df = scored.head(10).copy().reset_index(drop=True)
    df['rank_label'] = [f'#{i+1}' for i in range(len(df))]
    df['Recommended location'] = df['rank_label'].apply(lambda x: f'Recommended site {x}')
    df['Map link'] = df.apply(lambda r: _maps_link('', r['latitude'], r['longitude']), axis=1)
    df['Zone'] = df['dominant_zone'].astype(str)
    df['Nearest train'] = df['nearest_train_name'].replace('', 'N/A')
    df['Competition'] = df['competition_count'].fillna(0).astype(int)
    df['Why it scored well'] = df['why_it_scored_well'].astype(str)
    df['Score'] = df['final_score'].map(lambda x: f'{x:.1f}')
    keep = ['Recommended location', 'Map link', 'Score', 'Zone', 'Nearest train', 'Competition', 'Why it scored well']
    return df[keep]


def _competition_table(items: list[dict]) -> pd.DataFrame:
    if not items:
        return pd.DataFrame(columns=['Competition', 'Map link', 'Type', 'Info'])
    rows = []
    for item in items:
        rows.append({
            'Competition': item['name'],
            'Map link': item['maps_url'],
            'Type': str(item.get('category', '') or 'matched place'),
            'Info': str(item.get('distance_note', '')),
        })
    return pd.DataFrame(rows)


def _result_panel(scored: pd.DataFrame, business_text: str, profile: dict, search_lat: float, search_lon: float, radius_km: float, mode: str):
    if scored.empty:
        st.warning('No feasible sites survived the business-specific geography and land-use checks. Try a wider radius or a different base area.')
        return
    top = scored.iloc[0]
    comp = live_competition_scan(float(top['latitude']), float(top['longitude']), business_text, profile, radius_m=3000)
    st.success('Best recommendation: Recommended site #1')
    st.write(f"This site won because of **{top['why_it_scored_well']}**. Feasibility note: {top['feasibility_note']}")
    metric_cols = st.columns(4)
    metric_cols[0].metric('Top score', f"{top['final_score']:.1f}/100")
    metric_cols[1].metric('Zone', str(top['dominant_zone']))
    metric_cols[2].metric('Nearest train', top['nearest_train_name'] or 'N/A')
    metric_cols[3].metric('Direct competition found', str(len(comp) or int(top['competition_count'])))
    left, right = st.columns([1.25, 1])
    with left:
        _render_map(search_lat, search_lon, radius_km, scored, comp, mode)
    with right:
        st.markdown('### Ranked shortlist')
        st.dataframe(_table_for_display(scored), hide_index=True, width='stretch', column_config={'Map link': st.column_config.LinkColumn('Open', display_text='Open map')})
        st.markdown('### Existing competition nearby')
        st.dataframe(_competition_table(comp), hide_index=True, width='stretch', column_config={'Map link': st.column_config.LinkColumn('Open', display_text='Open map')})


st.title('Location Scout')
st.caption('Find an actually suitable Sydney location for a business, using land-use fit, geography, activity, transport, and competition.')

business_text = st.text_input('Business description', value='sailing club', placeholder='restaurant, sailing club, metal factory, warehouse...')
profile_choice = st.selectbox('Business lens', options=list(PROFILES.keys()), format_func=lambda k: PROFILES[k].display_name, index=5)
profile = infer_profile(business_text, [profile_choice])
st.info(profile['notes'])

local_tab, sydney_tab = st.tabs(['Local area scout', 'Sydney-wide scout'])

with local_tab:
    st.subheader('Search within a suburb or chosen area')
    area_query = st.text_input('Target suburb / area', value='Rose Bay', key='local_area')
    radius_km = st.slider('Search radius (km)', min_value=1.0, max_value=12.0, value=DEFAULT_LOCAL_RADIUS_KM, step=0.5, key='local_radius')
    spacing_m = st.slider('Search granularity (m)', min_value=250, max_value=900, value=DEFAULT_GRID_SPACING_M, step=50, key='local_spacing')
    weights = _weights_panel('local_')
    if st.button('Run local scout', type='primary', width='stretch', key='run_local'):
        try:
            location = geocode_location(area_query)
            scored = run_local_search(location['lat'], location['lon'], radius_km, spacing_m, profile, business_text, weights)
            _result_panel(scored, business_text, profile, location['lat'], location['lon'], radius_km, mode='local')
        except Exception as exc:
            st.error(str(exc))

with sydney_tab:
    st.subheader('Search across Sydney, but still return specific sites')
    sydney_focus = st.text_input('Optional preferred side / area of Sydney', value='Sydney', key='sydney_focus')
    spacing_m_sw = st.slider('Sydney-wide granularity (m)', min_value=300, max_value=1000, value=550, step=50, key='wide_spacing')
    weights_sw = _weights_panel('wide_')
    if st.button('Run Sydney-wide scout', type='primary', width='stretch', key='run_wide'):
        try:
            focus = geocode_location(sydney_focus)
        except Exception:
            focus = {'lat': -33.8688, 'lon': 151.2093}
        scored = run_sydney_wide(profile, business_text, weights_sw, spacing_m=spacing_m_sw)
        if not scored.empty:
            scored['focus_distance_km'] = ((scored['latitude'] - focus['lat'])**2 + (scored['longitude'] - focus['lon'])**2) ** 0.5 * 111
            scored = scored.sort_values(['final_score', 'focus_distance_km'], ascending=[False, True]).reset_index(drop=True)
        _result_panel(scored, business_text, profile, focus['lat'], focus['lon'], 10.0, mode='wide')
