"""Step 1: 筛出 65 岁以上行人的重伤/死亡记录 (KSI = Killed or Severely Injured)

输入:  data/raw/victims_injury.csv      (DataSF nwes-mmgh，一行 = 一位受伤者)
       data/raw/acs_b01001_sf_tracts.dat (ACS 2019-2023 五年数据，按年龄分的人口)
输出:  data/ped_ksi_2020_2025.csv        (所有行人 KSI 点位，带 older 标记，供第 2 步空间分析)
"""
import pandas as pd

RAW = "data/raw"
YEARS = (2020, 2025)          # 与 2024 HIN (2020-2024) 对齐，再加上完整的 2025 年；2026 未满一年，不纳入
KSI = ["Severe Injury", "Fatal Injury"]

# 1) 读入受伤者表 ------------------------------------------------------------
v = pd.read_csv(f"{RAW}/victims_injury.csv", low_memory=False)
v["age"] = pd.to_numeric(v["victim_age"], errors="coerce")     # 年龄字段里有 -963、1803 这类录入错误
v["year"] = pd.to_numeric(v["accident_year"], errors="coerce")

# 2) 只保留行人 + 目标年份 + 合理年龄 (0-110) ------------------------------------
ped = v[(v["victim_role"] == "Pedestrian") & v["year"].between(*YEARS)].copy()
n_bad_age = (~ped["age"].between(0, 110)).sum()
ped = ped[ped["age"].between(0, 110)]
print(f"行人受伤者 {YEARS[0]}-{YEARS[1]}: {len(ped) + n_bad_age}，其中年龄缺失/异常 {n_bad_age} 条被剔除")

# 3) 打标记：是否 65+、是否重伤或死亡 -------------------------------------------
ped["older"] = ped["age"] >= 65
ped["ksi"] = ped["victim_degree_of_injury"].isin(KSI)

# 4) 按年统计：行人 KSI 里老年人占多少 -------------------------------------------
tab = ped[ped["ksi"]].groupby("year").agg(ped_ksi=("ksi", "size"), older_ksi=("older", "sum"))
tab["older_share_%"] = (100 * tab["older_ksi"] / tab["ped_ksi"]).round(1)
print(tab)
tot = tab[["ped_ksi", "older_ksi"]].sum()
print(f"合计: 行人 KSI {tot.ped_ksi}，其中 65+ {tot.older_ksi} ({100 * tot.older_ksi / tot.ped_ksi:.1f}%)")

# 5) 同样是被撞，老年人更容易重伤/死亡吗？ -----------------------------------------
for label, grp in [("65+", ped[ped["older"]]), ("65 岁以下", ped[~ped["older"]])]:
    print(f"{label}: 受伤后成为 KSI 的比例 {100 * grp['ksi'].mean():.1f}%")

# 6) 对照：65+ 在旧金山总人口中的占比 (ACS B01001: 男 E020-E025 + 女 E044-E049) ------
acs = pd.read_csv(f"{RAW}/acs_b01001_sf_tracts.dat", sep="|")
cols65 = [f"B01001_E{i:03d}" for i in list(range(20, 26)) + list(range(44, 50))]
pop, pop65 = acs["B01001_E001"].sum(), acs[cols65].sum(axis=1).sum()
print(f"旧金山人口 {pop:,}，65+ {pop65:,} ({100 * pop65 / pop:.1f}%)")

# 7) 保存行人 KSI 点位，第 2 步做空间叠加用 -------------------------------------
keep = ["unique_id", "case_id_pkey", "year", "collision_datetime", "age", "victim_sex",
        "victim_degree_of_injury", "primary_rd", "secondary_rd", "tb_latitude", "tb_longitude", "older"]
ped[ped["ksi"]][keep].to_csv("data/ped_ksi_2020_2025.csv", index=False)
