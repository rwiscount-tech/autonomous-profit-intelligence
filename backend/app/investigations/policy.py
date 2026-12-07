from app.analytics.contracts import Category


def demo_plan(objective, categories):
    """Choose programmed financial probes from objective words, then inspect their evidence."""
    words = objective.lower()
    if any(word in words for word in ("contribution", "margin", "profitability", "deterior")):
        pattern = ("margin", ["analyze_margin_variance", "analyze_promotion_performance", "analyze_fulfillment_cost_variance"])
    elif any(word in words for word in ("supplier", "contract", "procurement", "vendor")):
        pattern = ("procurement", ["detect_procurement_anomalies", "analyze_volume_discount_compliance"])
    elif any(word in words for word in ("expense", "recover", "duplicate", "payment", "invoice")):
        pattern = ("expense", ["detect_expense_anomalies", "analyze_payment_allocations"])
    elif any(word in words for word in ("audit", "profit", "financial", "revenue", "sales")):
        pattern = ("enterprise", ["analyze_enterprise_financial_variance", "detect_expense_anomalies",
                                  "detect_procurement_anomalies", "analyze_promotion_performance"])
    else:
        return "outside_scope", []
    allowed = {
        "analyze_margin_variance": Category.MARGIN, "analyze_promotion_performance": Category.MARGIN,
        "analyze_fulfillment_cost_variance": Category.MARGIN, "detect_procurement_anomalies": Category.PROCUREMENT,
        "analyze_volume_discount_compliance": Category.PROCUREMENT, "analyze_purchase_price_variance": Category.PROCUREMENT,
        "detect_expense_anomalies": Category.EXPENSE, "analyze_payment_allocations": Category.EXPENSE,
    }
    operations = [tool for tool in pattern[1] if (
        tool in allowed and allowed[tool] in categories
        or tool == "analyze_enterprise_financial_variance" and {Category.MARGIN, Category.PROCUREMENT}.issubset(categories)
    )]
    return pattern[0], ["get_enterprise_overview", *operations]
