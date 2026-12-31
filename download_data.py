"""Step 0: 下载 SFMTA demo 所需的公开数据 (Who bears street risk?)

用法:  python download_data.py
结果:  data/raw/ 下每个数据集一个文件；已下载的文件会跳过。
数据源: DataSF (data.sfgov.org / data.sf.gov) 和 US Census (ACS 5-year, TIGER tracts)。
"""
from pathlib import Path
import requests

RAW = Path(__file__).parent / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# DataSF 迁移到 data.sf.gov，旧域名 data.sfgov.org 仍可用；两个都试
DATASF_HOSTS = ["https://data.sf.gov", "https://data.sfgov.org"]

DATASF = {
    # 文件名: (4x4 ID, 格式, 说明)
    "hin_2024.geojson":         ("enwt-3u8m", "geojson", "2024 High Injury Network (2020-2024 severe/fatal)"),
    "crashes_injury.csv":       ("ubvf-ztfx", "csv",     "Traffic Crashes Resulting in Injury (one row per crash)"),
    "victims_injury.csv":       ("nwes-mmgh", "csv",     "Victims Involved: age, party type, injury degree"),
    "crashes_fatal.csv":        ("dau3-4s8f", "csv",     "Traffic Crashes Resulting in Fatality"),
    "muni_stops.csv":           ("i28k-bkz6", "csv",     "Muni Stops"),
    "schools.csv":              ("7e7j-59qk", "csv",     "Schools (CDE, open as of Feb 2026)"),
}

# ACS 5-year 2023, table B01001 (sex by age): 65+ = male E020-E025 + female E044-E049; E001 = total
# Census API 现在需要 key，所以改用官方 table-based summary file（全国 ~200 MB），只保留旧金山县的普查区
ACS_SF_URL = ("https://www2.census.gov/programs-surveys/acs/summary_file/2023/"
              "table-based-SF/data/5YRData/acsdt5y2023-b01001.dat")
SF_TRACT_PREFIX = "1400000US06075"   # 1400000US = census tract, 06 = CA, 075 = San Francisco
TRACTS_URL = "https://www2.census.gov/geo/tiger/TIGER2023/TRACT/tl_2023_06_tract.zip"


def datasf_url(host, fid, fmt):
    if fmt == "geojson":
        return f"{host}/api/geospatial/{fid}?method=export&format=GeoJSON"
    # 旧的 /api/views/.../rows.csv 已停用 (410)，改用 SODA API；$limit 设大以一次取全表
    return f"{host}/resource/{fid}.csv?$limit=500000"


def fetch(urls, out):
    if out.exists() and out.stat().st_size > 0:
        print(f"  skip  {out.name} (already downloaded)")
        return True
    for url in urls:
        try:
            r = requests.get(url, timeout=120)
            r.raise_for_status()
            out.write_bytes(r.content)
            print(f"  ok    {out.name}  {len(r.content)/1e6:.1f} MB  <- {url}")
            return True
        except Exception as e:
            print(f"  fail  {url}: {e}")
    return False


if __name__ == "__main__":
    print("DataSF:")
    for name, (fid, fmt, desc) in DATASF.items():
        print(f"- {desc}")
        fetch([datasf_url(h, fid, fmt) for h in DATASF_HOSTS], RAW / name)
    print("Census:")
    out = RAW / "acs_b01001_sf_tracts.dat"
    if out.exists() and out.stat().st_size > 0:
        print(f"  skip  {out.name} (already downloaded)")
    else:
        with requests.get(ACS_SF_URL, stream=True, timeout=600) as r, open(out, "w") as f:
            r.raise_for_status()
            for i, line in enumerate(r.iter_lines(decode_unicode=True)):
                if i == 0 or line.startswith(SF_TRACT_PREFIX):
                    f.write(line + "\n")
        print(f"  ok    {out.name}  <- {ACS_SF_URL} (SF tracts only)")
    fetch([TRACTS_URL], RAW / "tl_2023_06_tract.zip")
    # 制图版普查区边界：已裁掉水域，画地图用这个 (TIGER 版包含海湾和海面)
    fetch(["https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_06_tract_500k.zip"],
          RAW / "cb_2023_06_tract_500k.zip")

    # 第 4 步用：行人暴露量 + 分析街区 ------------------------------------------
    print("Exposure:")
    # SFMTA 行人流量模型：每个路口每年估计过街人次 (2011 交通数据 + 2000 普查；之后未更新)
    PV_URL = ("https://services.sfmta.com/arcgis/rest/services/Pedestrian/pedestrian/MapServer/2/query"
              "?where=1%3D1&outFields=CNN,CNNTEXT,ST_NAME1,ST_TYPE1,ST_NAME2,ST_TYPE2,SIGNALIZED,MODEL6_VOL"
              "&outSR=4326&f=geojson")
    fetch([PV_URL], RAW / "ped_volume_model_2011.geojson")
    # DataSF Analysis Neighborhoods (41 个街区)
    fetch([f"{h}/api/geospatial/j2bu-swwd?method=export&format=GeoJSON" for h in DATASF_HOSTS],
          RAW / "analysis_neighborhoods.geojson")
