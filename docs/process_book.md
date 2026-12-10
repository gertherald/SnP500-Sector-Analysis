# Process Book: Do Sectors Describe How Stocks Move?

Short entries after every work session: what I worked on, problems, what I learned, resources used.

---

### 2026-11-20 

**Focus:** Scope refinement

**Worked on:**

*Scope and planning*
- Refined the scope: Polars for data processing, plus a stability analysis (bootstrap and rolling windows) using multiprocessing
- Reprioritised the visuals around the research question and updated the proposal

**Problems:**

*Scope*
- The dataset is small, so Polars and multiprocessing are not needed for speed. I had to find where they add real value: understanding how Polars plans a query, and running many independent clustering runs in parallel.

**Learned:**

*Polars*
- There is no index: grouping and ordering are always written out explicitly.
- Expressions describe a column; contexts (`select`, `with_columns`, `filter`, `group_by`) decide what happens with it.
- Window functions (`.over`) run a calculation separately per group. Without it, returns on a stacked table leak from one stock into the next.
- Lazy queries are only planned until `.collect()`. Comparing `.explain()` before and after optimisation shows Polars skipping unused columns, dropping helper columns early and filtering while reading files, without changing the result.


### 2026-11-22

**Focus:** Data pipeline

**Worked on:**

*Data collection*
- Set up the project with a fixed date range and random seed so results are reproducible
- Scraped the S&P 500 list with sectors from Wikipedia using BeautifulSoup
- Downloaded two years of daily prices from Yahoo Finance and saved them locally

**Problems**

*Data collection*
- Wikipedia blocks requests that use Python's default User-Agent; sending a custom one fixed it.
- Wikipedia and Yahoo write some tickers differently (BRK.B vs BRK-B), so tickers had to be converted before downloading.
- Some company names came out with missing or extra spaces, because a table cell can mix a link with plain text. Reading the cell's full text as it appears on the page fixed it; checking the names by eye caught the problem.
- Downloaded batches could not be combined because one column was stored as whole numbers in some batches and decimals in others. pandas changes the type silently when values are missing; Polars refuses to mix types, which surfaced the issue.
- Re-downloading gave slightly different prices, because Yahoo recalculates dividend-adjusted prices over time. Saving the raw download is the only way to get exactly the same results.

**Learned:**

*Data handling*
- Always inspect scraped text, even when the scraper runs without errors.
- Cache raw downloads: external data sources can change over time.
- Check extreme values in context before deciding whether they are errors.

### 2026-11-23

**Focus:** Data pipeline

**Worked on:**
*Cleaning and transformation*
- Built one lazy Polars query that joins the two sources, removes stocks with too much missing history and computes daily returns
- Reshaped the returns into a stocks x days matrix, ready for clustering
- Added sanity checks and a notebook that explains each step

**Problems**
*Data quality*
- Missing data was simpler than expected: the few dropped stocks were all new listings or spin-offs, and the remaining stocks have complete histories.
- A couple of very large one-day returns looked suspicious. Checking the days after showed that the price stayed at the new level, so they are real events rather than data errors, and were kept.

*Code*
- A small demo picked the wrong row because shifting a column leaves an empty value in the first row, which a filter then silently dropped.

**Learned:**

*Analysis setup*
- scikit-learn treats rows as samples and columns as features, so the matrix is stocks x days to cluster stocks by how they move.

**Resources:**
- Polars user guide: expressions and contexts, window functions, lazy API and query plans
- Polars API docs: `pivot`, `unpivot`, `concat`
- BeautifulSoup documentation
- yfinance documentation
- Wikipedia: List of S&P 500 companies

### 2026-11-25

**Focus:** Baseline

**Worked on:**

*Correlation baseline*
- Computed the correlation between every pair of stocks and drew it as a heatmap, with stocks sorted by sector
- Compared, for each sector, the average correlation within the sector with the average correlation to all other stocks
- Ranked the sectors by how much more their stocks move together than with the rest of the market

**Problems:**

*Interpretation*
- Almost every pair of stocks is positively correlated, because the whole market tends to move together. Comparing within-sector correlation with zero would make every sector look coherent, so each sector is compared with its own cross-sector correlation instead.
- Companies listed with two share classes correlate almost perfectly with themselves, which inflated their sector's score. Kept one ticker per company and compared the results with and without the duplicates: the affected sector's score dropped, but the ranking stayed the same. A quick estimate by hand underestimated the effect, because removing a ticker also removes all its pairs with the other stocks.

*Visualisation*
- With around 500 stocks, individual tickers cannot be labelled on the heatmap. Labelling the sector blocks and drawing lines between them made the structure readable.

**Learned:**

*Correlation*
- Correlation ignores how much a stock moves and only measures whether two stocks move in the same direction on the same days.
- A market-wide effect sits under every pair of stocks; the interesting signal is how far a group rises above it. This is the same effect the first principal component is expected to capture later.

*Findings*
- Energy and Utilities are the most coherent sectors: their stocks share a common driver (energy prices, interest rates).
- Communication Services, Health Care and Industrials are the least coherent: they group very different businesses under one label.
- Sector size does not explain coherence: a large sector can be coherent and a small one can be loose.

**Resources:**
- numpy documentation: `corrcoef`
- matplotlib documentation: `imshow`, colormaps, horizontal bar charts


### 2026-11-26

**Focus:** Clustering

**Worked on:**

*PCA*
- Standardised every stock to mean 0 and standard deviation 1 over its own days
- Ran PCA on the standardised returns and checked whether the first component is the market
- Used a shuffle test to decide how many components carry shared patterns
- Read the first two components by averaging the scores per sector

*Clustering*
- Ran KMeans for 2 to 20 clusters on the PCA scores and compared the silhouette scores
- Scored the official sectors with the same silhouette measure, overall and per sector

**Problems:**

*Standardising*
- On raw returns, a stock that copies another stock's moves at three times the size looked further away than an unrelated quiet stock. Distance mixed volatility with co-movement. Standardising each stock fixed it: distance then depends only on correlation.
- scikit-learn's standard scaler works on columns, which here are days, not stocks. Standardising the rows by hand was simpler to explain.

*PCA*
- I expected the first component to be the market, but it was only weakly related to it and split the stocks into two halves. scikit-learn centres every day before PCA, and subtracting each day's average return is the same as removing the market move. Without centring, the first component follows the market almost perfectly.
- A manual check of the PCA scores only matched scikit-learn for the first component. With more than 500 columns, scikit-learn quietly switches to a faster approximate method. Asking for the exact method made all components match and changed the number of components kept.

*Choosing the number of clusters*
- The silhouette score had no clear peak: it rose slowly and then flattened, and a different random seed moved it about as much as one extra cluster. I chose 11 clusters, the same number as sectors, so clusters and sectors can be compared like for like.


**Learned:**

*PCA*
- PCA finds the directions in which stocks differ the most. Keeping the most variance is the same as losing the least information.
- The stock-by-stock and day-by-day matrices give the same components; one side gives each stock's score, the other gives the pattern over time.
- With standardised stocks, PCA is essentially a decomposition of the correlation heatmap from the baseline.
- After removing the market, the biggest pattern is growth vs defensive: technology on one side, consumer staples, utilities and real estate on the other.

*Permutation vs bootstrap*
- Shuffling each stock's days destroys any shared pattern but keeps each stock's own returns. PCA on shuffled data shows how big components get by chance, which gives a threshold for real components. About half of the variance is shared; the rest is company-specific news, which cannot help grouping.
- A permutation breaks a relationship to test "real or luck?". A bootstrap keeps relationships and resamples whole days to test "how much does the result wobble?". Both resample, but answer different questions.

*Findings*
- Clusters found from the data separate stocks much better than the official sectors.
- Per sector, Energy and Utilities are clear groups, while Industrials and Materials are closer to other sectors than to themselves. This matches the correlation baseline, found with a different method.

**Next:**
- Cross-tabulate clusters against sectors and list stocks that sit outside their sector's cluster

### 2026-12-03

**Focus:** Clusters vs sectors

**Worked on:**

*Comparing clusters with sectors*
- Counted how many stocks of each sector land in each cluster and drew it as a heatmap
- Found each sector's home cluster (the one holding most of its stocks) and how concentrated the sector is
- Described each cluster by its main sector and how mixed it is
- Listed the stocks outside their sector's home cluster and the sector they move with instead
- Compared the result with the correlation baseline and the silhouette per sector

**Problems:**

*Measuring coherence*
- The share of a sector in its home cluster looked like a good coherence score, but a sector landing in a large mixed cluster scored high without moving as a group of its own. Adding the opposite share (how much of the home cluster belongs to the sector) exposed this.
- Not every stock outside the home cluster is a misfit. Some sectors split into sub-groups that are still almost purely their own sector. Separating "split" from "moves with another sector" kept the misfit list honest.

*Reading the results*
- Cluster numbers are arbitrary, so the raw crosstab was unreadable. Ordering the columns by main sector and the rows by home cluster put the big cells on the diagonal.
- Naming a cluster after its largest sector can mislead: one cluster carried a sector's name although that sector was only a third of it. The cluster was really a mix of steady, defensive businesses.

**Learned:**

*Polars*
- `.over()` computes a group total but keeps every row, which is exactly what is needed to turn counts into shares of a group. `group_by` would collapse the rows.
- Without an index there is no `idxmax`: sorting and keeping the first row per group does the same job and is easier to read.
- `when / then / otherwise` is an if/else written as an expression, applied to the whole column at once.

*Findings*
- Energy and Utilities each form their own cluster, and all three coherence measures rank them first and second.
- Some sectors split into clean sub-groups, while others merge: defensive sectors share one cluster, cyclical sectors share another.
- Whole sub-industries move with another sector. Payment and financial data companies move with technology, as do suppliers to data centres; telecoms and restaurants move with defensive stocks.
- The measures agree at the top and bottom but disagree in the middle, because each one is fooled by a different situation (mixed clusters, split sectors).

**Next:**
- Summarise the findings and prepare the presentation material

### 2026-12-10

**Focus:** Summary and presentation

**Worked on:**

*Summary notebook*
- Collected the main results of the earlier notebooks into one summary notebook that doubles as talk notes for a short presentation to students without a finance background
- Built the presentation visuals: a Sankey diagram of sectors flowing into clusters, stock paths of a coherent and a loose sector, one misfit against two sector averages, a table ranking every sector on the three coherence measures, and the correlation heatmap sorted by sector and by cluster
- Added two further visuals: a rank chart comparing the three coherence measures, and the first PCA component as a pattern over the two years
- Wrote up the limitations and a set of untested follow-up ideas, each with the finding it builds on, the test it would need and related literature. Testing the stability of the clusters (resampled days, rolling windows, parallel runs) is one of them.

**Problems:**

*Charts*
- One stock grew more than tenfold and squashed every other line in the stock path chart. Showing the value of one dollar invested on a log scale fixed it: doubling and halving are the same distance from the start.
- Eleven sectors need eleven colours, which is hard to keep apart, especially for colour-blind readers. A palette checker that simulates colour blindness passed the colours, but flagged two neighbours as too similar even for normal vision; reordering the palette fixed that, and the Sankey diagram names every sector next to its band so colour is never the only clue.
- Plotly places Sankey nodes automatically, so the order would not match the crosstab heatmap. Placing the nodes in the same order as the heatmap keeps the two charts easy to compare.

*PCA*
- The sign of a PCA component is arbitrary, so "growth" could come out as positive in one chart and negative in another. Flipping the first component so technology is always positive kept the stock scores and the time chart consistent.
- A component's pattern over days is hard to read on its own. Adding it up day by day and setting it next to a plain "technology minus defensive sectors" return showed the two move almost identically, which confirmed what the component means.

*Polars*
- A query plan built on a table already in memory could not show filters moving into the file read. Starting the lazy query from the Parquet file showed both optimisations: only the needed columns are read, and the filter is applied while reading.

**Learned:**

*PCA*
- PCA gives two sides of one result: a score per stock, used for clustering, and a pattern over days that can be plotted like a price chart.
- The biggest shared pattern, growth vs defensive, changed direction several times in two years, so groupings found in one period need not hold in another.

*Plotly*
- A Sankey diagram is built from plain lists: node labels, and links as (source, target, size). Fixing the node positions keeps the order under my control instead of the automatic layout.

*Communication*
- Explaining results to people without a finance background forced plain definitions: what a sector is, what "moving together" means, and why a company's customers can matter more than what it makes.
- Three measures that agree only at the extremes is itself a result: it tells which claims are safe to make and which are not.



---
