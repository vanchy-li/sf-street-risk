"""Step 4: 按"过街人次"算风险率，并按年龄组比较

HIN 数的是事故数量；这里把分母换成行人暴露量 (每个路口每年估计过街人次)，问两个问题:
  A. 每 1 亿人次过街，哪些街区的 65+ 行人重伤/死亡最多？        -> fig3
  B. 不同年龄组，伤亡落在 HIN 外的比例、HIN 内外每人次风险之比有何不同？ -> fig4

输入:  data/ped_ksi_on_hin.csv (第 2 步), data/raw/hin_2024.geojson,
       data/raw/ped_volume_model_2011.geojson, data/raw/analysis_neighborhoods.geojson
输出:  fig3_older_risk_per_crossing.png, neighborhood_older_ped_risk_per_crossing.csv,
       fig4_age_groups_hin.png, age_groups_hin.csv
依赖:  pip install geopandas matplotlib scipy
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedLocator, NullLocator
from scipy.stats import beta, chi2, norm

RAW, CRS_M, YEARS = "data/raw", 26910, 6          # 2020-2025 共 6 年
plt.rcParams.update({"font.size": 11, "savefig.dpi": 400, "savefig.bbox": "tight"})

# 1) 读数据，打标签 -----------------------------------------------------------
d = pd.read_csv("data/ped_ksi_on_hin.csv")
pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.tb_longitude, d.tb_latitude), crs=4326).to_crs(CRS_M)
AGE_LABELS = ["Under 18", "18–64", "65–74", "75+"]
pts["agegrp"] = pd.cut(pts["age"], bins=[0, 18, 65, 75, 111], right=False, labels=AGE_LABELS)
hin = gpd.read_file(f"{RAW}/hin_2024.geojson").to_crs(CRS_M)
pv = gpd.read_file(f"{RAW}/ped_volume_model_2011.geojson").to_crs(CRS_M)    # 8,135 个路口
pv["on_hin"] = pv.within(hin.geometry.buffer(25).union_all())                 # 路口是否在 HIN 上

# 2) 每起事故 -> 30 m 内最近的路口 (路段中间的事故没有对应流量，不纳入) ---------------
j = gpd.sjoin_nearest(pts, pv[["CNN", "MODEL6_VOL", "on_hin", "geometry"]].rename(columns={"on_hin": "int_on_hin"}),
                      max_distance=30, distance_col="dist")
j = j[~j.index.duplicated()]                                                  # 等距时只保留一个路口
print(f"对上路口: {len(j)}/{len(pts)} (65+: {int(j.older.sum())}/{int(pts.older.sum())})")
VH, VN = pv.loc[pv.on_hin, "MODEL6_VOL"].sum(), pv.loc[~pv.on_hin, "MODEL6_VOL"].sum()


def rate_ratio_ci(a, b):
    """HIN 路口 vs 非 HIN 路口的每人次风险之比 (a, b = 两类路口的事故数)，精确条件法 95% CI"""
    lo = beta.ppf(0.025, a, b + 1) if a > 0 else 0.0
    hi = beta.ppf(0.975, a + 1, b) if b > 0 else np.inf
    odds = lambda p: p / (1 - p) * VN / VH
    return (a / VH) / (b / VN), odds(lo), odds(hi)


def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z**2 / n; c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return c - h, c + h


# 3) A: 街区层面的 65+ 风险率 (每 1 亿人次) -------------------------------------
nbh = gpd.read_file(f"{RAW}/analysis_neighborhoods.geojson").to_crs(CRS_M)
ks = j.groupby("CNN").agg(ksi_all=("older", "size"), ksi_old=("older", "sum"))
pv = pv.merge(ks, left_on="CNN", right_index=True, how="left").fillna({"ksi_all": 0, "ksi_old": 0})
g = gpd.sjoin(pv, nbh, predicate="within").groupby("nhood").agg(
    vol=("MODEL6_VOL", "sum"), ksi_old=("ksi_old", "sum"), ksi_all=("ksi_all", "sum"), n_int=("CNN", "size"))
g["exp100M"] = g["vol"] * YEARS / 1e8
g["rate_old"] = g["ksi_old"] / g["exp100M"]
g["lo"] = (chi2.ppf(0.025, 2 * g["ksi_old"]) / 2 / g["exp100M"]).fillna(0)     # 精确泊松 95% CI
g["hi"] = chi2.ppf(0.975, 2 * (g["ksi_old"] + 1)) / 2 / g["exp100M"]
city = 1e8 * pv["ksi_old"].sum() / (pv["MODEL6_VOL"].sum() * YEARS)
g["above_city"] = g["lo"] > city
print(f"全市 65+ 风险率 {city:.2f} / 1 亿人次；显著高于全市的街区: {g.index[g.above_city].tolist()}")
g.sort_values("rate_old", ascending=False).round(3).to_csv("neighborhood_older_ped_risk_per_crossing.csv")

m = nbh.merge(g.reset_index(), on="nhood").query("nhood != 'Treasure Island'")
m["above_city"] = m["above_city"].astype(bool)
norm_c = mcolors.Normalize(0, 1.8)
fig, ax = plt.subplots(figsize=(6.5, 7.4), layout="constrained")
m.plot(ax=ax, column="rate_old", cmap="Purples", norm=norm_c, edgecolor="white", linewidth=0.6)
hin.plot(ax=ax, color="#1B7F8C", linewidth=0.6, alpha=0.6, zorder=2)
sig = m[m["above_city"]]
sig.boundary.plot(ax=ax, color="black", linewidth=1.6, zorder=3)
offsets = {"Portola": (900, -1100), "Excelsior": (-1300, -900)}               # 小街区的标签挪到外面
for _, r in sig.iterrows():
    c = r.geometry.representative_point(); dx, dy = offsets.get(r.nhood, (0, 0))
    ax.annotate(f"{r.nhood}\n{r.rate_old:.1f}", (c.x, c.y), xytext=(c.x + dx, c.y + dy), ha="center", va="center",
                fontsize=10, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9), zorder=4,
                arrowprops=dict(arrowstyle="-", lw=0.7) if (dx or dy) else None)
xmin, ymin, xmax, ymax = m.total_bounds
ax.set_xlim(xmin - 300, xmax + 300); ax.set_ylim(ymin - 1500, ymax + 300); ax.set_aspect("equal"); ax.set_axis_off()
ax.plot([xmin + 200, xmin + 2200], [ymin - 1000] * 2, color="black", lw=2, solid_capstyle="butt")
ax.text(xmin + 1200, ymin - 750, "2 km", ha="center", va="bottom", fontsize=9)
ax.set_title("Per pedestrian crossing, older pedestrians are most at risk\n"
             "in outer residential neighborhoods (2020–2025)", loc="left")
cb = fig.colorbar(plt.cm.ScalarMappable(cmap="Purples", norm=norm_c), ax=ax, orientation="horizontal",
                  fraction=0.035, pad=0.01, shrink=0.6)
cb.set_label("Aged 65+ killed or seriously injured per 100M pedestrian crossings", fontsize=10)
cb.set_ticks([0, 0.5, 1.0, 1.5]); cb.ax.axvline(city, color="black", lw=1.2)
cb.ax.text(city, 1.15, f"city {city:.2f}", transform=cb.ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=9)
fig.legend(handles=[Patch(facecolor="none", edgecolor="black", lw=1.6, label="Rate above city average (95% CI excludes it)"),
                    Line2D([], [], color="#1B7F8C", lw=1.2, alpha=0.6, label="2024 High Injury Network")],
           loc="outside lower center", ncols=1, fontsize=10)
fig.savefig("fig3_older_risk_per_crossing.png"); plt.close(fig)

# 4) B: 按年龄组比较 -----------------------------------------------------------
rows = []
for grp in AGE_LABELS:
    s, js = pts[pts.agegrp == grp], j[j.agegrp == grp]
    k_off, n = int((~s.on_hin).sum()), len(s)
    lo, hi = wilson(k_off, n)
    rr, rlo, rhi = rate_ratio_ci(int(js.int_on_hin.sum()), int((~js.int_on_hin).sum()))
    rows.append(dict(age_group=grp, n_ksi=n, off_hin=k_off, off_hin_pct=100 * k_off / n,
                     off_lo=100 * lo, off_hi=100 * hi, rate_ratio=rr, rr_lo=rlo, rr_hi=rhi))
res = pd.DataFrame(rows)
print(res.round(2).to_string(index=False))
res.round(3).to_csv("age_groups_hin.csv", index=False)

# 成年人三组 (18-64, 65-74, 75+) 的趋势检验: Cochran-Armitage
k, n, t = res.off_hin.values[1:].astype(float), res.n_ksi.values[1:].astype(float), np.arange(3.0)
p = k.sum() / n.sum()
z = (t * (k - n * p)).sum() / np.sqrt(p * (1 - p) * ((n * t**2).sum() - (n * t).sum()**2 / n.sum()))
print(f"成年人年龄趋势: z = {z:.2f}, p = {2 * norm.sf(abs(z)):.4f}")

cols, mk, yy = ["#6B6B6B", "#6B6B6B", "#D95F02", "#D95F02"], ["s", "o", "^", "^"], np.arange(len(res))[::-1]
fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.6, 4.0), sharey=True, layout="constrained")
for i, r in res.iterrows():
    a1.errorbar(r.off_hin_pct, yy[i], xerr=[[r.off_hin_pct - r.off_lo], [r.off_hi - r.off_hin_pct]], fmt=mk[i],
                color=cols[i], ms=8, mec="black", mew=0.6, elinewidth=1.4)
    a1.text(r.off_hi + 1.5, yy[i], f"{r.off_hin_pct:.0f}%", va="center", fontsize=9)
    a2.errorbar(r.rate_ratio, yy[i], xerr=[[r.rate_ratio - r.rr_lo], [r.rr_hi - r.rate_ratio]], fmt=mk[i],
                color=cols[i], ms=8, mec="black", mew=0.6, elinewidth=1.4)
a1.set_yticks(yy, [f"{g}\n(n = {n})" for g, n in zip(res.age_group, res.n_ksi)])
a1.set_xlim(0, 62); a1.set_xlabel("Share hit off the HIN (%)")
a1.set_title("Among adults, the share hit\noff the network rises with age", loc="left")
a2.axvline(1, color="#6B6B6B", lw=1, ls="--", zorder=0)
a2.text(1.04, yy[0] + 0.45, "equal risk", fontsize=9, color="#6B6B6B", va="center")
a2.set_xscale("log"); a2.set_xlim(0.5, 5)
a2.xaxis.set_major_locator(FixedLocator([0.5, 1, 2, 4])); a2.xaxis.set_minor_locator(NullLocator())
a2.set_xticklabels(["0.5", "1", "2", "4"])
a2.set_xlabel("Risk per crossing, HIN vs off-HIN\nintersections (rate ratio, log scale)")
a2.set_title("…and the HIN's extra risk\nper crossing shrinks", loc="left")
for a in (a1, a2):
    a.set_ylim(-0.6, len(res) - 0.4); a.spines[["top", "right"]].set_visible(False)
for a, letter, dx in [(a1, "a", -0.18), (a2, "b", -0.08)]:
    a.text(dx, 1.02, letter, transform=a.transAxes, fontsize=12, fontweight="bold", va="bottom")
fig.savefig("fig4_age_groups_hin.png"); plt.close(fig)
