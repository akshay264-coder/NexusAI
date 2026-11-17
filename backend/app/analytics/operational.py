import math
from typing import List, Optional
from backend.app.schemas.analytics import (
    InventoryRecord,
    PartOperationalRisk,
    OperationalAnalysisReport,
)


def _approx_norm_cdf(z: float) -> float:
    """Standard normal cumulative distribution function approximation using erf."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


class OperationalIntelligenceEngine:
    """Deterministic analytics engine for inventory coverage, safety stock deficits, lead time risk, and bottleneck detection."""

    @classmethod
    def analyze(cls, inventory: List[InventoryRecord]) -> OperationalAnalysisReport:
        if not inventory:
            return OperationalAnalysisReport(
                total_parts_analyzed=0,
                critical_bottleneck_part=None,
                minimum_days_of_supply=0.0,
                total_safety_stock_units=0.0,
                inventory_valuation_usd=0.0,
                parts_at_stockout_risk=[],
                assembly_downtime_threat_days=0.0,
                operational_health_summary="No inventory items provided for analysis.",
            )

        parts_risk: List[PartOperationalRisk] = []
        total_safety_stock = 0.0
        total_valuation = 0.0
        min_dos = float("inf")
        bottleneck_part: Optional[str] = None
        bottleneck_exposure_days = 0.0

        for item in inventory:
            # Days of Supply (DoS)
            if item.daily_consumption_units > 0:
                dos = round(item.current_stock_units / item.daily_consumption_units, 1)
            else:
                dos = 999.0

            if dos < min_dos:
                min_dos = dos
                bottleneck_part = f"{item.part_name} ({item.part_id})"

            # Safety Stock Deficit
            deficit = max(0.0, item.safety_stock_units - item.current_stock_units)
            total_safety_stock += item.safety_stock_units
            total_valuation += item.current_stock_units * item.unit_cost_usd

            # Reorder Point (ROP = d * L + SS)
            rop = round((item.daily_consumption_units * item.reorder_lead_time_days) + item.safety_stock_units, 1)

            # Lead time exposure: if reorder lead time > available DoS, an unplaced PO will stock out
            exposure = max(0.0, round(float(item.reorder_lead_time_days) - dos, 1))
            if exposure > bottleneck_exposure_days:
                bottleneck_exposure_days = exposure

            # 30-Day Stockout Probability
            # Explicit Assumption: Daily demand is normally distributed with coefficient of variation CV = 0.20
            mu_30 = item.daily_consumption_units * 30.0
            sigma_30 = math.sqrt(30.0) * (item.daily_consumption_units * 0.20)
            if sigma_30 > 0:
                z_score = (item.current_stock_units - mu_30) / sigma_30
                stockout_prob = max(0.0, min(1.0, round(1.0 - _approx_norm_cdf(z_score), 4)))
            else:
                stockout_prob = 1.0 if item.current_stock_units < mu_30 else 0.0

            # Status classification
            if dos <= 20.0 or exposure > 0:
                status = "CRITICAL"
            elif dos <= 35.0:
                status = "WARNING"
            else:
                status = "ADEQUATE"

            parts_risk.append(
                PartOperationalRisk(
                    part_id=item.part_id,
                    part_name=item.part_name,
                    supplier_id=item.supplier_id,
                    finished_product=item.finished_product,
                    days_of_supply=dos,
                    safety_stock_deficit_units=round(deficit, 1),
                    reorder_point_units=rop,
                    lead_time_exposure_days=exposure,
                    stockout_probability_30d=stockout_prob,
                    is_bottleneck=False,  # Set after sorting
                    daily_revenue_exposure_usd=item.daily_revenue_impact_usd,
                    status=status,
                )
            )

        # Flag the part with lowest DoS as the bottleneck
        parts_risk.sort(key=lambda p: p.days_of_supply)
        if parts_risk:
            parts_risk[0].is_bottleneck = True

        min_dos = min_dos if min_dos != float("inf") else 0.0

        summary = (
            f"Analyzed {len(inventory)} components with total inventory valuation of ${total_valuation:,.2f}. "
            f"Primary assembly bottleneck is {bottleneck_part} with only {min_dos} days of supply. "
            f"Maximum lead-time exposure gap is {bottleneck_exposure_days} days."
        )

        return OperationalAnalysisReport(
            total_parts_analyzed=len(inventory),
            critical_bottleneck_part=bottleneck_part,
            minimum_days_of_supply=min_dos,
            total_safety_stock_units=round(total_safety_stock, 1),
            inventory_valuation_usd=round(total_valuation, 2),
            parts_at_stockout_risk=parts_risk,
            assembly_downtime_threat_days=bottleneck_exposure_days,
            operational_health_summary=summary,
        )
