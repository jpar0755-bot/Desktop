# Location Scout

Run locally:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PYTHONPATH=. streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Keep your existing `data/` folder from the earlier build. The app uses:
- `data/planning/land_zoning.geojson`
- `data/gtfs/*.zip`
- `data/abs/boundaries/...`
- `data/abs/income/...`
- `data/abs/working_population/...`
- `data/property/cost_proxy_sa2.csv`
- optional `data/fsq/*.parquet`

## What changed
- Two modes: Local area scout and Sydney-wide scout.
- Hard feasibility checks for business types.
- Waterfront uses are excluded from inland recommendations.
- Competition is scanned live around the top site and shown on the map.
- Search circle colours differ by mode.
