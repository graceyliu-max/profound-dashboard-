# Profound AI — Operating Model Dashboard

Interactive scenario explorer for a 5-year SaaS operating model. Built as a Strategic Finance take-home exercise.

## Live demo
Deployed at: _(to be added after Streamlit Cloud deploy)_

## What's here

- **Three scenario cases:** Bear (downside), Base (expected), Bull (upside)
- **Three togglable assumptions:** Starting SDR count, Starting ASP, Y1 hire rate
- **Calibrated mode:** at default settings, numbers match the Excel model exactly (data extracted from `data/*.csv`)
- **Override mode:** when sliders move, a Python implementation recomputes (within ~10-15% of Excel)

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Browser opens at `http://localhost:8501`.

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit UI |
| `model.py` | Python implementation of the operating model (used for slider overrides) |
| `excel_loader.py` | Loads pre-extracted Excel monthly data from `data/*.csv` (used at default settings) |
| `assumptions.py` | All calibrated case assumptions — single source of truth |
| `data/{bear,base,bull}.csv` | Monthly model output extracted from the calibrated Excel workbook |
| `requirements.txt` | Python dependencies |
