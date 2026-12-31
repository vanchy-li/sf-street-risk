"""Step 3: 主图 (静态地图) + 交互地图

问题: HIN 外的 65+ 行人重伤/死亡点，是不是落在老年人比例高的普查区？
输入:  data/ped_ksi_on_hin.csv (第 2 步), data/raw/hin_2024.geojson,
       data/raw/cb_2023_06_tract_500k.zip, data/raw/acs_b01001_sf_tracts.dat
输出:  fig1_older_ped_ksi_hin_map.png, interactive_map.html
依赖:  pip install geopandas matplotlib folium scipy
"""
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from scipy.stats import mannwhitneyu
import folium
import branca.colormap as bcm

RAW, CRS_M = "data/raw", 26910
HIN_C, OFF_C = "#1B7F8C", "#D95F02"     # 蓝绿 = 在 HIN 上；橙色三角 = HIN 外（形状也不同，色盲可分）

# 1) 普查区 65+ 比例 (ACS B01001) ---------------------------------------------
acs = pd.read_csv(f"{RAW}/acs_b01001_sf_tracts.dat", sep="|")
acs["GEOID"] = acs["GEO_ID"].str[-11:]
cols65 = [f"B01001_E{i:03d}" for i in list(range(20, 26)) + list(range(44, 50))]
acs["pop"], acs["pop65"] = acs["B01001_E001"], acs[cols65].sum(axis=1)
tr = gpd.read_file(f"zip://{RAW}/cb_2023_06_tract_500k.zip")
tr = tr[tr["COUNTYFP"] == "075"].to_crs(CRS_M).merge(acs[["GEOID", "pop", "pop65"]], on="GEOID")
tr["share65"] = np.where(tr["pop"] >= 100, 100 * tr["pop65"] / tr["pop"], np.nan)  # 人口 <100 的区不算比例
tr = tr[tr.geometry.centroid.x > 530000]                                          # 去掉 Farallon 群岛

# 2) 读入第 2 步的点，给每个点挂上所在普查区的 65+ 比例 ------------------------------
d = pd.read_csv("data/ped_ksi_on_hin.csv")
pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.tb_longitude, d.tb_latitude), crs=4326).to_crs(CRS_M)
o = gpd.sjoin(pts[pts["older"]], tr[["GEOID", "share65", "geometry"]], predicate="within", how="left")
on, off = o[o["on_hin"]], o[~o["on_hin"]]
print(f"HIN 上: 所在普查区 65+ 比例中位数 {on.share65.median():.1f}%  (n={len(on)})")
print(f"HIN 外: 所在普查区 65+ 比例中位数 {off.share65.median():.1f}%  (n={len(off)})")
print(f"Mann-Whitney p = {mannwhitneyu(off.share65.dropna(), on.share65.dropna()).pvalue:.3f}")

# 3) 静态主图 ----------------------------------------------------------------
hin = gpd.read_file(f"{RAW}/hin_2024.geojson").to_crs(CRS_M)
greys = mcolors.LinearSegmentedColormap.from_list("greys_cap", plt.cm.Greys(np.linspace(0.04, 0.72, 256)))
plt.rcParams.update({"font.size": 11, "savefig.dpi": 400, "savefig.bbox": "tight"})
fig, ax = plt.subplots(figsize=(6.5, 7.6), layout="constrained")
tr.plot(ax=ax, column="share65", cmap=greys, vmin=0, vmax=40, edgecolor="white", linewidth=0.3,
        missing_kwds={"color": "#F7F7F7", "hatch": "////", "edgecolor": "#BDBDBD", "linewidth": 0.3})
hin.plot(ax=ax, color=HIN_C, linewidth=0.9, alpha=0.85, zorder=2)
ax.scatter(on.geometry.x, on.geometry.y, s=16, color=HIN_C, edgecolor="white", linewidth=0.5, zorder=3)
ax.scatter(off.geometry.x, off.geometry.y, s=46, marker="^", color=OFF_C, edgecolor="black", linewidth=0.6, zorder=4)
xmin, ymin, xmax, ymax = tr.total_bounds
ax.set_xlim(xmin - 300, xmax + 300); ax.set_ylim(ymin - 300, ymax + 300)
ax.set_aspect("equal"); ax.set_axis_off()
ax.plot([xmin + 200, xmin + 2200], [ymin + 300] * 2, color="black", lw=2, solid_capstyle="butt")   # 2 km 比例尺
ax.text(xmin + 1200, ymin + 550, "2 km", ha="center", va="bottom", fontsize=9)
ax.set_title("Nearly 1 in 3 older pedestrians killed or seriously injured\n"
             "was hit off the High Injury Network (2020–2025)", loc="left")
cb = fig.colorbar(plt.cm.ScalarMappable(cmap=greys, norm=plt.Normalize(0, 40)), ax=ax,
                  orientation="horizontal", fraction=0.035, pad=0.01, shrink=0.55, extend="max")
cb.set_label("Residents aged 65+, % of census tract (ACS 2019–2023)", fontsize=10)
fig.legend(handles=[
    Line2D([], [], color=HIN_C, lw=1.5, label="2024 High Injury Network"),
    Line2D([], [], marker="o", ls="", color=HIN_C, mec="white", ms=6,
           label=f"Aged 65+, killed or seriously injured, on HIN (n = {len(on)})"),
    Line2D([], [], marker="^", ls="", color=OFF_C, mec="black", ms=8,
           label=f"Aged 65+, killed or seriously injured, off HIN (n = {len(off)})"),
    Patch(facecolor="#F7F7F7", edgecolor="#BDBDBD", hatch="////", label="Tract with fewer than 100 residents")],
    loc="outside lower center", ncols=1, fontsize=10)
fig.savefig("fig1_older_ped_ksi_hin_map.png")

# 4) 交互地图 (Folium)：可开关图层，鼠标悬停看年份、伤情、年龄、路口 ------------------
tr_w, hin_w, o_w = tr.to_crs(4326), hin.to_crs(4326)[["full_street_name", "geometry"]], o.to_crs(4326)
tr_w["share65"] = tr_w["share65"].round(1)
cmap = bcm.LinearColormap(["#F7F7F7", "#BDBDBD", "#636363"], vmin=0, vmax=40,
                          caption="Residents aged 65+, % of census tract (ACS 2019–2023)")
m = folium.Map(location=[37.76, -122.44], zoom_start=12, tiles="OpenStreetMap", control_scale=True)
folium.GeoJson(tr_w[["GEOID", "pop", "pop65", "share65", "geometry"]], name="Share aged 65+ (census tract)",
               style_function=lambda f: {"fillColor": "#F7F7F7" if f["properties"]["share65"] is None
                                         else cmap(min(f["properties"]["share65"], 40)),
                                         "color": "white", "weight": 0.4, "fillOpacity": 0.6},
               tooltip=folium.GeoJsonTooltip(["share65", "pop65", "pop"],
                                             aliases=["65+ share (%)", "Residents 65+", "Residents"])).add_to(m)
cmap.add_to(m)
folium.GeoJson(hin_w, name="2024 High Injury Network",
               style_function=lambda f: {"color": HIN_C, "weight": 2, "opacity": 0.85},
               tooltip=folium.GeoJsonTooltip(["full_street_name"], aliases=["HIN street"])).add_to(m)
for flag, color in [(True, HIN_C), (False, OFF_C)]:
    sub = o_w[o_w["on_hin"] == flag]
    fg = folium.FeatureGroup(name=f"Aged 65+, {'on' if flag else 'off'} HIN (n = {len(sub)})")
    for _, r in sub.iterrows():
        tip = (f"{int(r.year)} · {r.victim_degree_of_injury} · age {int(r.age)}<br>"
               f"{str(r.primary_rd).title()} & {str(r.secondary_rd).title()}")
        folium.CircleMarker([r.geometry.y, r.geometry.x], radius=5 if flag else 6,
                            color="white" if flag else "black", weight=1, fill=True,
                            fill_color=color, fill_opacity=0.95, tooltip=tip).add_to(fg)
    fg.add_to(m)
folium.LayerControl(collapsed=False).add_to(m)
m.save("interactive_map.html")
