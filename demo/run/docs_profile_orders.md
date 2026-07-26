# Profile: orders

rows=6180
columns: order_id(str) customer_id(int64) product_id(str) order_ts(datetime64[us, America/Chicago]) region_id(str) amount(float64)
grain hypothesis: one row per order_id  -> duplicates on order_id: 180
date coverage: 2023-12-31 18:01:08-06:00 .. 2026-06-30 13:51:48-05:00
null rates: order_id=0.0%  customer_id=0.0%  product_id=0.0%  order_ts=0.0%  region_id=0.0%  amount=0.0%
top region_id: R04=17% R05=17% R02=17% R06=16% R01=16% R03=16% R99=1%
