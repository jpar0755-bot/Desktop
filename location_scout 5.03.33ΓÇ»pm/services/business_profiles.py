from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class BusinessProfile:
    key: str
    display_name: str
    class_group: str
    allowed_zone_prefixes: List[str]
    forbidden_zone_prefixes: List[str]
    competitor_terms: List[str]
    anchor_terms: List[str]
    hard_requirements: List[str]
    default_weights: Dict[str, int]
    notes: str


PROFILES: Dict[str, BusinessProfile] = {
    'food_beverage': BusinessProfile(
        'food_beverage', 'Food & beverage', 'commercial', ['B', 'MU', 'SP'], ['IN'],
        ['restaurant', 'cafe', 'bar', 'takeaway', 'bakery', 'dining'],
        ['station', 'mall', 'office', 'school', 'cinema', 'hotel'],
        [],
        {'zoning': 1, 'transport': 3, 'economic': 4, 'parking': 1, 'income': 2, 'cost': 2, 'competition': 2},
        'Best for visible, active customer-facing areas with repeat demand.'
    ),
    'retail_showroom': BusinessProfile(
        'retail_showroom', 'Retail & showroom', 'commercial', ['B', 'MU', 'SP'], ['IN'],
        ['retail', 'store', 'shop', 'showroom', 'outlet'],
        ['shopping', 'station', 'office', 'fitness'],
        [],
        {'zoning': 1, 'transport': 3, 'economic': 4, 'parking': 2, 'income': 2, 'cost': 2, 'competition': 1},
        'Best for customer visibility, daily movement, and destination shopping.'
    ),
    'office_professional': BusinessProfile(
        'office_professional', 'Office & professional services', 'commercial', ['B', 'MU', 'SP'], ['IN'],
        ['office', 'consulting', 'legal', 'accounting', 'professional services'],
        ['station', 'office', 'university', 'hospital'],
        [],
        {'zoning': 1, 'transport': 4, 'economic': 3, 'parking': 1, 'income': 2, 'cost': 2, 'competition': 1},
        'Best for accessible business districts and strong worker catchments.'
    ),
    'education_training': BusinessProfile(
        'education_training', 'Education & training', 'commercial', ['B', 'MU', 'SP', 'RE'], ['IN'],
        ['training', 'academy', 'college', 'school', 'education', 'tuition'],
        ['station', 'school', 'university', 'library'],
        [],
        {'zoning': 1, 'transport': 4, 'economic': 3, 'parking': 1, 'income': 1, 'cost': 2, 'competition': 1},
        'Best for repeat visits and public-transport-friendly access.'
    ),
    'recreation_leisure': BusinessProfile(
        'recreation_leisure', 'Recreation & leisure', 'commercial', ['B', 'MU', 'RE', 'SP'], ['IN'],
        ['gym', 'recreation', 'sports club', 'leisure', 'entertainment'],
        ['park', 'shopping', 'beach', 'tourism'],
        [],
        {'zoning': 1, 'transport': 2, 'economic': 3, 'parking': 2, 'income': 2, 'cost': 1, 'competition': 2},
        'Best for destination demand, parking, and local amenity.'
    ),
    'waterfront_recreation': BusinessProfile(
        'waterfront_recreation', 'Waterfront recreation', 'waterfront', ['W', 'RE', 'SP', 'B', 'MU'], ['IN'],
        ['sailing club', 'yacht club', 'marina', 'boat club', 'sailing school', 'rowing club'],
        ['marina', 'wharf', 'harbour', 'beach', 'foreshore', 'boat ramp'],
        ['waterfront'],
        {'zoning': 1, 'transport': 1, 'economic': 2, 'parking': 3, 'income': 1, 'cost': 1, 'competition': 2},
        'Must be on or extremely near usable waterfront. Inland sites should be excluded.'
    ),
    'light_industry': BusinessProfile(
        'light_industry', 'Light industry', 'industrial', ['IN', 'SP'], ['R'],
        ['workshop', 'fabrication', 'trade supplier', 'industrial service'],
        ['industrial', 'freight', 'warehouse', 'supplier'],
        ['industrial'],
        {'zoning': 4, 'transport': 1, 'economic': 2, 'parking': 3, 'income': 0, 'cost': 3, 'competition': 1},
        'Best for practical industrial corridors with site affordability.'
    ),
    'heavy_industry': BusinessProfile(
        'heavy_industry', 'Heavy industry', 'industrial', ['IN', 'SP'], ['R', 'B'],
        ['steel', 'manufacturing', 'metal', 'welding', 'machining', 'factory'],
        ['industrial', 'freight', 'port', 'truck'],
        ['industrial'],
        {'zoning': 4, 'transport': 0, 'economic': 2, 'parking': 3, 'income': 0, 'cost': 4, 'competition': 1},
        'Needs genuinely industrial land and should be separated from sensitive residential areas.'
    ),
    'warehouse_logistics': BusinessProfile(
        'warehouse_logistics', 'Warehouse & logistics', 'industrial', ['IN', 'SP'], ['R'],
        ['warehouse', 'logistics', 'distribution', 'freight', 'storage'],
        ['freight', 'port', 'industrial', 'truck'],
        ['industrial'],
        {'zoning': 4, 'transport': 0, 'economic': 2, 'parking': 4, 'income': 0, 'cost': 4, 'competition': 1},
        'Best for freight corridors, industrial permissibility, and site practicality.'
    ),
}


KEYWORD_MAP = {
    'restaurant': 'food_beverage', 'cafe': 'food_beverage', 'bar': 'food_beverage', 'chicken': 'food_beverage',
    'shop': 'retail_showroom', 'showroom': 'retail_showroom', 'retail': 'retail_showroom',
    'office': 'office_professional', 'consulting': 'office_professional',
    'school': 'education_training', 'academy': 'education_training', 'training': 'education_training',
    'gym': 'recreation_leisure', 'leisure': 'recreation_leisure',
    'sailing': 'waterfront_recreation', 'yacht': 'waterfront_recreation', 'marina': 'waterfront_recreation', 'boat club': 'waterfront_recreation',
    'factory': 'heavy_industry', 'metal': 'heavy_industry', 'welding': 'heavy_industry', 'machining': 'heavy_industry',
    'warehouse': 'warehouse_logistics', 'logistics': 'warehouse_logistics', 'freight': 'warehouse_logistics',
    'workshop': 'light_industry', 'fabrication': 'light_industry',
}


def infer_profile(business_text: str, selected_keys: List[str] | None = None) -> Dict[str, Any]:
    if selected_keys:
        key = selected_keys[0]
        profile = PROFILES.get(key, PROFILES['retail_showroom'])
        return profile.__dict__.copy() | {'source': 'selected', 'selected_keys': selected_keys}

    text = (business_text or '').lower()
    for keyword, key in KEYWORD_MAP.items():
        if keyword in text:
            return PROFILES[key].__dict__.copy() | {'source': f'inferred from "{keyword}"', 'selected_keys': [key]}

    return PROFILES['retail_showroom'].__dict__.copy() | {'source': 'default', 'selected_keys': ['retail_showroom']}


def competition_terms(profile: Dict[str, Any], business_text: str) -> List[str]:
    terms = []
    text = (business_text or '').strip().lower()
    if text:
        terms.append(text)
        words = [w for w in text.replace('&', ' ').replace('/', ' ').split() if len(w) > 2]
        if len(words) > 1:
            terms.extend([' '.join(words[:2]), ' '.join(words[-2:])])
    for term in profile.get('competitor_terms', []):
        if term not in terms:
            terms.append(term)
    return list(dict.fromkeys([t.strip() for t in terms if t.strip()]))
