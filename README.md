# Kansas City 311 Pothole Dashboard

Interactive Streamlit dashboard for the CIS610 Capstone project *Data-Driven Public Service Management in Kansas City*.

**Author:** Licurgo Silveira Teixeira, M.S. in Information Systems and Business Analytics, Park University

**Live app:** http://localhost:8501/ 

## Study questions
1. How do request volume and resolution time change over time and by issue type?
2. How do volume and performance vary across census tracts?
3. Is tract median household income associated with resolution performance?
4. Can request characteristics predict resolution within 30 days?

## Data
- Kansas City Open Data: 40,552 311 requests, January 1, 2022 to October 18, 2026 (2026 is partial).
- U.S. Census Bureau: ACS 2024 5-year median household income (table B19013) and TIGER/Line 2026 census tracts.

The `data/` folder holds processed files used by the app. They contain no street addresses, request numbers or individual coordinates.

## Dashboard pages
Project, Demand, Resolution performance, Map, Income and equity, Models, and Conclusions.

## Run locally (Windows)
Requires Python and, for installation and the background map, an internet connection. In the folder that contains `app.py`:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe -m streamlit run app.py

Press `Ctrl + C` in the terminal to stop the app.

## Project files
| File or folder | Purpose | Where |
|---|---|---|
| `app.py` | Dashboard | GitHub and course ZIP |
| `requirements.txt` | Packages for the app | GitHub and course ZIP |
| `data/` | Processed data | GitHub and course ZIP |
| `prepare_data.py`, `requirements-prepare.txt` | Rebuild the processed data | Course ZIP |
| `notebooks/` | Evidence of analysis | Course ZIP only |

## Rebuilding the data (optional)
The source files are not included. Create a `dados_privados/` folder next to `prepare_data.py` containing:
- `kc_311_potholes_cleaned.csv` (output of the Unit 2 notebook)
- `tl_2026_29_tract.zip`
- `ACSDT5Y2024.B19013-Data.csv` (the Unit 5 notebook also uses the 2022 and 2023 files)
- Optional: ACS table B01003 (population), for requests per 1,000 residents

Then run:

    .\.venv\Scripts\python.exe -m pip install -r requirements-prepare.txt
    .\.venv\Scripts\python.exe prepare_data.py

## Notebook status
- Unit 3: corrected and fully executed.
- Unit 4: code corrected, not executed (2023 population data, ACS B01003, are missing).
- Unit 5: corrected and fully executed.

## Method notes and limitations
- Resolved dates have no time of day. Same-day repairs that appeared negative are set to 0 days, for resolved requests only. Canceled requests are not counted as completed repairs.
- 311 data describe reported problems; reporting habits may differ by area.
- Income is measured for census tracts, not individual requesters.
- Results are associations, not causal effects.
- The predictive models are class prototypes, not decision tools.
