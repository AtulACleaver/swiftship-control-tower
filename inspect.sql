.headers on
.mode column
SELECT order_id, tier, carrier, promised_at, rate_cents FROM orders WHERE order_id='ORD-1042';
SELECT event_id, status, occurred_at FROM events WHERE order_id='ORD-1042' ORDER BY occurred_at;
SELECT invoice_id, amount_cents, amount_cents-rate_cents AS difference_cents
FROM invoices JOIN orders USING(order_id) WHERE order_id='ORD-1042';
SELECT source, reason FROM quarantine;
