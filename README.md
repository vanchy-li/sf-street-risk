# Who bears street risk? Older pedestrians and San Francisco's High Injury Network

**Nearly 1 in 3 older pedestrians killed or seriously injured in San Francisco (2020–2025) was hit off the High Injury Network, compared with 1 in 5 adults under 65. Per pedestrian crossing, streets off the network are not clearly safer for older adults.**

![Map of San Francisco showing the 2024 High Injury Network and older pedestrians killed or seriously injured, on and off the network, over census tracts shaded by share of residents aged 65+](fig1_older_ped_ksi_hin_map.png)

*Pedestrians aged 65+ killed or seriously injured (KSI), 2020–2025, from SFPD crash reports. Teal circles: within 25 m of the 2024 High Injury Network (HIN). Orange triangles: off the HIN. Tracts shaded by share of residents aged 65+ (ACS 2019–2023).*

**[Open the risk explorer →](https://vanchy-li.github.io/sf-street-risk/explorer/)** (guided three-step tour; switch between count and risk per crossing, filter by age, click a neighborhood) · [simple interactive map](https://vanchy-li.github.io/sf-street-risk/)

## Why this question

San Francisco's 2024 High Injury Network, the 13% of city streets with 74% of severe and fatal injuries, guides where the city invests in street safety. It is built from where injuries *concentrate*: counts per mile, not risk per person walking. Pedestrians, and older adults in particular, make up a growing share of traffic deaths. This project asks whether a count-based network also covers where older pedestrians are hurt, and where walking is riskiest for them.

## Findings

1. **Older adults are over-represented and hit harder.** People aged 65+ are 17.2% of San Francisco's residents but 26.5% of pedestrians killed or seriously injured in 2020–2025 (160 of 604: 119 severe injuries, 41 deaths). Once struck, 21.4% of older pedestrian victims were killed or seriously injured, against 14.5% of those under 65.

2. **The older the adult, the more often they are hit off the network.** 20% of KSI pedestrians aged 18–64 were hit off the HIN, 26% of those aged 65–74 and 34% of those 75+ (trend test p = 0.005). Overall, 30.6% of older victims were off the HIN against 21.2% of younger ones (Fisher's exact test, odds ratio 1.64, p = 0.022). The older-adult share held in 2025 (69.7% on the HIN), a year outside the data the 2024 HIN was built from.

   ![Two dot plots by age group: share of pedestrian KSI hit off the HIN, and the per-crossing rate ratio of HIN to off-HIN intersections, with 95% intervals](fig4_age_groups_hin.png)

3. **Per crossing, the network's extra risk fades with age.** Dividing crashes by modelled pedestrian crossings at each intersection, HIN intersections are 2.9 times as risky per crossing as other intersections for adults 18–64 (95% CI 2.2–3.8), but only 1.4 times for those 65+ (0.97–2.0) and 1.2 times for those 75+ (0.75–2.0). By neighborhood, four outer residential areas have older-pedestrian rates above the citywide 0.24 per 100 million crossings: Portola (1.8), Excelsior (1.1), Sunset/Parkside (0.9) and Outer Richmond (0.7).

   ![Map of San Francisco neighborhoods shaded by older pedestrians killed or seriously injured per 100 million crossings, with four neighborhoods outlined as above the city rate](fig3_older_risk_per_crossing.png)

4. **Off-network cases are scattered through residential streets.** No street has more than two of the 49 off-network cases (14 of them deaths), which lie a median 206 m from the nearest HIN segment. They tend to fall in tracts with a higher *share* of older residents (median 19.9% aged 65+ vs 16.4% for on-network cases; p = 0.063), but not a higher *density*: the densest older populations, in the northeast core, are already on the network ([`fig2_older_density_map.png`](fig2_older_density_map.png)).

On the network, older pedestrian KSI cluster in the Tenderloin–SoMa–Mission area; per mile, 3rd St, Stockton St and Valencia St rank highest ([`hin_corridors_older_ped_ksi.csv`](hin_corridors_older_ped_ksi.csv)). Counts per corridor are small (at most 10), so rankings shift with one or two crashes.

## Implication

The HIN works as designed: for working-age pedestrians, crashes and risk per crossing both concentrate on it. Older pedestrians' severe crashes are spread across lower-traffic residential streets where few people walk, so no single street reaches the network's threshold even where each crossing is comparatively risky. A complementary, systemic layer (screening intersections in outer neighborhoods with many older residents for low-cost treatments such as longer crossing times, leading pedestrian intervals and daylighting) would reach risk the HIN by design cannot.

## Data

| Dataset | Source | Use |
|---|---|---|
| 2024 High Injury Network (`enwt-3u8m`) | DataSF / SFDPH | HIN segments |
| Traffic Crashes Resulting in Injury: Victims Involved (`nwes-mmgh`) | DataSF / SFPD | victim age, role, injury severity, location |
| Pedestrian volume model (`MTA.pedvolumemodel`) | SFMTA | estimated annual crossings at 8,135 intersections |
| Analysis Neighborhoods (`j2bu-swwd`) | DataSF | neighborhood rates |
| ACS 2019–2023 5-year, table B01001 | US Census Bureau | residents aged 65+ by tract |
| 2023 cartographic tract boundaries | US Census Bureau | maps and tract join |

Downloaded by `download_data.py` (data accessed December 30, 2026). The script also fetches injury crashes, fatalities, Muni stops and schools for later extensions.

## Method

1. `01_clean_older_pedestrians.py`: keep pedestrian victims 2020–2025 with a severe or fatal injury; drop 76 records with missing or impossible ages; flag age 65+.
2. `02_overlay_hin.py`: a victim is "on the HIN" if the crash point lies within 25 m of a HIN segment (UTM 10N). Compare on/off shares by age with Fisher's exact test; rank HIN corridors (segments merged by street name; an intersection crash can count for two corridors).
3. `03_maps.py`: join points to tracts, compare tract 65+ shares (Mann–Whitney), draw the static and interactive maps.
4. `04_exposure_and_age.py`: assign crashes to the nearest modelled intersection within 30 m (535 of 603; mid-block crashes excluded); rate = KSI ÷ (annual crossings × 6 years); exact Poisson intervals; age-group trend by Cochran–Armitage test.

```bash
pip install -r requirements.txt
python download_data.py
python 01_clean_older_pedestrians.py && python 02_overlay_hin.py && python 03_maps.py && python 04_exposure_and_age.py
```

## Limitations

- **Police reports only.** SFPD records undercount severe injuries; the official HIN also uses hospital, ambulance and medical examiner data, so on-network shares here are not directly comparable to the city's.
- **Partly circular.** The 2024 HIN is built from 2020–2024 severe and fatal injuries, so crashes in those years are more likely to fall on it. The 2025 check guards against this only for one year (33 older victims).
- **Old, all-age exposure.** The pedestrian volume model uses 2011 transportation data and 2000 Census data and was never updated, and it counts all pedestrians. Where older adults make up more of the people walking (likely in the outer neighborhoods), their rate per crossing is overstated relative to their own walking.
- **Small numbers.** Corridor and neighborhood counts are single digits; intervals are wide, and the tract comparison is not statistically significant.
- **Location precision.** Crashes are geocoded to centerlines and intersections; the 25 m and 30 m distances are judgment calls.
- The HIN is a description of where injuries concentrated, not a prediction of future risk.

## Author

Vanchy (Weizhi Li), Ph.D. candidate in Geography (GIS and remote sensing), Clark University · [vanchy-li.github.io](https://vanchy-li.github.io)
