"""Step 5: 把分析结果打包成交互式 dashboard (单个 HTML 文件)

输入:  data/ped_ksi_on_hin.csv (第 2 步) + data/raw/ 里的 HIN、行人流量模型、街区、普查区、ACS
       hin_corridors_older_ped_ksi.csv (第 2 步), age_groups_hin.csv (第 4 步)
模板:  dashboard/template.html  (里面的 /*__DATA__*/ 会被替换成数据)
输出:  docs/explorer/index.html  (可直接放到 GitHub Pages)
依赖:  pip install geopandas
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import shapely

ROOT = Path(__file__).parent
RAW, CRS_M, YEARS = ROOT / "data" / "raw", 26910, 6


def to_geojson(gdf, cols, tol_m):
    """简化几何 (tol_m 米)、转经纬度、坐标保留 5 位小数，让文件变小"""
    g = gdf[cols + ["geometry"]].copy()
    g["geometry"] = g.geometry.simplify(tol_m)
    g = g.to_crs(4326)
    g["geometry"] = shapely.set_precision(g.geometry.values, 1e-5)
    return json.loads(g.to_json(drop_id=True))


# 1) 伤亡点：年龄组、是否对上路口、所在街区 --------------------------------------
d = pd.read_csv(ROOT / "data" / "ped_ksi_on_hin.csv")
pts = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d.tb_longitude, d.tb_latitude), crs=4326).to_crs(CRS_M)
pts["grp"] = pd.cut(pts["age"], bins=[0, 18, 65, 75, 111], right=False,
                    labels=["u18", "18-64", "65-74", "75+"]).astype(str)
pv = gpd.read_file(RAW / "ped_volume_model_2011.geojson").to_crs(CRS_M)
near = gpd.sjoin_nearest(pts[["geometry"]], pv[["MODEL6_VOL", "geometry"]], max_distance=30)
pts["int"] = pts.index.isin(near.index).astype(int)          # 1 = 30 m 内有建模路口，可算风险率

nbh = gpd.read_file(RAW / "analysis_neighborhoods.geojson").to_crs(CRS_M)
inn = gpd.sjoin(pts[["geometry"]], nbh[["nhood", "geometry"]], predicate="within")
pts["nh"] = inn[~inn.index.duplicated()]["nhood"].reindex(pts.index).fillna("")
# 对上路口的事故，用路口所在的街区 (与第 4 步的风险率计算一致；边界上的事故才会不同)
pv_nh = gpd.sjoin(pv[["geometry"]], nbh[["nhood", "geometry"]], predicate="within")["nhood"]
pv_nh = pv_nh[~pv_nh.index.duplicated()]
near = near[~near.index.duplicated()]
pts.loc[near.index, "nh"] = near["index_right"].map(pv_nh).fillna(pts.loc[near.index, "nh"])

# 2) 每个街区的暴露量 (亿人次) ------------------------------------------------
expo = gpd.sjoin(pv, nbh, predicate="within").groupby("nhood")["MODEL6_VOL"].sum() * YEARS / 1e8
nbh["exp"] = nbh["nhood"].map(expo).fillna(0).round(4)
nbh = nbh[nbh["nhood"] != "Treasure Island"]                  # 没有建模路口，也不在研究范围内

# 3) HIN (按街名合并) 和普查区 (65+ 比例与密度) ------------------------------------
hin = gpd.read_file(RAW / "hin_2024.geojson").to_crs(CRS_M).dissolve(by="full_street_name").reset_index()
acs = pd.read_csv(RAW / "acs_b01001_sf_tracts.dat", sep="|")
acs["GEOID"] = acs["GEO_ID"].str[-11:]
cols65 = [f"B01001_E{i:03d}" for i in list(range(20, 26)) + list(range(44, 50))]
acs["pop"], acs["pop65"] = acs["B01001_E001"], acs[cols65].sum(axis=1)
tr = gpd.read_file(f"zip://{RAW / 'cb_2023_06_tract_500k.zip'}")
tr = tr[tr["COUNTYFP"] == "075"].to_crs(CRS_M).merge(acs[["GEOID", "pop", "pop65"]], on="GEOID")
tr = tr[tr.geometry.centroid.x > 530000].copy()
tr["share"] = np.where(tr["pop"] >= 100, (100 * tr["pop65"] / tr["pop"]).round(1), None)
tr["dens"] = (tr["pop65"] / (tr["ALAND"] / 1e6)).round(0)

# 4) 静态表 -----------------------------------------------------------------
corr = pd.read_csv(ROOT / "hin_corridors_older_ped_ksi.csv").head(15)
ages = pd.read_csv(ROOT / "age_groups_hin.csv")

data = {
    "pts": pts.to_crs(4326).assign(lat=lambda x: x.geometry.y.round(5), lon=lambda x: x.geometry.x.round(5))
              [["lat", "lon", "age", "grp", "year", "victim_degree_of_injury", "on_hin", "int", "nh",
                "primary_rd", "secondary_rd"]]
              .assign(fatal=lambda x: (x.victim_degree_of_injury == "Fatal Injury").astype(int),
                      on_hin=lambda x: x.on_hin.astype(int), age=lambda x: x.age.astype(int))
              .drop(columns="victim_degree_of_injury").fillna("").values.tolist(),
    "ptCols": ["lat", "lon", "age", "grp", "year", "on_hin", "int", "nh", "rd1", "rd2", "fatal"],
    "nh": to_geojson(nbh, ["nhood", "exp"], 10),
    "hin": to_geojson(hin, ["full_street_name"], 4),
    "tracts": to_geojson(tr, ["GEOID", "share", "dens", "pop65"], 10),
    "corridors": corr[["full_street_name", "miles", "ped_ksi", "older_ksi", "older_fatal", "older_per_mile"]]
                 .round(2).values.tolist(),
    "ages": ages[["age_group", "n_ksi", "off_hin_pct", "off_lo", "off_hi", "rate_ratio", "rr_lo", "rr_hi"]]
            .round(2).values.tolist(),
    "meta": {"years": "2020–2025", "accessed": "December 30, 2026", "n": int(len(pts))},
}
html = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
out = ROOT / "docs" / "explorer" / "index.html"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html.replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":"))),
               encoding="utf-8")
print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB): {len(data['pts'])} points, "
      f"{len(data['nh']['features'])} neighborhoods, {len(data['hin']['features'])} HIN streets, "
      f"{len(data['tracts']['features'])} tracts; points at a modelled intersection: {int(pts['int'].sum())}")
