# Profile: refunds

rows=872
columns: refund_id(str) order_id(str) refund_amount(float64) refund_ts(datetime64[us, America/Chicago])
grain hypothesis: one row per refund_id  -> duplicates on refund_id: 42
date coverage: 2024-01-07 15:23:41-06:00 .. 2026-07-08 01:42:43-05:00
null rates: refund_id=0.0%  order_id=0.0%  refund_amount=0.0%  refund_ts=0.0%
