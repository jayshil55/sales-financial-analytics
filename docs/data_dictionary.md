# Data Dictionary

## 1. Source Dataset
- **Dataset:** Tableau Sample Superstore (educational/sample retail dataset)
- **Grain:** One row per order line item (product within an order).
- **Currency:** USD ($)

*Note: This dictionary documents the expected core schema and standard derived fields. Exact observed column names and types from the executed dataset are verified in `docs/validation_report.md` and `reports/data_quality_report.json`.*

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

## 3. Derived Fields (Generated During ETL)
| Derived Field | Data Type | Formula / Logic | Purpose |
| --- | --- | --- | --- |
| `Order Year` / `order_year` | Integer | Year extracted from `Order Date` | Annual trend and YoY growth analysis |
| `Order Month` / `order_month` | Integer / String | Month (or `YYYY-MM`) extracted from `Order Date` | Monthly seasonality and revenue trend |
| `Order Quarter` / `order_quarter` | String | Calendar quarter (`YYYY-Q1`..`Q4`) | Quarterly executive reporting |
| `Shipping Days` / `shipping_days` | Integer | `(Ship Date - Order Date).days` | Fulfillment speed and logistics analysis |
| `Profit Margin` / `profit_margin` | Float | `Profit / Sales` (0 when `Sales == 0`) | Line-level profitability ratio |
| `Discounted Flag` / `has_discount` | Boolean / Integer | `Discount > 0` | Discount impact analysis |
