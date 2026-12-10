"""Summary visuals: the main results of notebooks 01-04 drawn for the presentation.

1. pipeline_numbers(), plot_pipeline()          one-glance overview of the data pipeline
2. crosstab_order(), cluster_names()            sector and cluster order and names used by several charts
3. sankey_figure(), rank_table()                V1: sectors flowing into clusters (Plotly), then every sector's ranks
4. cumulative_returns(), sector_average_paths() growth of each stock and of each sector average
5. plot_sector_paths()                          V2: Energy vs Industrials, coherent vs loose
6. plot_misfit(), misfit_correlations()         V3: one misfit vs its own sector and the sector it moves with
7. correlation_sorted_by_cluster(), plot_heatmap_pair()   V4: correlation sorted by sector vs by cluster
8. plot_rank_slope()                            V5: rank of every sector on the three coherence measures
9. oriented_pca(), pc1_over_time(), plot_pc1_over_time()   V6: the growth vs defensive pattern over the two years
"""

import matplotlib.pyplot as plt  # static plots
import numpy as np  # maths on arrays
import plotly.graph_objects as go  # interactive plots
import polars as pl  # data processing
from matplotlib.colors import LinearSegmentedColormap  # to build our own colour scale

from src import clustering, config  # PCA helpers, file paths and settings
from src.baseline import BLUE, GREY, ORANGE  # same colours as the earlier charts

INK = "#191919"  # dark text and lines
MUTED = "#8c8c8c"  # secondary text and context lines
GRID = "#dddddd"  # light grid lines

# Defensive sectors: the opposite end of component 1 from Information Technology (notebook 03)
DEFENSIVE_SECTORS = ["Consumer Staples", "Utilities", "Real Estate"]

# Eleven colours for the eleven sectors. The order was checked with a colour-vision
# simulator: neighbouring colours stay distinct for red-green and blue-yellow colour
# blindness. Eleven colours is a lot, so the Sankey diagram also names every sector next
# to its band: colour is never the only clue.
SECTOR_PALETTE = [
    "#88CCEE", "#CC6677", "#DDCC77", "#117733", "#332288", "#AA4499",
    "#44AA99", "#882255", "#999933", "#661100", "#888888",
]


def sector_colours(sectors: list[str]) -> dict[str, str]:
    """Fixed colour per sector, assigned in alphabetical order so it never changes."""
    ordered = sorted(sectors)  # alphabetical: the same sector always gets the same colour
    return {s: SECTOR_PALETTE[i] for i, s in enumerate(ordered)}


def _clean_axes(ax):
    """Light grid behind the data and no top/right box edges."""
    ax.grid(color=GRID, linewidth=0.5)  # light grid lines
    ax.set_axisbelow(True)  # grid behind the data
    for side in ["top", "right"]:  # remove the box edges we don't need
        ax.spines[side].set_visible(False)


# ---------------------------------------------------------------------------
# 1. Pipeline overview
# ---------------------------------------------------------------------------
def pipeline_numbers() -> dict:
    """Key numbers of the data pipeline (notebook 01), read from the saved files."""
    raw_sectors = pl.read_parquet(config.RAW_SECTORS_PATH)  # the scraped Wikipedia list
    raw_prices = pl.read_parquet(config.RAW_PRICES_PATH)  # the Yahoo download, long format
    matrix = pl.read_parquet(config.RETURNS_MATRIX_PATH)  # final stocks x days matrix
    n_scraped = raw_sectors.height  # companies on Wikipedia
    n_duplicates = len(config.DUPLICATE_SHARE_CLASSES)  # second share classes removed
    n_stocks = matrix.height  # stocks left at the end
    return {
        "n_scraped": n_scraped,
        "n_duplicates": n_duplicates,
        "n_dropped": n_scraped - n_duplicates - n_stocks,  # dropped for missing history
        "n_stocks": n_stocks,
        "n_price_days": raw_prices["date"].n_unique(),  # trading days with prices
        "n_return_days": matrix.width - 1,  # columns minus the ticker column
        "start": config.START_DATE,
        "end": config.END_DATE,
    }


def plot_pipeline(numbers: dict):
    """Boxes and arrows: two sources -> one lazy Polars query -> the stocks x days matrix."""
    fig, ax = plt.subplots(figsize=(11, 3.4))
    ax.set_xlim(0, 1)  # positions below are fractions of the axes
    ax.set_ylim(0, 1)
    ax.axis("off")  # a diagram, not a chart: no axes

    box = dict(boxstyle="round,pad=0.6", facecolor="white", edgecolor=INK, linewidth=1)  # source boxes
    main = dict(boxstyle="round,pad=0.6", facecolor=BLUE, edgecolor=BLUE)  # highlighted boxes
    boxes = [  # (x, y, text, style, text colour)
        (0.13, 0.78, f"Wikipedia\n{numbers['n_scraped']} companies + GICS sector\n(requests + BeautifulSoup)", box, INK),
        (0.13, 0.22, f"Yahoo Finance\n{numbers['n_price_days']} days of daily prices\n({numbers['start']} to {numbers['end']})", box, INK),
        (0.50, 0.50, "One lazy Polars query\njoin, drop stocks with missing days,\ndaily returns with .over(\"ticker\")", main, "white"),
        (0.85, 0.50, f"Returns matrix\n{numbers['n_stocks']} stocks x {numbers['n_return_days']} days", main, "white"),
    ]
    for x, y, text, style, colour in boxes:  # draw every box with its text centred
        ax.text(x, y, text, ha="center", va="center", fontsize=10, color=colour, bbox=style)

    arrow = dict(arrowstyle="->", color=INK, linewidth=1.2)  # plain arrow
    ax.annotate("", xy=(0.34, 0.58), xytext=(0.27, 0.72), arrowprops=arrow)  # Wikipedia -> query
    ax.annotate("", xy=(0.34, 0.42), xytext=(0.27, 0.28), arrowprops=arrow)  # Yahoo -> query
    ax.annotate("", xy=(0.74, 0.50), xytext=(0.665, 0.50), arrowprops=arrow)  # query -> matrix

    # What was removed on the way, written under the query box
    dropped = (f"removed: {numbers['n_duplicates']} duplicate share classes, "
               f"{numbers['n_dropped']} stocks with too little history")
    ax.text(0.50, 0.12, dropped, ha="center", va="center", fontsize=9, color=MUTED)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 2. Shared ordering and names of sectors and clusters
# ---------------------------------------------------------------------------
def crosstab_order(homes: pl.DataFrame, makeup: pl.DataFrame) -> tuple[list[str], list[int]]:
    """Sector order and cluster order, the same as the crosstab heatmap in notebook 04.

    Clusters are grouped by their main sector (most concentrated sector first);
    sectors follow the position of their home cluster.
    """
    purity_rank = {sector: i for i, sector in enumerate(homes["sector"])}  # homes is sorted by purity
    clusters = (
        makeup.with_columns(pl.col("main_sector").replace_strict(purity_rank).alias("rank"))  # rank of main sector
        .sort("rank", "n_stocks", descending=[False, True])  # bigger clusters first within a sector
    )["cluster"].to_list()
    col_of = {cluster: j for j, cluster in enumerate(clusters)}  # cluster -> position
    sectors = (
        homes.with_columns(pl.col("home_cluster").replace_strict(col_of).alias("col"))  # position of home
        .sort("col", "purity", descending=[False, True])  # follow the clusters, concentrated first
    )["sector"].to_list()
    return sectors, clusters


def cluster_names(makeup: pl.DataFrame) -> dict[int, str]:
    """Short readable name per cluster: its sector if it is 80%+ one sector, else 'mix'."""
    names = {}  # cluster number -> name
    for row in makeup.iter_rows(named=True):  # one cluster at a time
        if row["main_share"] >= 0.8:  # nearly one sector
            names[row["cluster"]] = f"C{row['cluster']} {row['main_sector']}"
        else:  # a mix: name the largest sector and its share
            names[row["cluster"]] = f"C{row['cluster']} mix ({row['main_share']:.0%} {row['main_sector']})"
    return names


# ---------------------------------------------------------------------------
# 3. V1 Sankey diagram: sectors -> clusters
# ---------------------------------------------------------------------------
def _positions(sizes: list[int], gap: float = 0.02) -> list[float]:
    """Vertical centre (0 = top, 1 = bottom) of stacked nodes with the given sizes."""
    space = 1 - gap * (len(sizes) - 1)  # height left after the gaps
    total = sum(sizes)  # all stocks
    centres, top = [], 0.0  # result, and where the next node starts
    for size in sizes:  # stack the nodes from top to bottom
        height = space * size / total  # node height proportional to its stocks
        centres.append(top + height / 2)  # middle of this node
        top += height + gap  # next node starts below this one plus a gap
    return [min(max(c, 0.001), 0.999) for c in centres]  # Plotly needs values strictly inside 0..1


def _faded(hex_colour: str, opacity: float = 0.45) -> str:
    """The same colour, partly transparent, so overlapping bands stay readable."""
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))  # "#RRGGBB" -> red, green, blue
    return f"rgba({r},{g},{b},{opacity})"


def sankey_figure(counts: pl.DataFrame, homes: pl.DataFrame, makeup: pl.DataFrame) -> go.Figure:
    """Sectors on the left, clusters on the right, band width = number of stocks."""
    sector_order, cluster_order = crosstab_order(homes, makeup)  # same order as the crosstab
    names = cluster_names(makeup)  # readable cluster labels
    colours_of = sector_colours(sector_order)  # fixed colour per sector

    n_sectors = len(sector_order)  # node numbers: sectors first, then clusters
    node_of_sector = {s: i for i, s in enumerate(sector_order)}  # sector -> node number
    node_of_cluster = {c: n_sectors + j for j, c in enumerate(cluster_order)}  # cluster -> node number

    sector_size = dict(homes.select("sector", "n_stocks").iter_rows())  # stocks per sector
    cluster_size = dict(makeup.select("cluster", "n_stocks").iter_rows())  # stocks per cluster

    labels = [f"{s} ({sector_size[s]})" for s in sector_order]  # left labels with sector size
    labels += [f"{names[c]} ({cluster_size[c]})" for c in cluster_order]  # right labels with cluster size
    colours = [colours_of[s] for s in sector_order] + [MUTED] * len(cluster_order)  # clusters in grey
    x = [0.001] * n_sectors + [0.999] * len(cluster_order)  # left column, right column
    y = _positions([sector_size[s] for s in sector_order])  # stacked sectors
    y += _positions([cluster_size[c] for c in cluster_order])  # stacked clusters

    source, target, value, link_colour = [], [], [], []  # one entry per band
    for row in counts.iter_rows(named=True):  # one (sector, cluster) pair at a time
        source.append(node_of_sector[row["sector"]])  # band starts at the sector
        target.append(node_of_cluster[row["cluster"]])  # and ends at the cluster
        value.append(row["n"])  # band width = number of stocks
        link_colour.append(_faded(colours_of[row["sector"]]))  # band in the sector's colour

    fig = go.Figure(go.Sankey(
        arrangement="fixed",  # use our x/y positions, do not move nodes around
        node=dict(label=labels, color=colours, x=x, y=y, pad=8, thickness=14,
                  line=dict(color="white", width=0.5),
                  hovertemplate="%{label}<extra></extra>"),
        link=dict(source=source, target=target, value=value, color=link_colour,
                  hovertemplate="%{source.label} -> %{target.label}: %{value} stocks<extra></extra>"),
    ))
    fig.update_layout(
        title="Where each sector's stocks go among the 11 clusters (band width = number of stocks)",
        font=dict(size=12, color=INK), width=1000, height=650,
        margin=dict(l=20, r=20, t=60, b=20), paper_bgcolor="white",
    )
    return fig


def rank_table(measures: pl.DataFrame) -> pl.DataFrame:
    """Rank of every sector on the three coherence measures (1 = most coherent), best on average first.

    measures is the table of compare.compare_measures() (notebook 04).
    """
    ranks = ["rank_gap", "rank_silhouette", "rank_purity"]  # the three measures, in notebook order
    return (
        measures.select("sector", "n_stocks", *ranks)  # only the ranks, not the raw values
        .with_columns(pl.mean_horizontal(ranks).round(1).alias("mean_rank"))  # average over the three, per row
        .sort("mean_rank")  # most coherent on average first
    )


# ---------------------------------------------------------------------------
# 4. Cumulative returns
# ---------------------------------------------------------------------------
def cumulative_returns(returns_long: pl.DataFrame) -> pl.DataFrame:
    """Growth of each stock over the period: (1 + r1)(1 + r2)... - 1, per ticker."""
    return (
        returns_long.lazy()  # describe the steps first, run them at .collect()
        .sort("ticker", "date")  # days in order inside every stock
        .with_columns(
            # cum_prod().over("ticker"): running product, restarted for every stock
            ((1 + pl.col("ret")).cum_prod().over("ticker") - 1).alias("cum_ret")
        )
        .select("date", "ticker", "sector", "cum_ret")  # only what the charts need
        .collect()  # run the plan
    )


def sector_average_paths(returns_long: pl.DataFrame) -> pl.DataFrame:
    """Growth of an equal-weighted portfolio of each sector (average daily return, compounded)."""
    return (
        returns_long.lazy()
        .group_by("sector", "date")  # one group per sector per day
        .agg(pl.col("ret").mean())  # average return of the sector's stocks that day
        .sort("sector", "date")  # days in order inside every sector
        .with_columns(((1 + pl.col("ret")).cum_prod().over("sector") - 1).alias("cum_ret"))
        .collect()
    )


# ---------------------------------------------------------------------------
# 5. V2 Coherent vs loose sector
# ---------------------------------------------------------------------------
def plot_sector_paths(cum: pl.DataFrame, averages: pl.DataFrame, sectors: list[str]):
    """One panel per sector: every stock as a thin line, the sector average in bold.

    The y axis shows what 1 dollar invested on the first day is worth, on a log scale:
    doubling (x2) and halving (x0.5) are the same distance from 1, and one stock that
    grows tenfold does not squash all the other lines.
    """
    fig, axes = plt.subplots(1, len(sectors), figsize=(12, 4.8), sharey=True)  # same scale: a fair look
    for ax, sector in zip(axes, sectors):  # one panel per sector
        stocks = cum.filter(pl.col("sector") == sector)  # this sector's stocks
        for _, path in stocks.group_by("ticker"):  # one thin line per stock
            ax.plot(path["date"], 1 + path["cum_ret"], color=BLUE, alpha=0.3, linewidth=0.8)
        avg = averages.filter(pl.col("sector") == sector)  # the sector average
        ax.plot(avg["date"], 1 + avg["cum_ret"], color=INK, linewidth=2.2, label="Sector average")
        ax.plot([], [], color=BLUE, alpha=0.6, linewidth=0.8, label="One stock")  # legend entry only
        ax.axhline(1, color=MUTED, linewidth=0.8)  # break-even line
        ax.set_yscale("log")  # equal steps for x2 and x0.5
        ticks = [0.25, 0.5, 1, 2, 4, 8, 16]  # readable multiples instead of powers of ten
        ax.set_yticks(ticks, [f"x{t:g}" for t in ticks])
        ax.minorticks_off()  # no unlabelled ticks between the readable ones
        n = stocks["ticker"].n_unique()  # number of stocks in the panel
        ax.set_title(f"{sector} ({n} stocks)")
        ax.set_ylabel("Value of 1 dollar invested (log scale)")
        ax.legend(frameon=False, loc="upper left")
        ax.tick_params(axis="x", labelrotation=30)  # tilt dates so they do not overlap
        _clean_axes(ax)
    fig.suptitle("A coherent sector moves as one; a loose sector fans out")
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 6. V3 One misfit
# ---------------------------------------------------------------------------
def plot_misfit(cum: pl.DataFrame, averages: pl.DataFrame, ticker: str, company: str,
                own_sector: str, other_sector: str):
    """A misfit stock next to its own sector's average and the average of the sector it moves with."""
    stock = cum.filter(pl.col("ticker") == ticker)  # the misfit's path
    own = averages.filter(pl.col("sector") == own_sector)  # its official sector
    other = averages.filter(pl.col("sector") == other_sector)  # the sector it moves with

    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.plot(stock["date"], stock["cum_ret"] * 100, color=INK, linewidth=2)  # the stock
    ax.plot(own["date"], own["cum_ret"] * 100, color=ORANGE, linewidth=2)  # its own sector
    ax.plot(other["date"], other["cum_ret"] * 100, color=BLUE, linewidth=2)  # the sector it moves with
    ax.axhline(0, color=MUTED, linewidth=0.8)  # break-even line

    # Direct labels at the right end of each line instead of a legend
    last = [  # (y position on the last day, label, colour)
        (stock["cum_ret"][-1] * 100, f"{company} ({ticker})", INK),
        (own["cum_ret"][-1] * 100, f"{own_sector} average (its sector)", ORANGE),
        (other["cum_ret"][-1] * 100, f"{other_sector} average", BLUE),
    ]
    end = stock["date"][-1]  # the last day
    for y, text, colour in last:  # write each label just right of its line's end
        ax.annotate(text, xy=(end, y), xytext=(8, 0), textcoords="offset points",
                    va="center", fontsize=9, color=colour, annotation_clip=False)
    ax.set_ylabel("Cumulative return (%)")
    ax.set_title(f"{company} is labelled {own_sector} but moves with {other_sector}")
    _clean_axes(ax)
    fig.tight_layout()
    fig.subplots_adjust(right=0.72)  # leave room on the right for the labels
    return fig


def misfit_correlations(returns_long: pl.DataFrame, ticker: str, sectors: list[str]) -> pl.DataFrame:
    """Correlation of a stock's daily returns with the average daily return of each given sector.

    The stock itself is left out of the sector averages, so it is never compared with itself.
    """
    stock = returns_long.filter(pl.col("ticker") == ticker).select("date", pl.col("ret").alias("stock"))
    rows = []  # one row per sector
    for sector in sectors:
        avg = (
            returns_long.filter((pl.col("sector") == sector) & (pl.col("ticker") != ticker))  # without the stock
            .group_by("date").agg(pl.col("ret").mean().alias("sector_avg"))  # sector average per day
        )
        both = stock.join(avg, on="date")  # line up the days
        rows.append({"sector": sector, "correlation": both.select(pl.corr("stock", "sector_avg")).item()})
    return pl.DataFrame(rows)


# ---------------------------------------------------------------------------
# 7. V4 Correlation heatmap: sorted by sector vs sorted by cluster
# ---------------------------------------------------------------------------
def correlation_sorted_by_cluster(matrix: pl.DataFrame, clusters: pl.DataFrame,
                                  cluster_order: list[int]) -> tuple[np.ndarray, pl.DataFrame]:
    """Correlation matrix with stocks sorted by cluster (in the given order), then sector and ticker."""
    position = {c: i for i, c in enumerate(cluster_order)}  # cluster -> place in the order
    ordered = (
        matrix.join(clusters.select("ticker", "sector", "cluster"), on="ticker")  # add the labels
        .with_columns(pl.col("cluster").replace_strict(position).alias("position"))  # place of the cluster
        .sort("position", "sector", "ticker")  # clusters together, sectors together inside them
    )
    labels = ordered.select("ticker", "sector", "cluster")  # the row order, kept for the plot
    returns = ordered.drop("ticker", "sector", "cluster", "position").to_numpy()  # stocks x days
    return np.corrcoef(returns), labels  # same calculation as the baseline


def _block_ticks(groups: list) -> tuple[list[int], list[float], list]:
    """Start row, centre and name of every block in a sorted list of group labels."""
    starts = [i for i in range(len(groups)) if i == 0 or groups[i] != groups[i - 1]]  # first row of each block
    ends = starts[1:] + [len(groups)]  # one past the last row of each block
    middles = [(s + e - 1) / 2 for s, e in zip(starts, ends)]  # centre of each block
    return starts, middles, [groups[s] for s in starts]


def plot_heatmap_pair(corr_sector: np.ndarray, labels_sector: pl.DataFrame,
                      corr_cluster: np.ndarray, labels_cluster: pl.DataFrame,
                      names: dict[int, str], sil_sector: float, sil_cluster: float):
    """The same correlations twice: stocks sorted by sector (left) and by cluster (right)."""
    # Same colour scale as the baseline: orange (negative) -> grey (zero) -> blue (positive)
    cmap = LinearSegmentedColormap.from_list("orange_grey_blue", [ORANGE, GREY, BLUE])

    fig, axes = plt.subplots(1, 2, figsize=(16, 6.6), layout="constrained")  # constrained: labels fit
    panels = [  # (axis, matrix, group of every row, title)
        (axes[0], corr_sector, labels_sector["sector"].to_list(),
         f"Sorted by official sector (silhouette {sil_sector:.3f})"),
        (axes[1], corr_cluster, [names[c] for c in labels_cluster["cluster"]],
         f"Sorted by KMeans cluster (silhouette {sil_cluster:.3f})"),
    ]
    for ax, corr, groups, title in panels:
        image = ax.imshow(corr, cmap=cmap, vmin=-1, vmax=1)  # draw the matrix as coloured cells
        starts, middles, block_names = _block_ticks(groups)  # where each block sits
        for start in starts[1:]:  # thin line at every block boundary
            ax.axhline(start - 0.5, color=INK, linewidth=0.5)
            ax.axvline(start - 0.5, color=INK, linewidth=0.5)
        ax.set_yticks(middles, block_names, fontsize=8)  # block names on the left
        ax.set_xticks([])  # names once per panel (left side) to avoid clutter
        ax.set_title(title, fontsize=11)
    fig.colorbar(image, ax=axes, shrink=0.7, label="Correlation of daily returns")
    fig.suptitle("Same stocks, same correlations: clusters give clearer blocks than sectors", fontsize=13)
    return fig


# ---------------------------------------------------------------------------
# 8. V5 Rank slope chart
# ---------------------------------------------------------------------------
def plot_rank_slope(measures: pl.DataFrame, highlight: dict[str, str]):
    """Rank of each sector on gap, silhouette and purity: one line per sector.

    highlight maps a sector to a colour; all other sectors are drawn in grey.
    """
    columns = ["rank_gap", "rank_silhouette", "rank_purity"]  # left to right
    titles = ["Correlation gap\n(notebook 02)", "Silhouette\n(notebook 03)", "Purity\n(notebook 04)"]
    x = np.arange(len(columns))  # one x position per measure

    fig, ax = plt.subplots(figsize=(10, 6.5))
    for row in measures.iter_rows(named=True):  # one line per sector
        ranks = [row[c] for c in columns]  # the three ranks of this sector
        shown = row["sector"] in highlight  # highlighted or background
        colour = highlight.get(row["sector"], MUTED)  # its colour, grey if not highlighted
        ax.plot(x, ranks, color=colour, linewidth=2.4 if shown else 1.0, marker="o",
                markersize=6, zorder=3 if shown else 2)  # highlighted lines thicker and on top
        text_colour = INK if shown else MUTED  # names of background sectors in grey
        ax.text(x[0] - 0.06, ranks[0], row["sector"], ha="right", va="center", fontsize=9, color=text_colour)
        ax.text(x[-1] + 0.06, ranks[-1], row["sector"], ha="left", va="center", fontsize=9, color=text_colour)

    ax.set_xticks(x, titles)  # measure names
    ax.xaxis.tick_top()  # along the top
    ax.set_xlim(-1.1, len(columns) - 1 + 1.1)  # room for the sector names
    ax.set_ylim(len(measures) + 0.5, 0.5)  # rank 1 at the top
    ax.set_yticks(range(1, len(measures) + 1))
    ax.set_ylabel("Rank (1 = most coherent)")
    for side in ["right", "bottom"]:  # keep only the left and top axes
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="x", length=0)  # no tick marks under the measure names
    ax.set_title("Three measures agree at the top and bottom, not in the middle", pad=12)
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# 9. V6 Component 1 over time
# ---------------------------------------------------------------------------
def oriented_pca(returns: np.ndarray, labels: pl.DataFrame, n_components: int):
    """PCA on the standardised returns, with component 1 flipped so Information Technology is positive.

    The sign of a component is arbitrary; fixing it makes 'positive' mean 'growth' in every chart.
    Returns the fitted PCA and the scores (stocks x components).
    """
    z = clustering.standardise_rows(returns)  # every stock: mean 0, std 1
    pca, scores = clustering.fit_pca(z, n_components)  # same PCA as notebook 03
    is_tech = (labels["sector"] == "Information Technology").to_numpy()  # rows that are tech stocks
    if scores[is_tech, 0].mean() < 0:  # tech on the negative side: flip component 1
        scores[:, 0] *= -1  # flip every stock's score
        pca.components_[0] *= -1  # and the pattern over days, so both stay consistent
    return pca, scores


def pc1_over_time(pca, dates: list[str], returns_long: pl.DataFrame) -> pl.DataFrame:
    """Component 1 as a pattern over days, next to a simple growth minus defensive return.

    pattern: component 1's value on each day, scaled to standard deviation 1.
             Positive = growth stocks did better than defensive stocks that day.
    spread:  average daily return of Information Technology minus the average of the
             defensive sectors: a plain-money version of the same idea.
    """
    pattern = pca.components_[0] / pca.components_[0].std()  # one number per day, std 1
    table = pl.DataFrame({"date": pl.Series(dates).str.to_date(), "pattern": pattern})  # text -> date

    spread = (
        returns_long.lazy()
        .with_columns(
            pl.when(pl.col("sector") == "Information Technology").then(pl.lit("growth"))  # tech
            .when(pl.col("sector").is_in(DEFENSIVE_SECTORS)).then(pl.lit("defensive"))  # defensive
            .otherwise(None)  # every other sector gets no side
            .alias("side")
        )
        .drop_nulls("side")  # keep only the two sides
        .group_by("date", "side").agg(pl.col("ret").mean())  # average return per side per day
        .collect()  # pivot needs a normal DataFrame, so run the plan here
        .pivot(on="side", index="date", values="ret")  # one column per side
        .select("date", (pl.col("growth") - pl.col("defensive")).alias("spread"))  # difference per day
    )
    return (
        table.join(spread, on="date")  # line the two up by date
        .sort("date")
        .with_columns(
            pl.col("pattern").cum_sum().alias("cum_pattern"),  # running total of the pattern
            ((1 + pl.col("spread")).cum_prod() - 1).alias("cum_spread"),  # compounded spread
        )
    )


def plot_pc1_over_time(table: pl.DataFrame):
    """Two stacked panels with the same dates: running total of component 1, and growth minus defensive."""
    fig, axes = plt.subplots(2, 1, figsize=(11, 6.5), sharex=True)  # same dates on both panels
    axes[0].plot(table["date"], table["cum_pattern"], color=BLUE, linewidth=2)
    axes[0].set_ylabel("Running total\n(standardised units)")
    axes[0].set_title("Component 1 added up day by day (up = growth beats defensive)", fontsize=11, loc="left")

    axes[1].plot(table["date"], table["cum_spread"] * 100, color=ORANGE, linewidth=2)
    axes[1].set_ylabel("Cumulative return (%)")
    axes[1].set_title("Information Technology minus defensive sectors (equal-weighted averages)",
                      fontsize=11, loc="left")
    for ax in axes:  # same styling on both panels
        ax.axhline(0, color=MUTED, linewidth=0.8)  # zero line
        _clean_axes(ax)
    fig.suptitle("The growth vs defensive pattern over the two years")
    fig.tight_layout()
    return fig
