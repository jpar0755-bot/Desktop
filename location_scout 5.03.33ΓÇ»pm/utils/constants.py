from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'data'
CACHE_DIR = DATA_DIR / 'cache'
CACHE_DIR.mkdir(parents=True, exist_ok=True)

FSQ_DIR = DATA_DIR / 'fsq'
GTFS_DIR = DATA_DIR / 'gtfs'
PLANNING_DIR = DATA_DIR / 'planning'
ABS_DIR = DATA_DIR / 'abs'
PROPERTY_DIR = DATA_DIR / 'property'

LAND_ZONING_PATH = PLANNING_DIR / 'land_zoning.geojson'
SA2_BOUNDARIES_PATH = ABS_DIR / 'boundaries' / 'SA2_2021_AUST_GDA2020.shp'
WORKING_POP_PATH = ABS_DIR / 'working_population' / 'nsw_working_population_sa2.csv'
INCOME_PATH = ABS_DIR / 'income' / 'nsw_income_sa2.csv'
COST_PROXY_PATH = PROPERTY_DIR / 'cost_proxy_sa2.csv'
GEOCODE_CACHE_PATH = CACHE_DIR / 'geocode_cache.json'

SYDNEY_BOUNDS = {
    'min_lat': -34.20,
    'max_lat': -33.20,
    'min_lon': 150.50,
    'max_lon': 151.50,
}

DEFAULT_LOCAL_RADIUS_KM = 4.0
DEFAULT_PLACE_RADIUS_M = 900
DEFAULT_GRID_SPACING_M = 450
DEFAULT_TRANSIT_RADIUS_M = 1200

WEIGHT_OPTIONS = ['Ignore', 'Low', 'Medium', 'High', 'Very high']
WEIGHT_TO_VALUE = {'Ignore': 0, 'Low': 1, 'Medium': 2, 'High': 3, 'Very high': 4}

MANUAL_GEOCODES = {
    'sydney cbd': (-33.8688, 151.2093),
    'sydney': (-33.8688, 151.2093),
    'parramatta': (-33.8150, 151.0011),
    'bondi junction': (-33.8927, 151.2470),
    'bondi': (-33.8915, 151.2767),
    'rose bay': (-33.8680, 151.2703),
    'double bay': (-33.8773, 151.2439),
    'woolloomooloo': (-33.8692, 151.2242),
    'rushcutters bay': (-33.8744, 151.2273),
    'mosman': (-33.8281, 151.2449),
    'manly': (-33.7950, 151.2870),
    'pyrmont': (-33.8708, 151.1942),
    'balmain': (-33.8578, 151.1836),
    'drummoyne': (-33.8526, 151.1548),
    'botany': (-33.9467, 151.1957),
    'la perouse': (-33.9896, 151.2300),
    'maroubra': (-33.9500, 151.2400),
    'bankstown': (-33.9180, 151.0330),
    'homebush': (-33.8667, 151.0833),
    'sydney olympic park': (-33.8473, 151.0703),
    'penrith': (-33.7505, 150.6944),
    'eastern creek': (-33.8065, 150.8533),
    'wetherill park': (-33.8527, 150.9052),
    'smithfield': (-33.8508, 150.9358),
    'ingleburn': (-34.0032, 150.8710),
    'revesby': (-33.9524, 151.0130),
    'chullora': (-33.8920, 151.0544),
    'matraville': (-33.9641, 151.2268),
    'port botany': (-33.9590, 151.2070),
    'north sydney': (-33.8390, 151.2070),
    'chatswood': (-33.7969, 151.1830),
    'hornsby': (-33.7024, 151.0993),
    'castle hill': (-33.7333, 151.0053),
    'liverpool': (-33.9200, 150.9250),
    'campbelltown': (-34.0639, 150.8142),
    'cronulla': (-34.0555, 151.1531),
}

SYDNEY_HUBS = [
    ('Sydney CBD', -33.8688, 151.2093, 'commercial'),
    ('Parramatta', -33.8150, 151.0011, 'commercial'),
    ('Bondi Junction', -33.8927, 151.2470, 'commercial'),
    ('Chatswood', -33.7969, 151.1830, 'commercial'),
    ('Liverpool', -33.9200, 150.9250, 'commercial'),
    ('Castle Hill', -33.7333, 151.0053, 'commercial'),
    ('Penrith', -33.7505, 150.6944, 'commercial'),
    ('Wetherill Park', -33.8527, 150.9052, 'industrial'),
    ('Smithfield', -33.8508, 150.9358, 'industrial'),
    ('Eastern Creek', -33.8065, 150.8533, 'industrial'),
    ('Ingleburn', -34.0032, 150.8710, 'industrial'),
    ('Port Botany', -33.9590, 151.2070, 'industrial'),
    ('Matraville', -33.9641, 151.2268, 'industrial'),
    ('Rose Bay', -33.8680, 151.2703, 'waterfront'),
    ('Rushcutters Bay', -33.8744, 151.2273, 'waterfront'),
    ('Double Bay', -33.8773, 151.2439, 'waterfront'),
    ('Mosman', -33.8281, 151.2449, 'waterfront'),
    ('Manly', -33.7950, 151.2870, 'waterfront'),
    ('La Perouse', -33.9896, 151.2300, 'waterfront'),
    ('Drummoyne', -33.8526, 151.1548, 'waterfront'),
    ('Cronulla', -34.0555, 151.1531, 'waterfront'),
]

WATERFRONT_ANCHORS = [
    ('Rose Bay Marina', -33.8691, 151.2688),
    ('Rushcutters Bay Marina', -33.8748, 151.2287),
    ('Double Bay Wharf', -33.8776, 151.2446),
    ('Mosman Bay', -33.8408, 151.2445),
    ('Manly Cove', -33.7984, 151.2868),
    ('Woolloomooloo Wharf', -33.8699, 151.2214),
    ('Pyrmont Bay', -33.8695, 151.1954),
    ('Drummoyne Sailing Club', -33.8504, 151.1518),
    ('La Perouse Boat Ramp', -33.9884, 151.2339),
    ('Botany Bay Foreshore', -33.9828, 151.2276),
    ('Cronulla Marina', -34.0528, 151.1541),
]

INDUSTRIAL_ANCHORS = [
    ('Wetherill Park', -33.8527, 150.9052),
    ('Smithfield', -33.8508, 150.9358),
    ('Eastern Creek', -33.8065, 150.8533),
    ('Ingleburn', -34.0032, 150.8710),
    ('Port Botany', -33.9590, 151.2070),
    ('Matraville', -33.9641, 151.2268),
    ('Revesby', -33.9524, 151.0130),
    ('Chullora', -33.8920, 151.0544),
]

COMMERCIAL_ANCHORS = [
    ('Sydney CBD', -33.8688, 151.2093),
    ('Parramatta', -33.8150, 151.0011),
    ('Bondi Junction', -33.8927, 151.2470),
    ('Chatswood', -33.7969, 151.1830),
    ('Liverpool', -33.9200, 150.9250),
    ('North Sydney', -33.8390, 151.2070),
    ('Castle Hill', -33.7333, 151.0053),
    ('Penrith', -33.7505, 150.6944),
]
