from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from .contracts import Category, Classification, Contribution, Period, Status
from .data import MARGIN_SQL, PROBE_LIMIT, params, select_rows
from .evidence import finding, reference
from .finance import ZERO, exposure, money


def contribution(units, gross, discounts, refunds, gross_cogs, recovered_cogs, fulfillment):
    net = gross - discounts - refunds
    cogs = gross_cogs - recovered_cogs
    profit = net - cogs - fulfillment
    return Contribution(
        units=units, gross=gross, discounts=discounts, refunds=refunds, net_sales=net, gross_cogs=gross_cogs,
        recovered_cogs=recovered_cogs, recognized_cogs=cogs, fulfillment=fulfillment,
        contribution_profit=profit, margin_pct=money(profit * 100 / net) if net > ZERO else None,
    )


def promotion_policy(row):
    if not row["promotion_id"] or row["promo_product_id"] != row["product_id"] or not (
        row["promo_start"] <= row["sold_on"] < row["promo_end"] and row["approval_reference"]
    ):
        return None
    cap = row["authorized_unit_discount"] * row["quantity"]
    stack = ZERO if row["stacking_allowed"] else row["stacked_discount"]
    return max(ZERO, row["discount"] - cap, stack), cap, stack


def fulfillment_policy(row):
    if row["fulfillment_id"] is None or not row["service_level"]:
        return None
    return max(ZERO, row["cost"] - row["approved_cost"])


def analyze_margin_row(row, threshold):
    if row["discount"] or row["promotion_id"]:
        result = promotion_policy(row)
        if result is None:
            if row["discount"] > ZERO and row["discount"] >= threshold:
                yield "promotion_discount", Status.INSUFFICIENT, "promotion_authorization_missing", row["discount"], ZERO, ZERO
        else:
            variance, cap, stack = result
            if variance > ZERO and variance >= threshold:
                yield "promotion_discount", Status.SUPPORTED, "discount_stacking" if stack else "discount_above_cap", row["discount"], row["discount"] - variance, variance
            elif variance == ZERO:
                profit = contribution(
                    row["quantity"], row["gross"], row["discount"], row["refund"] or ZERO,
                    row["recognized_cogs"], row["recovered_cogs"] or ZERO, row["cost"] or ZERO,
                ).contribution_profit
                if profit < ZERO or row["stacked_discount"]:
                    yield ("promotion_discount", Status.LEGITIMATE, "authorized_promotion",
                           row["discount"], cap, ZERO)
    variance = fulfillment_policy(row)
    if variance is None:
        return
    if variance > ZERO and variance >= threshold:
        yield "fulfillment_cost", Status.SUPPORTED, "fulfillment_above_authorization", row["cost"], row["approved_cost"], variance
    elif variance == ZERO and row["service_level"] != "standard":
        yield "fulfillment_cost", Status.LEGITIMATE, "approved_service_cost", row["cost"], row["approved_cost"], ZERO
    elif variance == ZERO and row["peer_count"] is not None:
        fence = row["q3"] + 3 * (row["q3"] - row["q1"])
        if row["cost"] / row["quantity"] > fence and row["cost"] - fence * row["quantity"] >= threshold:
            yield "fulfillment_peer_variance", Status.INSUFFICIENT, "peer_variance_within_approval", row["cost"], fence * row["quantity"], ZERO


def sale_evidence(row, subtype, legitimate):
    day = row["sold_on"]
    period = Period(start=day, end=day + timedelta(days=1))
    sale_result = contribution(
        row["quantity"], row["gross"], row["discount"], row["refund"] or ZERO,
        row["recognized_cogs"], row["recovered_cogs"] or ZERO, row["cost"] or ZERO,
    )
    output = [reference("sale", row["id"], period, "Booked unit and contribution inputs", subtype, {
        "product_id": row["product_id"], "store_id": row["store_id"], "quantity": row["quantity"],
        "gross": row["gross"], "discount": row["discount"], "stacked_discount": row["stacked_discount"],
        "gross_cogs": row["recognized_cogs"], "fulfillment_cost": row["cost"],
        "cohort_contribution_as_of_cutoff": sale_result.contribution_profit,
    }, contradicts=legitimate)]
    if row["promotion_id"]:
        output.append(reference("promotion", row["promotion_id"], Period(start=row["promo_start"], end=row["promo_end"]),
                                "Approval window, cap, and stacking", subtype, {
                                    "authorized_unit_discount": row["authorized_unit_discount"],
                                    "stacking_allowed": row["stacking_allowed"], "approval_reference": row["approval_reference"],
                                }, contradicts=legitimate))
    if row["fulfillment_id"]:
        output.append(reference("fulfillment", row["fulfillment_id"], period, "Posted charge and service authorization",
                                subtype, {
                                    "actual_cost": row["cost"], "approved_cost": row["approved_cost"],
                                    "service_level": row["service_level"], "peer_count": row["peer_count"],
                                    "peer_median_unit_cost": row["median"], "peer_q1": row["q1"], "peer_q3": row["q3"],
                                }, contradicts=legitimate))
    if row["refund_id"]:
        returned = Period(start=row["returned_on"], end=row["returned_on"] + timedelta(days=1))
        output.append(reference("refund", row["refund_id"], returned, "Refund and recovered inventory cost",
                                subtype, {"refunded": row["refund"], "recovered_cogs": row["recovered_cogs"]}))
    return output


REASONS = {
    "discount_stacking": "Booked stacking violates the recorded promotional authorization.",
    "discount_above_cap": "Booked discounts exceed the applicable promotion cap.",
    "authorized_promotion": "The posted discount is within recorded approval, including applicable stacking.",
    "promotion_authorization_missing": "An applicable approval is required to assess the booked discount.",
    "fulfillment_above_authorization": "Booked fulfillment cost exceeds the approved amount.",
    "approved_service_cost": "The service level and posted charge have a recorded approval.",
    "peer_variance_within_approval": "Per-unit cost exceeds a peer fence but stays inside the recorded approval.",
}


def margin_findings(rows, scope):
    grouped = defaultdict(list)
    for row in rows:
        for signal in analyze_margin_row(row, scope.materiality):
            subtype, status, code, *_ = signal
            business_key = (
                (row["promotion_id"] or row["id"],) if subtype == "promotion_discount" else
                (row["product_id"], row["store_id"], row["service_level"])
            )
            grouped[(subtype, status, code, business_key)].append((row, signal))
    output = []
    for (subtype, status, code, _), group in grouped.items():
        batches = []
        for sale, signal in sorted(group, key=lambda item: (item[0]["sold_on"], item[0]["id"])):
            if (not batches or len(batches[-1]) == 25
                    or sale["sold_on"] - batches[-1][-1][0]["sold_on"] > timedelta(days=14)):
                batches.append([])
            batches[-1].append((sale, signal))
        for batch in batches:
            evidence = []
            ids = []
            entity_ids = set()
            observed = expected = excess = ZERO
            for sale, signal in batch:
                observed += signal[3]
                expected += signal[4]
                excess += signal[5]
                entity_ids.update((sale["product_id"], sale["store_id"], sale["vendor_id"]))
                ids.append(f"{'sale' if subtype == 'promotion_discount' else 'fulfillment'}:"
                           f"{sale['id'] if subtype == 'promotion_discount' else sale['fulfillment_id']}")
                evidence.extend(sale_evidence(sale, subtype, status == Status.LEGITIMATE))
            if len(evidence) > 16:
                questions = ("Additional affected record identifiers are listed in the exposure keys.",)
            else:
                questions = ()
            if status == Status.INSUFFICIENT:
                questions += ("Are approvals or operational service requirements missing from the available source records?",)
            period = Period(start=batch[0][0]["sold_on"], end=batch[-1][0]["sold_on"] + timedelta(days=1))
            output.append(finding(
                Category.MARGIN, subtype, status, period, entity_ids, observed, expected,
                scope.materiality, code, REASONS[code],
                "Compare booked values with applicable authorization; for approved delivery peer comparisons use Q3 + 3×IQR in product/region/service/month peers.",
                evidence, ids, (exposure(Classification.POLICY, excess, ids),) if excess else (),
                assumptions=("Policy variance uses observed units. It does not estimate demand response, cash recovery, or incremental contribution.",),
                questions=questions,
                next_steps=("Review the approval source and operational context before modeling an opportunity.",),
            ))
    return output


def detect_margin(connection, period, scope):
    rows = select_rows(connection, MARGIN_SQL, params(period, scope.entities))
    return margin_findings(rows[:PROBE_LIMIT], scope), len(rows) > PROBE_LIMIT
