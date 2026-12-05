# Tableau build spec (Solar portfolio DCF)

The extracts here are tidy CSVs ready for Tableau. **A finished workbook (.twbx) is not included**: build it in Tableau Desktop or Tableau Public from this spec. All data is simulated.

## Data sources (Connect > Text file)
| File | Grain | Use |
|---|---|---|
| `project_summary.csv` | project | NPV, IRR, P50/P90 yield, capex headroom, funded flag |
| `cashflows_long.csv` | project x year | cumulative cash flow curves |
| `tornado.csv` | driver | sensitivity |
| `mc_portfolio_npv.csv` | simulation draw | NPV distribution |
| `monthly_by_year.csv` | project x year x month | seasonality |
| `hourly_shape.csv` | project x hour | daily generation shape |

## Calculated fields
- `NPV ($M)`: `[npv50]/1000000`
- `Fails P90`: `[npv90]<0`
- `Tight capex`: `[breakeven_capex_overrun]<0.10`
- `Negative draw`: `[portfolio_npv]<0`; `P(NPV<0)` = `SUM(INT([Negative draw]))/COUNT([draw])`

## Worksheets
1. **Project NPV**: project on Rows, `NPV ($M)` bars; add `npv90` as a dot (dual axis); colour red where `Fails P90`.
2. **Cumulative cash flow**: year on Columns, `cumulative` on Rows, line per project, filter to funded projects.
3. **Tornado**: driver on Rows, `downside` and `upside` as overlapping bars, sorted by `swing`.
4. **NPV distribution**: bin `portfolio_npv` (bin size 5M) as a histogram; reference lines at P10/P50/P90.
5. **Capex headroom**: project on Columns, `breakeven_capex_overrun` bars, reference line at 0.10.

## Dashboard (1200 x 800)
Answer sentence from the README as title; KPI tiles (funded NPV, NPV at P90, P(NPV<0)); sheets 1 and 3 on top, 4 and 5 below, 2 on the right. Filter: funded flag.

Style: navy `#051C2C`, blue `#1F40E6`, red `#D1342F` for risk; action titles on every sheet.
