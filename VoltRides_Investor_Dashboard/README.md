# VoltRides Investor Dashboard

A complete Streamlit investor model built from **VoltRides_Plant_Master_v4 – 10 July 2026.xlsx**. The application reads the workbook directly, extracts the mapped source cells, and uses those values as the baseline for operating capacity, unit economics, five-year financial forecasts, working capital, funding, ownership and investor returns.

## Run the dashboard

### Windows

1. Install Python 3.10 or later.
2. Extract the ZIP.
3. Double-click `run_dashboard.bat`.

### macOS / Linux

```bash
chmod +x run_dashboard.sh
./run_dashboard.sh
```

Manual command:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Dashboard modules

1. **Dashboard Controls** — all user-editable commercial, operational and financing assumptions.
2. **Operational Capacity** — station minutes, uptime, labour efficiency, shifts, staffing, bottlenecks and payroll scaling.
3. **Unit Economics** — X1/X7 BOM, yield loss, plant conversion cost, pricing and contribution.
4. **Five-Year Forecast** — units, revenue, materials, payroll, OPEX, EBITDA, EBIT, interest, tax, net profit and cash flow.
5. **Working Capital** — inventory, receivables, payables and cash-conversion cycle.
6. **Funding & Cap Table** — project CapEx, contingency, initial working capital, debt, equity and director contributions.
7. **Investor Returns** — IRR, ROI, MOIC, NPV, payback, dividends and terminal value.
8. **Actuals Data** — monthly production, purchasing, payroll, sales and cash comparison against plan.
9. **Investor Dashboard** — executive KPI cards, charts and automated investor commentary, including FX stress, break-even, capacity and return-hurdle checks.

## Excel source mapping

The app reads these core workbook cells:

| Model driver | Excel source |
|---|---|
| Annual build volume | `12. Costing Inputs!C7` |
| Saleable yield | `12. Costing Inputs!C8` |
| Design capacity | `12. Costing Inputs!C10` |
| WACC | `12. Costing Inputs!C15` |
| SG&A per bike | `12. Costing Inputs!C19` |
| Warranty per bike | `12. Costing Inputs!C20` |
| Manufacturer markup | `12. Costing Inputs!C21` |
| Dealer markup | `12. Costing Inputs!C22` |
| GST | `12. Costing Inputs!C23` |
| Inbound freight | `12. Costing Inputs!C29` |
| Competitor benchmark | `12. Costing Inputs!C33` |
| Target margin | `12. Costing Inputs!C34` |
| Project CapEx | `10. CapEx Summary!D14` |
| CapEx recovery years | `13. CapEx Recovery!C8` |
| Annual payroll | `7. Labour Cost!G60` |
| Annual OPEX | `14. Operating Cost (OPEX)!D20` |
| X1 BOM | `15. X1 BOM (Material)!F14/H14/J14` |
| X7 BOM | `15.1 X7- BOM (Material)!F14/H14/J14` |
| Sub-assembly times | `4. Sub-Assemblies!G6:G14` |
| Main-line times | `5. Main Assembly Line!G6:G11` |

The full mapping is visible inside **Dashboard Controls → Excel source-cell audit**.

## Calculation framework

### Saleable units

```text
Saleable units = Build units × Saleable yield
```

### Materials

```text
Material/build = Post-tax BOM USD × USD/PKR × (1 + inbound freight) × material inflation
Material/saleable = Material/build ÷ saleable yield
```

This corrects the original workbook issue where rejected units could leave material losses unrecovered.

### Operating capacity

Direct staffing scales from workbook station minutes:

```text
Required workers = CEILING(Build units × labour minutes per bike ÷ available annual minutes per worker)
Available minutes = shift minutes × working days × shifts × uptime × labour efficiency
```

The app separately displays:

- Equipment nameplate capacity
- Staffed operating capacity
- Build plan
- Bottleneck
- Required headcount and payroll

### Pricing modes

**Workbook cost-plus (investor adjusted)**

```text
Consumer retail = (Operating cost + capital recovery) × (1 + manufacturer markup)
                  × (1 + dealer markup) × (1 + GST)
```

**Market price**

The user enters consumer retail price; company net revenue is backed out after dealer markup and GST.

**Target EBITDA margin**

```text
Ex-factory price = Operating cost ÷ (1 − target EBITDA margin)
```

### Working capital

```text
Inventory = Annual material cost × inventory days ÷ 365
Receivables = Net company revenue × receivable days ÷ 365
Payables = Annual material cost × payable days ÷ 365
Net working capital = Inventory + Receivables − Payables
```

### Funding requirement

```text
Total funding = Project CapEx + CapEx contingency + Initial working capital + Pre-operating cost
Equity funding = Total funding − Debt funding
```

### Investor returns

The model calculates:

- Project and equity IRR
- Project and equity NPV
- ROI
- MOIC
- Payback period
- Dividend distributions
- Terminal enterprise value based on Year 5 EBITDA and an exit multiple

## New investor assumptions not contained in the workbook

These inputs are intentionally separated and editable:

- Product mix
- Five-year ramp pattern
- Uptime and labour efficiency
- Fixed/variable OPEX classification
- Inflation and FX devaluation
- Corporate tax
- Working-capital days
- Debt structure
- Dividend payout
- Exit EBITDA multiple
- Director ownership

## Actuals file

Use `data/actuals_template.csv` or download the template from the **Actuals Data** page. The dashboard compares entered actuals with the Year 1 plan on a pro-rata basis.

## Validation

Run:

```bash
python -m pytest tests -q
```

The tests verify that the workbook baseline is read correctly and that the integrated investor model completes successfully.
