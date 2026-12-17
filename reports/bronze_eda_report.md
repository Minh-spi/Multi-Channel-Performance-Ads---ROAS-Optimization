# Bronze Layer — Exploratory Data Analysis (EDA) Report

- **Source file:** `marketing_dataset.xlsx` (sheet `Raw_Data`)
- **Shape:** `720` rows × `25` columns
- **Date range:** `2026-01-01` to `2026-03-31` (`90` unique days)
- **Missing values:** `0`
- **Exact duplicate rows:** `0`
- **Grain duplicates** (`Date, Campaign, CustomerType, Region, Device`): `0`
- **Negative metric values:** `0`

## Funnel & Business Logic Checks
| Check | Violations |
| --- | ---: |
| Clicks > Impressions | 0 |
| Leads > Clicks | 0 |
| QualifiedLeads > Leads | 0 |
| Orders > QualifiedLeads | 0 |
| Spend == 0 & Revenue > 0 | 0 |

## Dimension Cardinality
- **Channel** (4): Email Marketing, Facebook Ads, Google Ads, TikTok Ads
- **Campaign** (8): EM_Reactivation, EM_Welcome_Flow, FB_Prospecting_Lookalike, FB_Remarketing_Cart, GG_Search_Brand, GG_Search_NonBrand, TT_Spark_Conversion, TT_Video_Awareness
- **FunnelStage** (5): Acquisition, Awareness, Conversion, Remarketing, Retention
- **CustomerType** (2): New, Returning
- **Region** (4): Can Tho, Da Nang, HCM, HN
- **Device** (2): Desktop, Mobile

## Channel Performance Snapshot (Bronze)
| Channel | Spend (VND) | Revenue (VND) | Orders | ROAS | CPA (VND) | Lead-to-Order (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Email Marketing | 213,462,200 | 6,422,295,000 | 8,292 | 30.09x | 25,743 | 20.17% |
| Google Ads | 681,089,300 | 7,076,352,000 | 8,969 | 10.39x | 75,938 | 22.43% |
| Facebook Ads | 449,918,300 | 3,003,738,000 | 4,279 | 6.68x | 105,146 | 13.87% |
| TikTok Ads | 522,308,000 | 672,068,000 | 1,134 | 1.29x | 460,589 | 4.62% |