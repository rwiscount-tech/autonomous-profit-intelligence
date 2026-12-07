from sqlalchemy import Connection, text

from .contracts import EntityFilters, Period

PROBE_LIMIT = 800
NORMALIZED_REFERENCE = "regexp_replace(lower(reference), '[^a-z0-9]', '', 'g')"


def params(period: Period, entities: EntityFilters):
    return {
        "start": period.start, "end": period.end,
        "vendors": list(entities.vendors), "products": list(entities.products),
        "stores": list(entities.stores), "probe_limit": PROBE_LIMIT + 1,
    }


def select_rows(connection: Connection, sql, parameters):
    return connection.execute(text(sql), parameters).mappings().all()


PAIR_SQL = f"""
WITH service_pairs AS (
    SELECT a.invoice_id AS first, b.invoice_id AS second,
           CASE WHEN a.start_date < b.end_date AND b.start_date < a.end_date THEN 0 ELSE 2 END AS rank
    FROM enterprise.expense a JOIN enterprise.expense b
      ON (a.vendor_id, a.store_id, a.service_reference, a.expense_category_id) =
         (b.vendor_id, b.store_id, b.service_reference, b.expense_category_id)
     AND (a.start_date, a.invoice_id) < (b.start_date, b.invoice_id)
     AND (b.start_date <= a.start_date + 45 OR b.start_date < a.end_date)
    WHERE b.start_date >= :start AND b.start_date < :end
      AND (cardinality(CAST(:vendors AS uuid[])) = 0 OR b.vendor_id = ANY(:vendors))
      AND (cardinality(CAST(:stores AS uuid[])) = 0 OR b.store_id = ANY(:stores))
), invoice_refs AS MATERIALIZED (
    SELECT id, vendor_id, issued_on, total, {NORMALIZED_REFERENCE} AS normalized
    FROM enterprise.invoice
    WHERE issued_on >= CAST(:start AS date) - 62 AND issued_on < :end
      AND (cardinality(CAST(:vendors AS uuid[])) = 0 OR vendor_id = ANY(:vendors))
), reference_pairs AS (
    SELECT a.id AS first, b.id AS second,
           CASE WHEN a.normalized = b.normalized THEN 1 ELSE 3 END AS rank
    FROM invoice_refs a JOIN invoice_refs b
      ON a.vendor_id = b.vendor_id AND left(a.normalized, 6) = left(b.normalized, 6)
     AND (a.normalized = b.normalized OR (a.total = b.total AND length(a.normalized) >= 6))
     AND (a.issued_on, a.id) < (b.issued_on, b.id) AND b.issued_on <= a.issued_on + 62
    WHERE b.issued_on >= :start AND length(a.normalized) > 0
      AND (cardinality(CAST(:stores AS uuid[])) = 0 OR
           EXISTS (SELECT 1 FROM enterprise.expense e WHERE e.invoice_id=b.id AND e.store_id=ANY(:stores)))
), order_pairs AS (
    SELECT a.id AS first, b.id AS second, 0 AS rank
    FROM enterprise.invoice_line al JOIN enterprise.invoice_line bl
      ON al.purchase_line_id=bl.purchase_line_id AND al.invoice_id < bl.invoice_id
    JOIN enterprise.invoice a ON a.id=al.invoice_id
    JOIN enterprise.invoice b ON b.id=bl.invoice_id AND b.vendor_id=a.vendor_id
    WHERE greatest(a.issued_on,b.issued_on)>=:start AND greatest(a.issued_on,b.issued_on)<:end
      AND (cardinality(CAST(:vendors AS uuid[]))=0 OR a.vendor_id=ANY(:vendors))
      AND cardinality(CAST(:stores AS uuid[]))=0
)
SELECT least(first,second) AS first, greatest(first,second) AS second, min(rank) AS rank
FROM (SELECT * FROM service_pairs UNION ALL SELECT * FROM reference_pairs UNION ALL SELECT * FROM order_pairs) pairs
GROUP BY least(first,second), greatest(first,second)
ORDER BY rank, first, second LIMIT :probe_limit
"""

PAYMENT_SIGNALS_SQL = """
WITH credit AS (
 SELECT invoice_id, sum(amount) AS adjustment FROM enterprise.adjustment
 WHERE posted_on < :end GROUP BY invoice_id
), paid AS (
 SELECT a.invoice_id, sum(a.amount) AS paid, count(*) AS allocations
 FROM enterprise.allocation a JOIN enterprise.payment p ON p.id=a.payment_id
 WHERE p.paid_on < :end GROUP BY a.invoice_id HAVING max(p.paid_on) >= :start
), billed AS (
 SELECT invoice_id, sum(quantity*unit_price) AS gross
 FROM enterprise.invoice_line GROUP BY invoice_id
)
SELECT i.id FROM paid JOIN enterprise.invoice i ON i.id=paid.invoice_id
JOIN billed ON billed.invoice_id=i.id LEFT JOIN credit ON credit.invoice_id=i.id
WHERE i.issued_on < :end AND (paid.paid > billed.gross+coalesce(credit.adjustment,0) OR paid.allocations > 1)
  AND (cardinality(CAST(:vendors AS uuid[])) = 0 OR i.vendor_id=ANY(:vendors))
  AND (cardinality(CAST(:stores AS uuid[])) = 0 OR
       EXISTS (SELECT 1 FROM enterprise.expense e WHERE e.invoice_id=i.id AND e.store_id=ANY(:stores)))
ORDER BY paid.paid-(billed.gross+coalesce(credit.adjustment,0)) DESC, i.id
LIMIT :probe_limit
"""

INVOICES_SQL = f"""
SELECT i.id, i.vendor_id, i.issued_on, i.start_date, i.end_date, i.reference,
       {NORMALIZED_REFERENCE} AS normalized, i.total AS booked_total,
       e.id AS expense_id, e.store_id, e.service_reference, e.expense_category_id,
       e.start_date AS service_start, e.end_date AS service_end, e.amount AS service_amount,
       coalesce(l.lines, '{{}}') AS line_ids, coalesce(l.orders, '{{}}') AS order_ids,
       coalesce(l.purchase_lines, '{{}}') AS purchase_line_ids, coalesce(l.fully_ordered,false) AS fully_ordered,
       coalesce(l.line_signature,'') AS line_signature, coalesce(l.gross,0) AS gross,
       coalesce(l.line_count,0) AS line_count,
       coalesce(a.credits,0) AS credits, coalesce(a.adjustments,'[]'::jsonb) AS adjustments,
       coalesce(p.paid,0) AS paid, coalesce(p.allocations,'[]'::jsonb) AS allocations,
       coalesce(p.valid_payment,true) AS valid_payment
FROM enterprise.invoice i
LEFT JOIN enterprise.expense e ON e.invoice_id=i.id
LEFT JOIN LATERAL (
    SELECT sum(il.quantity*il.unit_price) AS gross, count(*) AS line_count,
           array_agg(il.id ORDER BY il.id) AS lines,
           array_agg(DISTINCT pl.purchase_order_id) FILTER (WHERE pl.purchase_order_id IS NOT NULL) AS orders,
           array_agg(DISTINCT pl.id) FILTER (WHERE pl.id IS NOT NULL) AS purchase_lines,
           bool_and(pl.id IS NOT NULL AND il.quantity=pl.quantity) AS fully_ordered,
           string_agg(concat_ws('/', t.product_id, il.quantity, il.unit_price), ','
                      ORDER BY t.product_id, il.quantity, il.unit_price) AS line_signature
    FROM enterprise.invoice_line il
    LEFT JOIN enterprise.purchase_line pl ON pl.id=il.purchase_line_id
    LEFT JOIN enterprise.term t ON t.id=pl.term_id
    WHERE il.invoice_id=i.id
) l ON true
LEFT JOIN LATERAL (
    SELECT -sum(amount) AS credits,
           jsonb_agg(jsonb_build_object('id',id,'posted_on',posted_on,'amount',amount::text,'reason',reason)
                     ORDER BY posted_on,id) AS adjustments
    FROM enterprise.adjustment WHERE invoice_id=i.id AND posted_on < :end
) a ON true
LEFT JOIN LATERAL (
    SELECT sum(al.amount) AS paid,
           bool_and(p.vendor_id=i.vendor_id AND p.paid_on>=i.issued_on AND
                    (SELECT sum(link.amount) FROM enterprise.allocation link WHERE link.payment_id=p.id) <= p.amount)
                    AS valid_payment,
           jsonb_agg(jsonb_build_object('id',al.id,'payment_id',p.id,'paid_on',p.paid_on,'amount',al.amount::text)
                     ORDER BY p.paid_on,al.id) AS allocations
    FROM enterprise.allocation al JOIN enterprise.payment p ON p.id=al.payment_id
    WHERE al.invoice_id=i.id AND p.paid_on < :end
) p ON true
WHERE i.id=ANY(:ids)
"""


def invoice_states(connection, ids, period):
    if not ids:
        return {}
    return {row["id"]: row for row in select_rows(connection, INVOICES_SQL, {"ids": list(ids), "end": period.end})}


PROCUREMENT_SOURCE_SQL = """
SELECT i.id AS invoice_id, il.id AS line_id, il.quantity, il.unit_price AS billed_unit_price,
       po.id AS order_id, po.ordered_on, po.vendor_id, pl.id AS order_line_id,
       pl.quantity AS ordered_quantity, pl.unit_price AS order_rate, pl.exception_id,
       source.product_id, product.vendor_id AS product_vendor_id, i.vendor_id AS invoice_vendor_id,
       matches.count AS term_count, t.id AS term_id, t.start_date AS term_start, t.end_date AS term_end,
       t.contract_id, c.start_date AS contract_start, c.end_date AS contract_end,
       t.unit_price, t.volume_threshold, t.volume_price, previous.unit_price AS prior_unit_price,
       x.term_id AS exception_term_id, x.approval_reference,
       x.start_date AS exception_start, x.end_date AS exception_end, x.unit_price AS exception_rate,
       used.count AS invoice_line_uses,
       CASE WHEN matches.count <> 1 OR used.count <> 1 OR po.vendor_id <> i.vendor_id
                 OR po.vendor_id <> product.vendor_id OR il.quantity <> pl.quantity
                 OR (pl.exception_id IS NOT NULL AND
                    (x.term_id <> t.id OR po.ordered_on < x.start_date OR po.ordered_on >= x.end_date))
                 OR il.unit_price > coalesce(x.unit_price,
                      CASE WHEN pl.quantity >= t.volume_threshold THEN t.volume_price ELSE t.unit_price END)
            THEN 0 ELSE 1 END AS priority
FROM enterprise.invoice i
JOIN enterprise.invoice_line il ON il.invoice_id=i.id
JOIN enterprise.purchase_line pl ON pl.id=il.purchase_line_id
JOIN enterprise.purchase_order po ON po.id=pl.purchase_order_id
JOIN enterprise.term source ON source.id=pl.term_id
JOIN enterprise.product product ON product.id=source.product_id
LEFT JOIN LATERAL (
  SELECT count(*) AS count, (array_agg(a.id ORDER BY a.start_date DESC,a.id))[1] AS id
  FROM enterprise.term a JOIN enterprise.contract b ON b.id=a.contract_id
  WHERE b.vendor_id=po.vendor_id AND a.product_id=source.product_id
    AND po.ordered_on>=greatest(a.start_date,b.start_date) AND po.ordered_on<least(a.end_date,b.end_date)
) matches ON true
LEFT JOIN enterprise.term t ON t.id=matches.id
LEFT JOIN enterprise.contract c ON c.id=t.contract_id
LEFT JOIN enterprise.authorized_exception x ON x.id=pl.exception_id
LEFT JOIN LATERAL (
 SELECT hist.unit_price FROM enterprise.term hist
 WHERE hist.contract_id=t.contract_id AND hist.product_id=t.product_id AND hist.end_date<=t.start_date
 ORDER BY hist.end_date DESC,hist.id LIMIT 1
) previous ON true
LEFT JOIN LATERAL (
 SELECT count(*) AS count FROM enterprise.invoice_line other
 WHERE other.purchase_line_id=pl.id AND other.invoice_id IN (
     SELECT id FROM enterprise.invoice WHERE issued_on < :end
 )
) used ON true
WHERE i.issued_on >= :start AND i.issued_on < :end
  AND (cardinality(CAST(:vendors AS uuid[]))=0 OR po.vendor_id=ANY(:vendors))
  AND (cardinality(CAST(:products AS uuid[]))=0 OR source.product_id=ANY(:products))
"""

PROCUREMENT_SQL = PROCUREMENT_SOURCE_SQL + """
  AND (matches.count <> 1 OR po.vendor_id <> i.vendor_id OR po.vendor_id <> product.vendor_id
       OR used.count <> 1 OR il.quantity <> pl.quantity OR x.id IS NOT NULL
       OR il.unit_price <> CASE WHEN pl.quantity >= t.volume_threshold THEN t.volume_price ELSE t.unit_price END
       OR abs(pl.quantity-t.volume_threshold) <= greatest(1,t.volume_threshold/20)
       OR (previous.unit_price IS DISTINCT FROM t.unit_price AND previous.unit_price IS NOT NULL
           AND po.ordered_on > t.start_date))
ORDER BY priority, i.id, il.id LIMIT :probe_limit
"""

MARGIN_SQL = """
WITH shipment AS MATERIALIZED (
    SELECT s.id AS sale_id, s.product_id, s.store_id, st.region,
           date_trunc('month',s.sold_on)::date AS month, f.service_level,
           f.cost / s.quantity AS unit_cost
    FROM enterprise.fulfillment f JOIN enterprise.sale s ON s.id=f.sale_id
    JOIN enterprise.store st ON st.id=s.store_id
    WHERE s.sold_on>=:start AND s.sold_on<:end
), peers AS (
    SELECT product_id, region, month, service_level, count(*) AS peer_count,
           (percentile_disc(0.5) WITHIN GROUP (ORDER BY unit_cost)) AS median,
           (percentile_disc(0.25) WITHIN GROUP (ORDER BY unit_cost)) AS q1,
           (percentile_disc(0.75) WITHIN GROUP (ORDER BY unit_cost)) AS q3
    FROM shipment GROUP BY product_id,region,month,service_level HAVING count(*)>=8
)
SELECT s.id, s.product_id,s.store_id,s.sold_on,s.quantity,s.gross,s.discount,s.stacked_discount,
       s.recognized_cogs,s.promotion_id, p.vendor_id,
       promo.start_date AS promo_start,promo.end_date AS promo_end,promo.product_id AS promo_product_id,
       promo.authorized_unit_discount,promo.stacking_allowed,promo.approval_reference,
       f.id AS fulfillment_id,f.service_level,f.cost,f.approved_cost,
       r.id AS refund_id,r.returned_on,r.amount AS refund,r.recovered_cogs,
       peers.peer_count, peers.median, peers.q1, peers.q3,
       CASE WHEN (s.discount>coalesce(s.quantity*promo.authorized_unit_discount,0)
         OR (s.stacked_discount>0 AND NOT coalesce(promo.stacking_allowed,false))
         OR f.cost>f.approved_cost) THEN 0
         WHEN (s.gross-s.discount-s.recognized_cogs-coalesce(f.cost,0) < 0
               OR s.stacked_discount>0 OR f.service_level<>'standard') THEN 1 ELSE 2 END AS priority
FROM enterprise.sale s JOIN enterprise.product p ON p.id=s.product_id
LEFT JOIN enterprise.promotion promo ON promo.id=s.promotion_id
LEFT JOIN enterprise.fulfillment f ON f.sale_id=s.id
LEFT JOIN enterprise.refund r ON r.sale_id=s.id AND r.returned_on<:end
LEFT JOIN shipment ON shipment.sale_id=s.id
LEFT JOIN peers ON (peers.product_id,peers.region,peers.month,peers.service_level)=
                   (shipment.product_id,shipment.region,shipment.month,shipment.service_level)
WHERE s.sold_on>=:start AND s.sold_on<:end
  AND (cardinality(CAST(:vendors AS uuid[]))=0 OR p.vendor_id=ANY(:vendors))
  AND (cardinality(CAST(:products AS uuid[]))=0 OR s.product_id=ANY(:products))
  AND (cardinality(CAST(:stores AS uuid[]))=0 OR s.store_id=ANY(:stores))
  AND (s.discount>coalesce(s.quantity*promo.authorized_unit_discount,0)
       OR s.stacked_discount>0 OR f.cost>f.approved_cost
       OR (s.promotion_id IS NOT NULL AND s.gross-s.discount-s.recognized_cogs-coalesce(f.cost,0)<0)
       OR f.service_level<>'standard'
       OR shipment.unit_cost>peers.q3+3*(peers.q3-peers.q1))
ORDER BY priority, s.sold_on, s.id LIMIT :probe_limit
"""
