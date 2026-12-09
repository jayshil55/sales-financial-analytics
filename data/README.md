# Dataset Directory & Acquisition Guide

## Overview
This directory stores raw and processed retail sales data for the **Sales & Financial Analytics Dashboard**.

- **Preferred Dataset:** Tableau Sample Superstore (educational/sample retail transaction data)
- **Reference Sources:**
  - Tableau Public Sample Data: https://public.tableau.com/app/learn/sample-data
  - Kaggle Superstore Dataset Final: https://www.kaggle.com/datasets/vivek468/superstore-dataset-final

## Redistribution Policy
Raw source records (`data/raw/`) and derived record-level datasets (`data/processed/cleaned_sales.csv`) as well as the generated SQLite database (`database/sales.db`) are excluded from version control via `.gitignore` to respect third-party dataset licensing and avoid committing large binary or derived data files.

## Acquisition Instructions
1. **Automated Acquisition (Default):**
   Run the ETL pipeline from the repository root:
   ```bash
   python run_pipeline.py
   ```
   The pipeline will acquire the public Superstore dataset (or use a local file if already present in `data/raw/`), validate and clean it, and write `data/processed/cleaned_sales.csv`.

2. **Manual / Custom CSV Input:**
   Download the Superstore CSV/Excel dataset from one of the reference sources above, save it locally (e.g., `data/raw/superstore.csv`), and run:
   ```bash
   python run_pipeline.py --input data/raw/superstore.csv
   ```

## Expected Core Schema
| Column | Expected Type | Description |
| --- | --- | --- |
| `Order ID` | String | Unique order identifier |
| `Order Date` | Date | Date the order was placed |
| `Ship Date` | Date | Date the order was shipped |
| `Customer ID` | String | Unique customer identifier |
| `Segment` | String | Customer segment (e.g., Consumer, Corporate, Home Office) |
| `Region` | String | Geographic sales region |
| `State` | String | US State |
| `Category` | String | Top-level product category |
| `Sub-Category` | String | Product sub-category |
| `Product Name` | String | Name of the product |
| `Sales` | Float | Order line revenue (USD) |
| `Quantity` | Integer | Units sold |
| `Discount` | Float | Discount rate applied (0.0 to 1.0) |
| `Profit` | Float | Order line profit/loss (USD) |

*Note: Actual observed schema, row count, date range, and data quality metrics are recorded after pipeline execution in `reports/data_quality_report.json` and `docs/validation_report.md`.*
