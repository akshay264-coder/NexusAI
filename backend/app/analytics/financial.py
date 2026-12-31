from typing import Optional, Tuple, List, Dict, Any
from backend.app.schemas.analytics import (
    FinancialStatementInput,
    MetricResult,
    LiquidityAnalysis,
    ProfitabilityAnalysis,
    EfficiencyAnalysis,
    SolvencyAnalysis,
    AltmanZScoreOutput,
    FinancialAnalysisReport,
)


def _safe_divide(
    numerator: Optional[float],
    denominator: Optional[float],
    formula: str,
    unit: str = "ratio",
    round_digits: int = 4,
    multiplier: float = 1.0,
    num_name: str = "numerator",
    den_name: str = "denominator",
    source_meta: Optional[List[Dict[str, str]]] = None,
    assumptions: Optional[List[str]] = None,
) -> MetricResult:
    """Safely divide two numbers, returning a structured MetricResult handling None and zero-division."""
    if numerator is None or denominator is None:
        missing_parts = []
        if numerator is None:
            missing_parts.append(num_name)
        if denominator is None:
            missing_parts.append(den_name)
        return MetricResult(
            value=None,
            is_available=False,
            status="cannot_calculate",
            unit=unit,
            formula=formula,
            missing_fields=missing_parts,
            inputs_used={num_name: numerator, den_name: denominator},
            sources=list(source_meta or []),
            assumptions=list(assumptions or []),
            explanation=f"Cannot calculate: missing {', '.join(missing_parts)}.",
            risk_signal="NOT_APPLICABLE",
        )

    if denominator == 0:
        return MetricResult(
            value=None,
            is_available=False,
            status="cannot_calculate",
            unit=unit,
            formula=formula,
            missing_fields=[f"{den_name} (cannot be 0)"],
            inputs_used={num_name: numerator, den_name: denominator},
            sources=list(source_meta or []),
            assumptions=list(assumptions or []),
            explanation=f"Cannot calculate: Denominator is zero ({den_name}); division is undefined.",
            risk_signal="CRITICAL",
        )

    calculated = round((numerator / denominator) * multiplier, round_digits)
    return MetricResult(
        value=calculated,
        is_available=True,
        status="calculated",
        unit=unit,
        formula=formula,
        missing_fields=[],
        inputs_used={num_name: numerator, den_name: denominator},
        sources=list(source_meta or []),
        assumptions=list(assumptions or []),
        explanation=f"Calculated as {numerator:,.2f} / {denominator:,.2f}"
        + (f" * {multiplier}" if multiplier != 1.0 else "")
        + f" = {calculated}{'%' if unit == 'percentage' else ''}.",
    )


class FinancialIntelligenceEngine:
    """Deterministic financial analytics engine for liquidity, profitability, efficiency, solvency, and distress scoring."""

    @classmethod
    def analyze(
        cls,
        data: FinancialStatementInput,
        strict_missing: bool = False,
        source_meta: Optional[List[Dict[str, str]]] = None,
        currency: Optional[str] = None,
    ) -> FinancialAnalysisReport:
        # Pre-process / derive totals where missing and mathematically certain
        current_assets = data.current_assets
        current_liabilities = data.current_liabilities
        total_assets = data.total_assets
        revenue = data.revenue
        cogs = data.cogs
        net_income = data.net_income
        days = data.days_in_period
        srcs = list(source_meta or [])
        unit_money = currency or "USD"

        # Compute Total Liabilities if missing (never fabricate 0 in strict mode)
        total_liabilities = data.total_liabilities
        if total_liabilities is None and current_liabilities is not None:
            if strict_missing:
                if data.long_term_debt is not None:
                    total_liabilities = current_liabilities + data.long_term_debt
            else:
                lt_debt = data.long_term_debt or 0.0
                total_liabilities = current_liabilities + lt_debt

        # Compute Total Equity if missing
        total_equity = data.total_equity
        if total_equity is None and total_assets is not None and total_liabilities is not None:
            total_equity = total_assets - total_liabilities

        # Compute Gross Profit if missing
        gross_profit = data.gross_profit
        if gross_profit is None and revenue is not None and cogs is not None:
            gross_profit = revenue - cogs

        # Compute Total Debt if missing (never fabricate 0 in strict mode)
        total_debt = data.total_debt
        if total_debt is None:
            if strict_missing:
                if data.short_term_debt is not None and data.long_term_debt is not None:
                    total_debt = data.short_term_debt + data.long_term_debt
            else:
                st_debt = data.short_term_debt or 0.0
                lt_debt = data.long_term_debt or 0.0
                if data.short_term_debt is not None or data.long_term_debt is not None:
                    total_debt = st_debt + lt_debt

        # ----------------------------------------------------
        # 1. LIQUIDITY ANALYSIS
        # ----------------------------------------------------
        # Working Capital
        if current_assets is not None and current_liabilities is not None:
            wc_val = round(current_assets - current_liabilities, 2)
            wc_signal = "HEALTHY" if wc_val > 0 else "CRITICAL"
            working_capital = MetricResult(
                value=wc_val,
                is_available=True,
                status="calculated",
                unit=unit_money,
                formula="Current Assets - Current Liabilities",
                inputs_used={"current_assets": current_assets, "current_liabilities": current_liabilities},
                sources=srcs,
                explanation=f"{current_assets:,.2f} - {current_liabilities:,.2f} = {unit_money} {wc_val:,.2f}",
                risk_signal=wc_signal,
            )
        else:
            wc_missing = []
            if current_assets is None:
                wc_missing.append("current_assets")
            if current_liabilities is None:
                wc_missing.append("current_liabilities")
            working_capital = MetricResult(
                value=None,
                is_available=False,
                status="cannot_calculate",
                unit=unit_money,
                formula="Current Assets - Current Liabilities",
                missing_fields=wc_missing,
                inputs_used={"current_assets": current_assets, "current_liabilities": current_liabilities},
                sources=srcs,
                explanation=f"Cannot calculate Working Capital: missing {', '.join(wc_missing)}.",
                risk_signal="NOT_APPLICABLE",
            )

        # Current Ratio
        current_ratio = _safe_divide(
            current_assets,
            current_liabilities,
            formula="Current Assets / Current Liabilities",
            num_name="current_assets",
            den_name="current_liabilities",
            source_meta=srcs,
        )
        if current_ratio.value is not None:
            if current_ratio.value >= 1.5:
                current_ratio.risk_signal = "HEALTHY"
            elif current_ratio.value >= 1.2:
                current_ratio.risk_signal = "MODERATE"
            elif current_ratio.value >= 1.0:
                current_ratio.risk_signal = "ELEVATED"
            else:
                current_ratio.risk_signal = "CRITICAL"

        # Quick Ratio (Acid-Test)
        quick_assets = None
        quick_num_label = "current_assets - inventory"
        if current_assets is not None and data.inventory is not None:
            quick_assets = current_assets - data.inventory
        elif data.cash_and_equivalents is not None and data.accounts_receivable is not None:
            mkt = data.marketable_securities if strict_missing else (data.marketable_securities or 0.0)
            if not strict_missing or mkt is not None:
                quick_assets = data.cash_and_equivalents + (mkt or 0.0) + data.accounts_receivable
                quick_num_label = "cash_and_equivalents + marketable_securities + accounts_receivable"

        quick_ratio = _safe_divide(
            quick_assets,
            current_liabilities,
            formula="(Current Assets - Inventory) / Current Liabilities",
            num_name=quick_num_label,
            den_name="current_liabilities",
            source_meta=srcs,
        )
        if quick_ratio.value is None and current_assets is not None and data.inventory is None:
            quick_ratio.missing_fields = ["inventory"] + (["current_liabilities"] if current_liabilities is None else [])
            quick_ratio.explanation = f"Cannot calculate Quick Ratio: missing {', '.join(quick_ratio.missing_fields)}."
        if quick_ratio.value is not None:
            if quick_ratio.value >= 1.0:
                quick_ratio.risk_signal = "HEALTHY"
            elif quick_ratio.value >= 0.8:
                quick_ratio.risk_signal = "MODERATE"
            else:
                quick_ratio.risk_signal = "CRITICAL"

        # Cash Ratio
        cash_val = data.cash_and_equivalents
        if cash_val is not None and data.marketable_securities:
            cash_val += data.marketable_securities
        cash_ratio = _safe_divide(
            cash_val,
            current_liabilities,
            formula="(Cash + Marketable Securities) / Current Liabilities",
            num_name="cash_and_equivalents",
            den_name="current_liabilities",
            source_meta=srcs,
        )
        if cash_ratio.value is not None:
            if cash_ratio.value >= 0.2:
                cash_ratio.risk_signal = "HEALTHY"
            elif cash_ratio.value >= 0.1:
                cash_ratio.risk_signal = "MODERATE"
            else:
                cash_ratio.risk_signal = "ELEVATED"

        liq_summary = cls._summarize_liquidity(current_ratio, quick_ratio, working_capital)
        liquidity = LiquidityAnalysis(
            working_capital=working_capital,
            current_ratio=current_ratio,
            quick_ratio=quick_ratio,
            cash_ratio=cash_ratio,
            liquidity_health_summary=liq_summary,
        )

        # ----------------------------------------------------
        # 2. PROFITABILITY ANALYSIS
        # ----------------------------------------------------
        gross_margin = _safe_divide(
            gross_profit,
            revenue,
            formula="Gross Profit / Revenue",
            unit="percentage",
            multiplier=100.0,
            round_digits=2,
            num_name="gross_profit",
            den_name="revenue",
            source_meta=srcs,
        )
        if gross_margin.value is not None:
            gross_margin.risk_signal = "HEALTHY" if gross_margin.value >= 30.0 else "MODERATE"

        operating_margin = _safe_divide(
            data.operating_income,
            revenue,
            formula="Operating Income / Revenue",
            unit="percentage",
            multiplier=100.0,
            round_digits=2,
            num_name="operating_income",
            den_name="revenue",
            source_meta=srcs,
        )
        if operating_margin.value is not None:
            operating_margin.risk_signal = (
                "HEALTHY"
                if operating_margin.value >= 12.0
                else ("MODERATE" if operating_margin.value >= 5.0 else "CRITICAL")
            )

        net_margin = _safe_divide(
            net_income,
            revenue,
            formula="Net Income / Revenue",
            unit="percentage",
            multiplier=100.0,
            round_digits=2,
            num_name="net_income",
            den_name="revenue",
            source_meta=srcs,
        )
        if net_margin.value is not None:
            net_margin.risk_signal = (
                "HEALTHY"
                if net_margin.value >= 8.0
                else ("MODERATE" if net_margin.value > 0 else "CRITICAL")
            )

        roa = _safe_divide(
            net_income,
            total_assets,
            formula="Net Income / Total Assets",
            unit="percentage",
            multiplier=100.0,
            round_digits=2,
            num_name="net_income",
            den_name="total_assets",
            source_meta=srcs,
        )
        roe = _safe_divide(
            net_income,
            total_equity,
            formula="Net Income / Total Equity",
            unit="percentage",
            multiplier=100.0,
            round_digits=2,
            num_name="net_income",
            den_name="total_equity",
            source_meta=srcs,
        )

        prof_summary = f"Operating Margin is {operating_margin.value or 'N/A'}% with Net Margin of {net_margin.value or 'N/A'}%."
        profitability = ProfitabilityAnalysis(
            gross_profit_margin=gross_margin,
            operating_profit_margin=operating_margin,
            net_profit_margin=net_margin,
            return_on_assets=roa,
            return_on_equity=roe,
            profitability_health_summary=prof_summary,
        )

        # ----------------------------------------------------
        # 3. EFFICIENCY / CASH CONVERSION CYCLE
        # ----------------------------------------------------
        dso = _safe_divide(
            data.accounts_receivable,
            revenue,
            formula="(Accounts Receivable / Revenue) * Days in Period",
            unit="days",
            multiplier=float(days),
            round_digits=1,
            num_name="accounts_receivable",
            den_name="revenue",
            source_meta=srcs,
            assumptions=[f"Period length = {days} days."],
        )
        dio = _safe_divide(
            data.inventory,
            cogs,
            formula="(Inventory / COGS) * Days in Period",
            unit="days",
            multiplier=float(days),
            round_digits=1,
            num_name="inventory",
            den_name="cogs",
            source_meta=srcs,
            assumptions=[f"Period length = {days} days."],
        )
        dpo = _safe_divide(
            data.accounts_payable,
            cogs,
            formula="(Accounts Payable / COGS) * Days in Period",
            unit="days",
            multiplier=float(days),
            round_digits=1,
            num_name="accounts_payable",
            den_name="cogs",
            source_meta=srcs,
            assumptions=[f"Period length = {days} days."],
        )

        # Cash Conversion Cycle (CCC = DIO + DSO - DPO)
        if dio.value is not None and dso.value is not None and dpo.value is not None:
            ccc_val = round(dio.value + dso.value - dpo.value, 1)
            ccc = MetricResult(
                value=ccc_val,
                is_available=True,
                status="calculated",
                unit="days",
                formula="DIO + DSO - DPO",
                inputs_used={"dio": dio.value, "dso": dso.value, "dpo": dpo.value},
                sources=srcs,
                assumptions=[f"Period length = {days} days."],
                explanation=f"{dio.value} (DIO) + {dso.value} (DSO) - {dpo.value} (DPO) = {ccc_val} days.",
                risk_signal="HEALTHY" if ccc_val < 60 else ("MODERATE" if ccc_val < 90 else "ELEVATED"),
            )
        else:
            ccc_missing = [n for n, m in (("DIO", dio), ("DSO", dso), ("DPO", dpo)) if not m.is_available]
            ccc = MetricResult(
                value=None,
                is_available=False,
                status="cannot_calculate",
                unit="days",
                formula="DIO + DSO - DPO",
                missing_fields=ccc_missing,
                inputs_used={"dio": dio.value, "dso": dso.value, "dpo": dpo.value},
                sources=srcs,
                explanation=f"Cannot calculate Cash Conversion Cycle: missing {', '.join(ccc_missing)}.",
                risk_signal="NOT_APPLICABLE",
            )

        efficiency = EfficiencyAnalysis(
            days_sales_outstanding=dso,
            days_inventory_outstanding=dio,
            days_payable_outstanding=dpo,
            cash_conversion_cycle=ccc,
            efficiency_summary=f"Cash Conversion Cycle stands at {ccc.value if ccc.is_available else 'N/A'} days.",
        )

        # ----------------------------------------------------
        # 4. SOLVENCY ANALYSIS
        # ----------------------------------------------------
        debt_to_equity = _safe_divide(
            total_debt,
            total_equity,
            formula="Total Debt / Total Equity",
            num_name="total_debt",
            den_name="total_equity",
            source_meta=srcs,
        )
        if debt_to_equity.value is not None:
            debt_to_equity.risk_signal = (
                "HEALTHY" if debt_to_equity.value < 1.0 else ("MODERATE" if debt_to_equity.value < 2.0 else "CRITICAL")
            )

        debt_to_assets = _safe_divide(
            total_debt,
            total_assets,
            formula="Total Debt / Total Assets",
            num_name="total_debt",
            den_name="total_assets",
            source_meta=srcs,
        )
        if debt_to_assets.value is not None:
            debt_to_assets.risk_signal = (
                "HEALTHY" if debt_to_assets.value < 0.4 else ("MODERATE" if debt_to_assets.value < 0.6 else "CRITICAL")
            )

        solvency = SolvencyAnalysis(
            debt_to_equity=debt_to_equity,
            debt_to_assets=debt_to_assets,
            solvency_summary=f"Debt-to-Equity is {debt_to_equity.value or 'N/A'}; Debt-to-Assets is {debt_to_assets.value or 'N/A'}.",
        )

        # ----------------------------------------------------
        # 5. ALTMAN Z-SCORE
        # ----------------------------------------------------
        altman = cls._calculate_altman_z(
            total_assets=total_assets,
            working_capital=working_capital.value,
            retained_earnings=data.retained_earnings,
            ebit=data.operating_income,
            equity=data.market_value_equity or total_equity,
            total_liabilities=total_liabilities,
            sales=revenue,
            net_income=None if strict_missing else net_income,
        )

        # ----------------------------------------------------
        # 6. COMPOSITE RISK SCORE & VULNERABILITIES
        # ----------------------------------------------------
        all_metrics = [
            working_capital, current_ratio, quick_ratio, cash_ratio,
            gross_margin, operating_margin, net_margin, roa, roe,
            dso, dio, dpo, ccc, debt_to_equity, debt_to_assets,
        ]
        available_count = sum(1 for m in all_metrics if m.is_available)
        missing_inputs = sorted(
            {mf for m in all_metrics if not m.is_available for mf in m.missing_fields}
        )
        if strict_missing and available_count == 0:
            risk_score: Optional[float] = None
            risk_level = "CANNOT_CALCULATE"
            vulnerabilities: List[str] = ["Cannot calculate composite financial risk: all required line items are missing."]
            data_status = "missing_data"
        else:
            risk_score, risk_level, vulnerabilities = cls._compute_composite_risk(
                liquidity=liquidity,
                profitability=profitability,
                efficiency=efficiency,
                solvency=solvency,
                altman=altman,
            )
            data_status = "ok" if not missing_inputs else "partial"

        return FinancialAnalysisReport(
            entity_name=data.entity_name,
            period=data.period,
            liquidity=liquidity,
            profitability=profitability,
            efficiency=efficiency,
            solvency=solvency,
            altman_z_score=altman,
            composite_financial_risk_score=risk_score,
            risk_level=risk_level,
            key_vulnerabilities=vulnerabilities,
            currency=unit_money,
            data_status=data_status,
            missing_inputs=missing_inputs,
            sources=srcs,
            assumptions=[f"Reporting period length: {days} days."] + (list(altman.limitations) if altman.is_available else []),
        )

    @staticmethod
    def _summarize_liquidity(cr: MetricResult, qr: MetricResult, wc: MetricResult) -> str:
        if cr.value is None or qr.value is None:
            return "Liquidity analysis partially incomplete due to missing balance sheet line items."
        if cr.value >= 1.5 and qr.value >= 1.0:
            return f"Robust liquidity posture. Current ratio ({cr.value}) and quick ratio ({qr.value}) show solid working capital buffers (${wc.value:,.0f})."
        if cr.value < 1.0 or qr.value < 0.8:
            return f"Vulnerable liquidity posture. Quick ratio ({qr.value}) indicates short-term obligations may exceed liquid reserves."
        return f"Moderate liquidity posture. Current ratio ({cr.value}) provides buffer, but quick ratio ({qr.value}) warrants monitoring under supply shocks."

    @staticmethod
    def _calculate_altman_z(
        total_assets: Optional[float],
        working_capital: Optional[float],
        retained_earnings: Optional[float],
        ebit: Optional[float],
        equity: Optional[float],
        total_liabilities: Optional[float],
        sales: Optional[float],
        net_income: Optional[float],
    ) -> AltmanZScoreOutput:
        limitations = [
            "Original Altman model (1968) calibrated on publicly traded manufacturing corporations.",
            "May underestimate stability for service or asset-light high-tech companies with large intangible assets.",
            "Requires careful adjustment if quarterly data is annualized.",
        ]

        if not total_assets or total_assets <= 0:
            return AltmanZScoreOutput(
                z_score=None,
                is_available=False,
                zone="UNKNOWN",
                formula="1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 0.999*X5",
                interpretation="Total assets missing or non-positive; Altman Z-Score cannot be computed.",
                limitations=limitations,
            )

        # X1 = Working Capital / Total Assets
        x1 = round(working_capital / total_assets, 4) if working_capital is not None else None

        # X2 = Retained Earnings / Total Assets
        # If retained earnings is missing, proxy using Net Income or note limitation
        re_val = retained_earnings
        if re_val is None and net_income is not None:
            re_val = net_income  # Conservative proxy for current period addition
            limitations.append("Retained earnings not provided directly; current net income used as conservative proxy.")
        x2 = round(re_val / total_assets, 4) if re_val is not None else None

        # X3 = EBIT / Total Assets
        x3 = round(ebit / total_assets, 4) if ebit is not None else None

        # X4 = Market or Book Value of Equity / Total Liabilities
        x4 = None
        if equity is not None and total_liabilities and total_liabilities > 0:
            x4 = round(equity / total_liabilities, 4)

        # X5 = Sales / Total Assets
        x5 = round(sales / total_assets, 4) if sales is not None else None

        # Check if core components are available
        if any(x is None for x in [x1, x2, x3, x4, x5]):
            missing = [
                name
                for name, val in [("X1", x1), ("X2", x2), ("X3", x3), ("X4", x4), ("X5", x5)]
                if val is None
            ]
            return AltmanZScoreOutput(
                z_score=None,
                is_available=False,
                zone="UNKNOWN",
                x1_working_capital_to_assets=x1,
                x2_retained_earnings_to_assets=x2,
                x3_ebit_to_assets=x3,
                x4_equity_to_liabilities=x4,
                x5_sales_to_assets=x5,
                formula="1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4 + 0.999*X5",
                interpretation=f"Calculation incomplete due to missing coefficients: {', '.join(missing)}.",
                limitations=limitations,
            )

        # Standard Altman Z formula for manufacturing/public firms
        z = round(1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 0.999 * x5, 2)

        if z >= 2.99:
            zone = "SAFE"
            interp = f"Altman Z-Score of {z} lies in the SAFE ZONE (Z > 2.99), indicating very low probability of short-term bankruptcy."
        elif z >= 1.81:
            zone = "GREY"
            interp = f"Altman Z-Score of {z} lies in the GREY ZONE (1.81 <= Z < 2.99), indicating moderate risk and vulnerability to operational cash shocks."
        else:
            zone = "DISTRESS"
            interp = f"Altman Z-Score of {z} lies in the DISTRESS ZONE (Z < 1.81), indicating elevated credit distress and heightened solvency risk."

        return AltmanZScoreOutput(
            z_score=z,
            is_available=True,
            zone=zone,
            x1_working_capital_to_assets=x1,
            x2_retained_earnings_to_assets=x2,
            x3_ebit_to_assets=x3,
            x4_equity_to_liabilities=x4,
            x5_sales_to_assets=x5,
            formula="Z = 1.2*(WC/TA) + 1.4*(RE/TA) + 3.3*(EBIT/TA) + 0.6*(Equity/TL) + 0.999*(Sales/TA)",
            interpretation=interp,
            limitations=limitations,
        )

    @classmethod
    def _compute_composite_risk(
        cls,
        liquidity: LiquidityAnalysis,
        profitability: ProfitabilityAnalysis,
        efficiency: EfficiencyAnalysis,
        solvency: SolvencyAnalysis,
        altman: AltmanZScoreOutput,
    ) -> Tuple[float, str, List[str]]:
        """Calculate composite financial risk score from 0 (very low risk) to 100 (extreme distress)."""
        score = 20.0  # Base benchmark
        vulnerabilities = []

        # Current ratio penalties
        if liquidity.current_ratio.value is not None:
            if liquidity.current_ratio.value < 1.0:
                score += 25.0
                vulnerabilities.append(f"Current ratio ({liquidity.current_ratio.value}) below 1.0: working capital deficit.")
            elif liquidity.current_ratio.value < 1.25:
                score += 12.0
                vulnerabilities.append(f"Current ratio ({liquidity.current_ratio.value}) indicates thin liquidity buffer.")

        # Quick ratio penalties
        if liquidity.quick_ratio.value is not None and liquidity.quick_ratio.value < 0.8:
            score += 15.0
            vulnerabilities.append(f"Quick ratio ({liquidity.quick_ratio.value}) indicates high dependency on illiquid inventory to satisfy immediate debt.")

        # Altman Z-score penalties
        if altman.is_available and altman.z_score is not None:
            if altman.zone == "DISTRESS":
                score += 25.0
                vulnerabilities.append(f"Altman Z-Score ({altman.z_score}) indicates financial distress territory.")
            elif altman.zone == "GREY":
                score += 10.0

        # Debt to equity penalties
        if solvency.debt_to_equity.value is not None and solvency.debt_to_equity.value > 1.8:
            score += 15.0
            vulnerabilities.append(f"Debt-to-Equity ratio ({solvency.debt_to_equity.value}) indicates elevated leverage.")

        # Profitability penalties
        if profitability.operating_profit_margin.value is not None:
            if profitability.operating_profit_margin.value < 0:
                score += 20.0
                vulnerabilities.append("Operating income is negative; operational burn is actively eroding liquidity.")
            elif profitability.operating_profit_margin.value < 5.0:
                score += 8.0

        score = max(5.0, min(95.0, round(score, 1)))

        if score >= 70.0:
            level = "CRITICAL"
        elif score >= 50.0:
            level = "HIGH"
        elif score >= 30.0:
            level = "MEDIUM"
        else:
            level = "LOW"

        return score, level, vulnerabilities
