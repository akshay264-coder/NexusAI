import csv
import json
from pathlib import Path


def generate_synthetic_enterprise_data(output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Suppliers Dataset
    suppliers = [
        {
            "supplier_id": "SUP-001",
            "name": "Pacific Silicon Foundry",
            "tier": 1,
            "country": "Taiwan",
            "category": "Microprocessors & ASICs",
            "lead_time_days": 45,
            "single_source": True,
            "financial_rating": "A-",
            "reliability_score": 0.94,
            "annual_spend_usd": 42500000,
            "criticality": "CRITICAL",
        },
        {
            "supplier_id": "SUP-002",
            "name": "Kyoto Precision Optics",
            "tier": 1,
            "country": "Japan",
            "category": "Sensor Lenses & Glass",
            "lead_time_days": 30,
            "single_source": False,
            "financial_rating": "A+",
            "reliability_score": 0.98,
            "annual_spend_usd": 18200000,
            "criticality": "HIGH",
        },
        {
            "supplier_id": "SUP-003",
            "name": "Shenzhen High-Density PCB Ltd",
            "tier": 2,
            "country": "China",
            "category": "Motherboards & Multilayer PCBs",
            "lead_time_days": 21,
            "single_source": False,
            "financial_rating": "BBB",
            "reliability_score": 0.88,
            "annual_spend_usd": 15400000,
            "criticality": "MEDIUM",
        },
        {
            "supplier_id": "SUP-004",
            "name": "Rheinland Advanced Polymers",
            "tier": 2,
            "country": "Germany",
            "category": "Thermal Composites & Enclosures",
            "lead_time_days": 35,
            "single_source": True,
            "financial_rating": "BBB-",
            "reliability_score": 0.85,
            "annual_spend_usd": 12800000,
            "criticality": "HIGH",
        },
        {
            "supplier_id": "SUP-005",
            "name": "Dongguan Lithium Cell Co",
            "tier": 1,
            "country": "China",
            "category": "Battery Packs 5000mAh",
            "lead_time_days": 28,
            "single_source": True,
            "financial_rating": "BB+",
            "reliability_score": 0.82,
            "annual_spend_usd": 28000000,
            "criticality": "CRITICAL",
        },
        {
            "supplier_id": "SUP-006",
            "name": "Nordic Clean Packaging",
            "tier": 3,
            "country": "Sweden",
            "category": "Eco Packaging & Cartons",
            "lead_time_days": 14,
            "single_source": False,
            "financial_rating": "AA",
            "reliability_score": 0.99,
            "annual_spend_usd": 3500000,
            "criticality": "LOW",
        },
    ]

    with open(output_dir / "suppliers.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(suppliers[0].keys()))
        writer.writeheader()
        writer.writerows(suppliers)

    # 2. Financial Statements (Apex Global Technologies - 5 Quarters)
    financials = [
        {
            "entity": "Apex Global Technologies",
            "period": "2024-Q1",
            "revenue": 125000000,
            "cogs": 82000000,
            "gross_profit": 43000000,
            "operating_expenses": 25000000,
            "operating_income": 18000000,
            "net_income": 13800000,
            "cash_and_equivalents": 38000000,
            "accounts_receivable": 29000000,
            "inventory": 34000000,
            "current_assets": 101000000,
            "total_assets": 215000000,
            "accounts_payable": 22000000,
            "short_term_debt": 12000000,
            "current_liabilities": 41000000,
            "long_term_debt": 55000000,
            "total_debt": 67000000,
            "operating_cash_flow": 16500000,
        },
        {
            "entity": "Apex Global Technologies",
            "period": "2024-Q2",
            "revenue": 132000000,
            "cogs": 86500000,
            "gross_profit": 45500000,
            "operating_expenses": 26200000,
            "operating_income": 19300000,
            "net_income": 14900000,
            "cash_and_equivalents": 42000000,
            "accounts_receivable": 31000000,
            "inventory": 36500000,
            "current_assets": 109500000,
            "total_assets": 224000000,
            "accounts_payable": 24000000,
            "short_term_debt": 11500000,
            "current_liabilities": 43000000,
            "long_term_debt": 53000000,
            "total_debt": 64500000,
            "operating_cash_flow": 17800000,
        },
        {
            "entity": "Apex Global Technologies",
            "period": "2024-Q3",
            "revenue": 140000000,
            "cogs": 92000000,
            "gross_profit": 48000000,
            "operating_expenses": 27500000,
            "operating_income": 20500000,
            "net_income": 15800000,
            "cash_and_equivalents": 45000000,
            "accounts_receivable": 33500000,
            "inventory": 39000000,
            "current_assets": 117500000,
            "total_assets": 235000000,
            "accounts_payable": 26000000,
            "short_term_debt": 11000000,
            "current_liabilities": 45500000,
            "long_term_debt": 51000000,
            "total_debt": 62000000,
            "operating_cash_flow": 19100000,
        },
        {
            "entity": "Apex Global Technologies",
            "period": "2024-Q4",
            "revenue": 155000000,
            "cogs": 103000000,
            "gross_profit": 52000000,
            "operating_expenses": 29000000,
            "operating_income": 23000000,
            "net_income": 17600000,
            "cash_and_equivalents": 49000000,
            "accounts_receivable": 37000000,
            "inventory": 43000000,
            "current_assets": 129000000,
            "total_assets": 252000000,
            "accounts_payable": 29000000,
            "short_term_debt": 10000000,
            "current_liabilities": 48000000,
            "long_term_debt": 49000000,
            "total_debt": 59000000,
            "operating_cash_flow": 21200000,
        },
        {
            "entity": "Apex Global Technologies",
            "period": "2025-Q1",
            "revenue": 148000000,
            "cogs": 101000000,
            "gross_profit": 47000000,
            "operating_expenses": 28500000,
            "operating_income": 18500000,
            "net_income": 14100000,
            "cash_and_equivalents": 41000000,
            "accounts_receivable": 36000000,
            "inventory": 46000000,
            "current_assets": 123000000,
            "total_assets": 248000000,
            "accounts_payable": 31000000,
            "short_term_debt": 14000000,
            "current_liabilities": 52000000,
            "long_term_debt": 54000000,
            "total_debt": 68000000,
            "operating_cash_flow": 14000000,
        },
    ]

    with open(output_dir / "financial_statements.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(financials[0].keys()))
        writer.writeheader()
        writer.writerows(financials)

    # 3. Inventory Operations Dataset
    inventory = [
        {
            "part_id": "PART-MCU-88",
            "part_name": "Edge AI Microcontroller 5nm",
            "supplier_id": "SUP-001",
            "safety_stock_units": 15000,
            "current_stock_units": 22500,
            "daily_consumption_units": 750,
            "buffer_days": 30.0,
            "reorder_lead_time_days": 45,
            "unit_cost_usd": 145.0,
            "finished_product": "Apex Neural Pro X",
            "daily_revenue_impact_usd": 1250000,
        },
        {
            "part_id": "PART-OPT-12",
            "part_name": "Ultra-Wide Dual Aperture Lens",
            "supplier_id": "SUP-002",
            "safety_stock_units": 10000,
            "current_stock_units": 18000,
            "daily_consumption_units": 450,
            "buffer_days": 40.0,
            "reorder_lead_time_days": 30,
            "unit_cost_usd": 68.0,
            "finished_product": "Apex Neural Pro X",
            "daily_revenue_impact_usd": 750000,
        },
        {
            "part_id": "PART-PCB-04",
            "part_name": "12-Layer HDI Substrate",
            "supplier_id": "SUP-003",
            "safety_stock_units": 20000,
            "current_stock_units": 32000,
            "daily_consumption_units": 1000,
            "buffer_days": 32.0,
            "reorder_lead_time_days": 21,
            "unit_cost_usd": 24.5,
            "finished_product": "Apex SmartHub Home",
            "daily_revenue_impact_usd": 450000,
        },
        {
            "part_id": "PART-THM-99",
            "part_name": "Vapor Chamber Heat Sink",
            "supplier_id": "SUP-004",
            "safety_stock_units": 8000,
            "current_stock_units": 9600,
            "daily_consumption_units": 600,
            "buffer_days": 16.0,
            "reorder_lead_time_days": 35,
            "unit_cost_usd": 38.0,
            "finished_product": "Apex Neural Pro X",
            "daily_revenue_impact_usd": 1000000,
        },
        {
            "part_id": "PART-BAT-50",
            "part_name": "Graphene Reinforced Cell 5000mAh",
            "supplier_id": "SUP-005",
            "safety_stock_units": 12000,
            "current_stock_units": 14400,
            "daily_consumption_units": 800,
            "buffer_days": 18.0,
            "reorder_lead_time_days": 28,
            "unit_cost_usd": 42.0,
            "finished_product": "Apex Neural Pro X",
            "daily_revenue_impact_usd": 1250000,
        },
    ]

    with open(output_dir / "inventory_operations.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(inventory[0].keys()))
        writer.writeheader()
        writer.writerows(inventory)

    # 4. Disruption Ground-Truth Scenarios
    ground_truth_scenarios = {
        "SCENARIO_TAIWAN_SEMICONDUCTOR_HALT": {
            "name": "Pacific Silicon Foundry Facility Disruption",
            "supplier_id": "SUP-001",
            "disruption_days": 45,
            "affected_part": "PART-MCU-88",
            "available_buffer_days": 30.0,
            "production_downtime_days": 15.0,
            "expected_daily_revenue_loss": 1250000,
            "total_revenue_exposure_usd": 18750000,
            "liquidity_impact_description": "Depletes cash reserves by 42%, triggering debt covenant breach on quick ratio below 1.0.",
            "alternative_supplier": "Kyoto Precision (partial secondary capability at 28% higher unit cost)",
            "critic_ground_truth": {
                "is_single_source": True,
                "confidence_threshold": 0.95,
                "verified_claims": [
                    "Pacific Silicon Foundry has a 45-day lead time",
                    "Safety stock is 15,000 units while current inventory is 22,500 units",
                    "Daily consumption is 750 units, leaving exactly 30 days buffer",
                    "15 days of total production downtime causes $18.75M revenue exposure"
                ]
            }
        },
        "SCENARIO_BATTERY_RECALL_SUPPLIER_SHOCK": {
            "name": "Dongguan Lithium Cell Safety Audit Suspension",
            "supplier_id": "SUP-005",
            "disruption_days": 30,
            "affected_part": "PART-BAT-50",
            "available_buffer_days": 18.0,
            "production_downtime_days": 12.0,
            "expected_daily_revenue_loss": 1250000,
            "total_revenue_exposure_usd": 15000000,
            "liquidity_impact_description": "Immediate pressure on current ratio, drops working capital by $15M.",
            "alternative_supplier": "None qualified without 6-week safety certification delay",
            "critic_ground_truth": {
                "is_single_source": True,
                "confidence_threshold": 0.90,
                "verified_claims": [
                    "Dongguan Lithium Cell current inventory provides 18 days of buffer",
                    "Disruption of 30 days produces a 12-day production gap",
                    "Daily revenue impact is $1.25M totaling $15.0M loss"
                ]
            }
        }
    }

    with open(output_dir / "disruption_scenarios.json", "w", encoding="utf-8") as f:
        json.dump(ground_truth_scenarios, f, indent=2)

    print(f"Synthetic enterprise datasets successfully generated in: {output_dir}")


if __name__ == "__main__":
    generate_synthetic_enterprise_data(Path(__file__).parent)
