import pytest
from backend.app.schemas.analytics import FinancialStatementInput
from backend.app.analytics.financial import FinancialIntelligenceEngine


def test_financial_engine_standard_apex_statement():
    """Verify standard financial calculations against known manual calculations for Apex Global Technologies 2024-Q4."""
    data = FinancialStatementInput(
        entity_name="Apex Global Technologies",
        period="2024-Q4",
        days_in_period=90,
        revenue=155_000_000.0,
        cogs=103_000_000.0,
        gross_profit=52_000_000.0,
        operating_expenses=29_000_000.0,
        operating_income=23_000_000.0,
        net_income=17_600_000.0,
        cash_and_equivalents=49_000_000.0,
        accounts_receivable=37_000_000.0,
        inventory=43_000_000.0,
        current_assets=129_000_000.0,
        total_assets=252_000_000.0,
        accounts_payable=29_000_000.0,
        short_term_debt=10_000_000.0,
        current_liabilities=48_000_000.0,
        long_term_debt=49_000_000.0,
        total_debt=59_000_000.0,
        operating_cash_flow=21_200_000.0,
    )

    report = FinancialIntelligenceEngine.analyze(data)

    # 1. Liquidity checks
    # Working Capital = 129,000,000 - 48,000,000 = 81,000,000
    assert report.liquidity.working_capital.value == 81_000_000.0
    assert report.liquidity.working_capital.risk_signal == "HEALTHY"

    # Current Ratio = 129,000,000 / 48,000,000 = 2.6875
    assert report.liquidity.current_ratio.value == pytest.approx(2.6875, abs=1e-4)
    assert report.liquidity.current_ratio.risk_signal == "HEALTHY"

    # Quick Ratio = (129,000,000 - 43,000,000) / 48,000,000 = 86,000,000 / 48,000,000 = 1.7917
    assert report.liquidity.quick_ratio.value == pytest.approx(1.7917, abs=1e-4)
    assert report.liquidity.quick_ratio.risk_signal == "HEALTHY"

    # Cash Ratio = 49,000,000 / 48,000,000 = 1.0208
    assert report.liquidity.cash_ratio.value == pytest.approx(1.0208, abs=1e-4)

    # 2. Profitability checks
    # Gross Margin = 52,000,000 / 155,000,000 = 33.55%
    assert report.profitability.gross_profit_margin.value == pytest.approx(33.55, abs=0.01)

    # Operating Margin = 23,000,000 / 155,000,000 = 14.84%
    assert report.profitability.operating_profit_margin.value == pytest.approx(14.84, abs=0.01)

    # Net Margin = 17,600,000 / 155,000,000 = 11.35%
    assert report.profitability.net_profit_margin.value == pytest.approx(11.35, abs=0.01)

    # 3. Efficiency / Working Capital Cycle
    # DSO = (37,000,000 / 155,000,000) * 90 = 21.48 days -> 21.5 days
    assert report.efficiency.days_sales_outstanding.value == pytest.approx(21.5, abs=0.1)

    # DIO = (43,000,000 / 103,000,000) * 90 = 37.57 days -> 37.6 days
    assert report.efficiency.days_inventory_outstanding.value == pytest.approx(37.6, abs=0.1)

    # DPO = (29,000,000 / 103,000,000) * 90 = 25.34 days -> 25.3 days
    assert report.efficiency.days_payable_outstanding.value == pytest.approx(25.3, abs=0.1)

    # CCC = DIO + DSO - DPO = 37.6 + 21.5 - 25.3 = 33.8 days
    assert report.efficiency.cash_conversion_cycle.value == pytest.approx(33.8, abs=0.2)
    assert report.efficiency.cash_conversion_cycle.risk_signal == "HEALTHY"

    # 4. Solvency checks
    # Total liabilities = 48,000,000 (current) + 49,000,000 (LT debt) = 97,000,000
    # Equity = 252,000,000 - 97,000,000 = 155,000,000
    # Debt-to-Equity = 59,000,000 / 155,000,000 = 0.3806
    assert report.solvency.debt_to_equity.value == pytest.approx(0.3806, abs=1e-3)
    assert report.solvency.debt_to_equity.risk_signal == "HEALTHY"

    # 5. Altman Z-Score
    assert report.altman_z_score.is_available is True
    assert report.altman_z_score.zone in ["SAFE", "GREY"]
    assert report.altman_z_score.z_score > 2.0


def test_division_by_zero_and_missing_values():
    """Verify that zero denominators and missing fields are handled cleanly without exceptions or invented numbers."""
    partial_data = FinancialStatementInput(
        entity_name="Sparse Corp",
        revenue=100_000.0,
        cogs=0.0,  # Zero COGS
        current_assets=50_000.0,
        current_liabilities=0.0,  # Zero current liabilities
        total_assets=None,  # Missing total assets
    )

    report = FinancialIntelligenceEngine.analyze(partial_data)

    # Current ratio should be marked unavailable due to zero denominator
    assert report.liquidity.current_ratio.is_available is False
    assert report.liquidity.current_ratio.value is None
    assert "Denominator is zero" in report.liquidity.current_ratio.explanation

    # DIO should be marked unavailable due to zero COGS
    assert report.efficiency.days_inventory_outstanding.is_available is False
    assert report.efficiency.days_inventory_outstanding.value is None

    # Altman Z-Score should be unavailable due to missing total assets
    assert report.altman_z_score.is_available is False
    assert report.altman_z_score.z_score is None


def test_distressed_financial_conditions():
    """Verify that severely deteriorated financial statements trigger critical risk signals."""
    distressed_data = FinancialStatementInput(
        entity_name="Struggling Supplier Co",
        revenue=50_000_000.0,
        cogs=48_000_000.0,
        operating_income=-5_000_000.0,  # Negative operating income
        net_income=-8_000_000.0,        # Heavy losses
        cash_and_equivalents=2_000_000.0,
        current_assets=15_000_000.0,
        inventory=10_000_000.0,
        total_assets=40_000_000.0,
        current_liabilities=30_000_000.0,  # Deficit working capital
        long_term_debt=25_000_000.0,
        total_debt=35_000_000.0,
    )

    report = FinancialIntelligenceEngine.analyze(distressed_data)

    # Current ratio = 15/30 = 0.5 -> CRITICAL
    assert report.liquidity.current_ratio.value == 0.5
    assert report.liquidity.current_ratio.risk_signal == "CRITICAL"

    # Working capital = -15M
    assert report.liquidity.working_capital.value == -15_000_000.0
    assert report.liquidity.working_capital.risk_signal == "CRITICAL"

    # Quick ratio = (15 - 10) / 30 = 0.1667 -> CRITICAL
    assert report.liquidity.quick_ratio.value < 0.2
    assert report.liquidity.quick_ratio.risk_signal == "CRITICAL"

    # Altman Z-Score should be in distress zone
    assert report.altman_z_score.zone == "DISTRESS"

    # Composite financial risk should be HIGH or CRITICAL
    assert report.composite_financial_risk_score >= 60.0
    assert report.risk_level in ["HIGH", "CRITICAL"]
    assert len(report.key_vulnerabilities) > 0
