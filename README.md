# Which solar projects deserve capital? A DCF over 1 million simulated generation hours

> **Simulated data:** all figures in this project are generated for demonstration and clearly do not describe a real organization.

## The answer
**With a $1.6B budget, fund 7 of 12 projects (P04, P08, P03, P12, P01, P02, P10): $185M of NPV for $1,597M of capex, at a weighted IRR of 9.2% versus a 7.5% hurdle.** The portfolio holds up under stress: NPV is $132M at P90 yield and the chance of negative NPV is 12%.

## What we found
1. **Every project clears the hurdle at median (P50) yield, but one does not survive a P90 year.** 1 of 12 projects (P07) has negative NPV at P90 yield.
2. **The budget, not the economics, is the constraint.** All 12 projects need $2,379M; the NPV-maximising set within $1.6B leaves out P09, P06, P05, P11, P07 ($49M of P50 NPV deferred).
3. **Price moves value most, and it is the one lever management can negotiate.** In the selected portfolio, a 10% change in PPA price moves NPV by about $138M, versus about $92M for capex. Yield moves NPV as much per percent, but the 10-year weather record varies by only about 3-5% a year.
4. **Headroom is thin on some projects.** 2 of 12 projects have under 10% capex headroom before NPV reaches zero; the median project has 16%.
5. **Risk is skewed to the downside.** Monte Carlo on yield, capex overrun, O&M and discount rate gives a portfolio NPV of $-10M (P10) to $225M (P90) around a $108M median.

## What we recommend
- Approve P04, P08, P03, P12, P01, P02, P10; hold P09, P06, P05, P11, P07 until capital or PPA pricing improves.
- Fix capex with fixed-price EPC contracts on the thinnest-headroom projects.
- Negotiate PPA price floors and escalators before financial close: price is the biggest lever.
- Re-run `analysis.py` whenever quotes, PPA terms or yield studies change; the Excel model recalculates from its blue input cells.

> **Data note:** All data and assumptions are simulated or illustrative (capex, PPA prices, yields). The conclusions show how the method works, not what any real project is worth.

## How we got there

> **[Open the live dashboard](https://devk-stack.github.io/Solar-portfolio-DCF/dashboard.html)** · [Excel models](excel/) · [Tableau-ready extracts](tableau/) · [Charts](charts/)

![Key chart](charts/01_project_npv.png)
1. Simulate 1.05M hourly generation rows (12 sites x 10 weather years) and aggregate them in DuckDB SQL to P50/P90 annual yield (`queries.sql`).
2. Build a 30-year project DCF per site: PPA revenue with escalator and degradation, O&M, 5-year MACRS depreciation, 30% ITC, 21% tax, 7.5% WACC (`model.py`).
3. Choose the project set that maximises NPV within the capital budget (exhaustive search over 4,095 combinations).
4. Stress the selected portfolio with a 10,000-run Monte Carlo and a one-at-a-time tornado.
5. The same DCF is rebuilt as a live-formula Excel model; its NPVs and IRRs were checked against the Python model after recalculation.

**Simplifications:** taxes and ITC are used immediately (tax-equity-style), no merchant tail or terminal value, no financing structure, flat capex per project.

**Tableau:** `tableau/` holds extracts and `TABLEAU_BUILD_SPEC.md`; the workbook itself is not included.

**Data:** Simulated hourly generation (12 sites x 10 weather years, generate_data.py, seed 7) and illustrative project-finance assumptions

## What is in this folder
| File | Purpose |
|---|---|
| `generate_data.py` | Builds 1.05M simulated hourly generation rows (seeded) |
| `queries.sql` | Five DuckDB SQL queries (yield P50/P90, monthly shape) |
| `model.py` | 30-year project-finance DCF (NPV, IRR) |
| `analysis.py` | Pipeline: SQL -> DCF -> budget choice -> Monte Carlo -> outputs |
| `dashboard.html` | Interactive dashboard |
| `charts/` | Four consulting-style charts |
| `excel/` | Live-formula DCF model + native PivotTables |
| `tableau/` | Tableau-ready extracts + build spec |
| `data/` | Project summary, tornado, yield tables |

## Reproduce
```bash
pip install pandas numpy duckdb matplotlib plotly xlsxwriter
python generate_data.py
python analysis.py
```
