# Data Dictionary

## 1. Source Dataset
- **Dataset:** Tableau Sample Superstore (`sample_superstore.xls`, sheet `Orders`)
- **Observed Shape:** `10,194` raw rows × `21` columns → `10,194` cleaned rows × `29` columns (`data/processed/cleaned_sales.csv`)
- **Observed Date Range:** `2023-01-03` to `2026-12-30` (educational sample data; includes 277 synthetic rows after `2026-12-09`)
- **Grain:** One row per order line item (`5,111` distinct orders, `804` unique customers, `1,852` products).
- **Currency:** USD ($)

*Note: Raw columns like `Country/Region` and `State/Province` are normalized to `country` and `state` in `snake_case` during cleaning.*

## 2. Core Source Columns

| Column Name | Data Type | Meaning | Validation Rules |
| --- | --- | --- | --- |
| `Order ID` | String | Unique identifier for a customer order | Non-null, non-empty string |
| `Order Date` | Date | Date when the order was placed | Valid date; `Order Date <= Ship Date` |
| `Ship Date` | Date | Date when the order was shipped | Valid date; `Ship Date >= Order Date` |
| `Ship Mode` | String | Shipping tier (e.g., Standard Class, Second Class, First Class, Same Day) | Non-null categorical string (when present) |
| `Customer ID` | String | Unique identifier for the customer | Non-null, non-empty string |
| `Customer Name` | String | Customer full name (sample/fictional) | Optional string (when present) |
| `Segment` | String | Market segment (`Consumer`, `Corporate`, `Home Office`) | Non-null categorical string |
| `Country` | String | Country of order destination | Non-null string (when present) |
| `City` | String | City of order destination | Non-null string (when present) |
| `State` | String | US State of order destination | Non-null string |
| `Postal Code` | String | Postal/ZIP code | String (zero-padded if applicable) |
| `Region` | String | US sales region (`West`, `East`, `Central`, `South`) | Non-null categorical string |
| `Product ID` | String | Unique product identifier | Non-null string (when present) |
| `Category` | String | Top-level product category (`Technology`, `Furniture`, `Office Supplies`) | Non-null categorical string |
| `Sub-Category` | String | Detailed product sub-category (e.g., `Phones`, `Chairs`, `Binders`) | Non-null categorical string |
| `Product Name` | String | Descriptive product name | Non-null string |
| `Sales` | Float | Gross line-item revenue in USD | Numeric, `Sales >= 0` |
| `Quantity` | Integer | Number of units sold on the order line | Integer, `Quantity > 0` |
| `Discount` | Float | Fractional discount applied (e.g., `0.20` = 20%) | Numeric, `0.0 <= Discount <= 1.0` |
| `Profit` | Float | Net line-item profit or loss in USD | Numeric (may be negative for loss-making lines) |

## 3. Derived Fields (8 Columns Generated During ETL)
| Derived Field | Data Type | Formula / Logic | Purpose |
| --- | --- | --- | --- |
| `order_year` | Int64 | Year extracted from `order_date` | Annual trend and YoY growth analysis |
| `order_month` | Int64 | Month number (1–12) extracted from `order_date` | Monthly seasonality analysis |
| `year_month` | string | `YYYY-MM` formatted from `order_date` | Chronological monthly time-series |
| `order_quarter` | string | Calendar quarter (`YYYY-Q1`..`Q4`) | Quarterly executive reporting |
| `shipping_days` | Int64 | `(ship_date - order_date).days` | Fulfillment speed and logistics analysis |
| `profit_margin` | float64 | `(profit / sales) * 100` (`NaN` when `sales == 0`) | Line-level profitability in percentage points |
| `loss_flag` | int64 | `1` if `profit < 0` else `0` | Loss-making line item identification |
| `discount_band` | string | `0% (No Discount)`, `1-20%`, `21-40%`, `41-60%`, `61%+`, or `Unknown` | Discount impact analysis |
