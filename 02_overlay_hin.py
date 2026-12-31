"""Step 2: 把行人重伤/死亡点叠到 2024 High Injury Network 上

问题 1: 65+ 行人的 KSI 有多少落在 HIN 上？和 65 岁以下比呢？
问题 2: 哪些 HIN 走廊上的 65+ 行人 KSI 最多 / 每英里最密？

输入:  data/raw/hin_2024.geojson, data/ped_ksi_2020_2025.csv (第 1 步输出)
输出:  data/ped_ksi_on_hin.csv            (每个点是否在 HIN 上)
       hin_corridors_older_ped_ksi.csv     (126 条 HIN 走廊排名表)
依赖:  pip install geopandas scipy
"""
import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.stats import fisher_exact

BUF = 25          # 米。事故点被地理编码到道路中心线或路口，25 m 足够覆盖"在这条路上"的点
CRS_M = 26910     # UTM 10N，单位是米，适合在旧金山算距离和长度

# 1) 读入 HIN 和第 1 步的 KSI 点，统一投影到米制坐标 ------------------------------
hin = gpd.read_file("data/raw/hin_2024.geojson").to_crs(CRS_M)
hin["miles"] = pd.to_numeric(hin["corrected_length_miles"])
ksi = pd.read_csv("data/ped_ksi_2020_2025.csv").dropna(subset=["tb_latitude", "tb_longitude"])
pts = gpd.GeoDataFrame(ksi, geometry=gpd.points_from_xy(ksi.tb_longitude, ksi.tb_latitude),
                       crs=4326).to_crs(CRS_M)

# 2) 点是否落在 HIN 25 m 缓冲区内 -------------------------------------------------
pts["on_hin"] = pts.within(hin.geometry.buffer(BUF).union_all())
old, young = pts[pts.older], pts[~pts.older]
print(f"65+ 在 HIN 上: {old.on_hin.sum()}/{len(old)} = {100 * old.on_hin.mean():.1f}%")
print(f"<65 在 HIN 上: {young.on_hin.sum()}/{len(young)} = {100 * young.on_hin.mean():.1f}%")

# 3) 差异是否只是偶然？Fisher 精确检验 (2x2: 年龄组 x 是否在 HIN 外) -----------------
tbl = [[(~old.on_hin).sum(), old.on_hin.sum()], [(~young.on_hin).sum(), young.on_hin.sum()]]
odds, p = fisher_exact(tbl)
print(f"65+ 落在 HIN 外的几率是 <65 的 {odds:.2f} 倍 (Fisher p = {p:.3f})")

# 4) 走廊排名：同名街道的 HIN 段合并成一条走廊；路口的点可能同时算进两条走廊 ----------
corr = hin.dissolve(by="full_street_name", aggfunc={"miles": "sum"}).reset_index()
corr["geometry"] = corr.geometry.buffer(BUF)
j = gpd.sjoin(pts[["older", "victim_degree_of_injury", "geometry"]],
              corr[["full_street_name", "geometry"]], predicate="within")
agg = j.groupby("full_street_name").agg(ped_ksi=("older", "size"), older_ksi=("older", "sum"))
agg["older_fatal"] = (j[j.older & (j.victim_degree_of_injury == "Fatal Injury")]
                      .groupby("full_street_name").size())
res = corr[["full_street_name", "miles"]].merge(agg.fillna(0), on="full_street_name", how="left").fillna(0)
res["older_per_mile"] = res.older_ksi / res.miles
res["older_share_%"] = np.where(res.ped_ksi > 0, 100 * res.older_ksi / res.ped_ksi, np.nan)
res = res.sort_values(["older_ksi", "older_per_mile"], ascending=False)
print(res.head(10).round(2).to_string(index=False))

# 5) 保存 --------------------------------------------------------------------
res.round(3).to_csv("hin_corridors_older_ped_ksi.csv", index=False)
pts.to_crs(4326).drop(columns="geometry").to_csv("data/ped_ksi_on_hin.csv", index=False)
