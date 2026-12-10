# Do Sectors Describe How Stocks Move?

How well do official GICS sectors describe how S&P 500 stocks actually move, and which stocks behave unlike their sector? Stocks are clustered by their daily returns and the clusters are compared with their sectors.

## Main findings
- **Clusters beat sectors.** KMeans clusters built only from daily returns separate stocks almost three times better than the 11 official sectors (silhouette 0.205 vs 0.076).
- **Coherent sectors:** Energy and Utilities each form their own cluster, on all three coherence measures (correlation gap, silhouette, purity).
- **Loose sectors:** Industrials, Communication Services, Consumer Discretionary and Materials split up or merge into mixed clusters. About half of Industrials sits in clusters led by other sectors.
- **Misfits come in sub-industries:** payment and financial data companies and data-centre suppliers move with technology; telecoms and restaurants move with defensive stocks.
- **The measures agree at the extremes, not in the middle**, so only the strongest and weakest sectors can be named with confidence.

## Data
- **Prices:** about two years of adjusted daily closes (2024-11-18 to 2026-11-18) from Yahoo Finance via `yfinance`
- **Sectors:** current S&P 500 constituents with GICS sector, scraped from Wikipedia

## Setup
Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run
Run the notebooks in order from the `notebooks/` folder:

| Notebook | Contents |
|---|---|
| `01_data_pipeline.ipynb` | scrape sectors, download prices, lazy Polars pipeline, returns matrix |
| `02_baseline.ipynb` | correlation heatmap, within vs cross-sector correlation |
| `03_clustering.ipynb` | standardising, PCA with shuffle test, KMeans, silhouette |
| `04_clusters_vs_sectors.ipynb` | crosstab, home clusters, misfits, comparison of coherence measures |
| `05_summary.ipynb` | summary of findings and presentation visuals, limitations, future work |

```bash
jupyter notebook notebooks/01_data_pipeline.ipynb
```

To run every notebook top to bottom without opening them:

```bash
cd notebooks
for nb in 0*.ipynb; do jupyter nbconvert --to notebook --execute --inplace "$nb"; done
```

Notebook 05 reads only the files saved by notebooks 01 to 04. Its Plotly Sankey diagram is interactive in Jupyter and VS Code (GitHub does not render it).

Or run only the data pipeline from the project root:

```bash
python -m src.data
```

The first run downloads data (about a minute) and caches it in `data/raw/` as Parquet. Later runs load the cache. To download again, call `data.run_pipeline(force_refresh=True)`.

## Outputs
| File | Contents |
|---|---|
| `data/raw/sp500_sectors.parquet` | ticker, company, sector, sub_industry |
| `data/raw/prices.parquet` | date, ticker, close, volume (long format) |
| `data/processed/returns_long.parquet` | one row per stock-day with daily return |
| `data/processed/returns_matrix.parquet` | stocks x days matrix of daily returns |
| `data/processed/sectors.parquet` | sectors of the stocks kept after cleaning |
| `data/processed/clusters.parquet` | ticker, sector, KMeans cluster and PCA scores per stock |

## Layout
```
src/config.py      fixed dates, thresholds, seed, paths
src/data.py        data pipeline (Polars)
src/baseline.py    correlation baseline: heatmap, within vs cross-sector correlation
src/clustering.py  standardising, PCA with shuffle noise check, KMeans, silhouette scores
src/compare.py     clusters vs sectors: crosstab, home cluster per sector, stocks outside it
src/summary.py     summary and presentation visuals (Sankey, rank table, stock paths, rank chart, ...)
notebooks/         analysis notebooks 01-05, run in order
docs/              proposal, process book
data/              cached and processed data (not in git)
```

## Note on reproducibility
Settings live in `src/config.py`. Wikipedia reflects the index as of the download date, so re-downloading later can change the stock list. Keep the cached `data/raw/` files to reproduce results exactly.
