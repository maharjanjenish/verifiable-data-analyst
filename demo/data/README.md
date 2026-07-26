# demo/data — data dictionary

Flat-file export from the retail order system. Five CSVs, described below.
No further documentation is provided beyond column meaning — profile each
file yourself before trusting it.

## orders.csv

| column | type | description |
|---|---|---|
| order_id | string | Order identifier. |
| customer_id | integer | Customer who placed the order. |
| product_id | string | Product ordered. Foreign key into `products.csv`. |
| order_ts | string (ISO 8601 timestamp) | Time the order was placed. May carry a UTC offset. |
| region_id | string | Region the order was billed/shipped to. Foreign key into a region table. |
| amount | float | Gross order amount, in USD, before any refunds. |

## refunds.csv

| column | type | description |
|---|---|---|
| refund_id | string | Refund identifier. |
| order_id | string | Order this refund applies to. Foreign key into `orders.csv`. |
| refund_amount | float | Amount refunded, in USD. Partial or full refund of the order `amount`. |
| refund_ts | string (ISO 8601 timestamp, UTC) | Time the refund was issued. |

## products.csv

| column | type | description |
|---|---|---|
| product_id | string | Product identifier. |
| product_name | string | Display name. |
| category | string | Merchandising category. |

## regions_v1.csv / regions_v2.csv

| column | type | description |
|---|---|---|
| region_id | string | Region identifier. |
| region_name | string | Display name for the region. |

Two versions of the region lookup exist in the source system export,
`regions_v1.csv` and `regions_v2.csv`. Confirm with the data owner which one
is current before using either for reporting.
