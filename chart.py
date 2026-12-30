# Draw the chart for experiment 1.
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from experiments import OUT

d = pd.read_csv(os.path.join(OUT, "1_selectivity.csv"))
fig, ax = plt.subplots(figsize=(8, 4.2))
ax.plot(d.pct_of_table, d.index_ms, marker="o", color="#3b7ea1", label="Using the index")
ax.plot(d.pct_of_table, d.scan_ms, marker="o", color="#c4572e", label="Reading the whole table")
for r in d[d.pct_of_table > 3].itertuples():
    ax.annotate(r.partner, (r.pct_of_table, r.index_ms), textcoords="offset points", xytext=(6, -13), fontsize=9)
ax.set_xlabel("Share of the table that matches the query (%)")
ax.set_ylabel("Median time (ms)")
ax.set_ylim(0)
ax.set_xlim(0, d.pct_of_table.max() * 1.1)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(frameon=False)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "selectivity.png"), dpi=150)
