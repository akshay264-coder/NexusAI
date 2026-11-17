from typing import List, Dict
from backend.app.schemas.analytics import (
    SupplierRecord,
    SupplierRiskItem,
    GeographicConcentration,
    SupplierRiskReport,
)


class SupplierRiskEngine:
    """Deterministic analytics engine for supplier concentration (HHI), single-source vulnerability, and geographic risk."""

    @classmethod
    def analyze(cls, suppliers: List[SupplierRecord]) -> SupplierRiskReport:
        if not suppliers:
            return SupplierRiskReport(
                total_suppliers=0,
                total_annual_spend_usd=0.0,
                herfindahl_hirschman_index=0.0,
                hhi_market_concentration="UNCONCENTRATED",
                single_source_count=0,
                single_source_spend_usd=0.0,
                single_source_spend_pct=0.0,
                geographic_distribution=[],
                supplier_rankings=[],
                top_critical_suppliers=[],
                risk_summary="No supplier records provided for analysis.",
            )

        total_spend = sum(s.annual_spend_usd for s in suppliers)
        if total_spend <= 0:
            total_spend = 1.0  # Prevent zero division

        hhi_total = 0.0
        single_source_count = 0
        single_source_spend = 0.0
        rankings: List[SupplierRiskItem] = []
        geo_map: Dict[str, Dict[str, float]] = {}

        for s in suppliers:
            spend_share = (s.annual_spend_usd / total_spend) * 100.0
            hhi_contrib = spend_share**2
            hhi_total += hhi_contrib

            if s.single_source:
                single_source_count += 1
                single_source_spend += s.annual_spend_usd

            # Multi-factor criticality scoring (0 to 100)
            # 1. Spend magnitude (35%)
            score_spend = min(35.0, (spend_share / 40.0) * 35.0)
            # 2. Single-source dependency (25%)
            score_single = 25.0 if s.single_source else 0.0
            # 3. Lead time exposure (20%): scaled against 60 days
            score_lead = min(20.0, (s.lead_time_days / 60.0) * 20.0)
            # 4. Reliability penalty (20%): (1 - score) * 100 * 0.2
            rel = max(0.0, min(1.0, s.reliability_score))
            score_rel = (1.0 - rel) * 100.0 * 0.2

            criticality_score = round(score_spend + score_single + score_lead + score_rel, 1)

            if criticality_score >= 60.0 or (s.single_source and spend_share >= 25.0):
                tier = "CRITICAL"
            elif criticality_score >= 40.0:
                tier = "HIGH"
            elif criticality_score >= 25.0:
                tier = "MEDIUM"
            else:
                tier = "LOW"

            risk_factors = []
            if s.single_source:
                risk_factors.append("Single-source component; no active secondary qualified supplier.")
            if spend_share >= 20.0:
                risk_factors.append(f"High spend concentration ({spend_share:.1f}% of procurement budget).")
            if s.lead_time_days >= 40:
                risk_factors.append(f"Extended lead time ({s.lead_time_days} days) magnifies stockout exposure.")
            if s.reliability_score < 0.85:
                risk_factors.append(f"Historical delivery reliability ({s.reliability_score * 100:.0f}%) below benchmark.")

            rankings.append(
                SupplierRiskItem(
                    supplier_id=s.supplier_id,
                    name=s.name,
                    spend_share_pct=round(spend_share, 2),
                    hhi_contribution=round(hhi_contrib, 2),
                    criticality_score=criticality_score,
                    criticality_tier=tier,
                    single_source=s.single_source,
                    country=s.country,
                    lead_time_days=s.lead_time_days,
                    risk_factors=risk_factors,
                )
            )

            # Geographic aggregation
            if s.country not in geo_map:
                geo_map[s.country] = {"count": 0, "spend": 0.0}
            geo_map[s.country]["count"] += 1
            geo_map[s.country]["spend"] += s.annual_spend_usd

        # Sort rankings by criticality score descending
        rankings.sort(key=lambda x: x.criticality_score, reverse=True)

        # HHI Classification (DOJ/FTC standard)
        hhi_total = round(hhi_total, 1)
        if hhi_total > 2500:
            hhi_tier = "HIGH"
        elif hhi_total >= 1500:
            hhi_tier = "MODERATE"
        else:
            hhi_tier = "UNCONCENTRATED"

        # Geographic distribution report
        geo_list: List[GeographicConcentration] = []
        for country, stats in geo_map.items():
            c_spend_pct = round((stats["spend"] / total_spend) * 100.0, 2)
            # Regional geopolitical risk indicator
            if country in ["Taiwan", "China"] and c_spend_pct > 25.0:
                c_risk = "HIGH"
            elif c_spend_pct > 30.0:
                c_risk = "MODERATE"
            else:
                c_risk = "LOW"

            geo_list.append(
                GeographicConcentration(
                    country=country,
                    supplier_count=int(stats["count"]),
                    total_spend_usd=round(stats["spend"], 2),
                    spend_share_pct=c_spend_pct,
                    risk_level=c_risk,
                )
            )
        geo_list.sort(key=lambda g: g.total_spend_usd, reverse=True)

        single_source_pct = round((single_source_spend / total_spend) * 100.0, 2)
        top_critical = [r.name for r in rankings if r.criticality_tier == "CRITICAL"]

        summary = (
            f"Herfindahl-Hirschman Index is {hhi_total:.1f} ({hhi_tier} concentration). "
            f"{single_source_count} single-source suppliers control ${single_source_spend:,.0f} ({single_source_pct}% of spend). "
            f"Top critical dependencies: {', '.join(top_critical) if top_critical else 'None'}."
        )

        return SupplierRiskReport(
            total_suppliers=len(suppliers),
            total_annual_spend_usd=round(total_spend, 2),
            herfindahl_hirschman_index=hhi_total,
            hhi_market_concentration=hhi_tier,
            single_source_count=single_source_count,
            single_source_spend_usd=round(single_source_spend, 2),
            single_source_spend_pct=single_source_pct,
            geographic_distribution=geo_list,
            supplier_rankings=rankings,
            top_critical_suppliers=top_critical,
            risk_summary=summary,
        )
