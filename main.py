import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path


FOLDER = Path(__file__).resolve().parent
TRADES_FILE = FOLDER / "trades_test.csv"
OUTPUT_FILE = FOLDER / "trade_decisions.csv"


def number(value):
    try:
        result = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return result if result.is_finite() else None


def enter_portfolio_data(portfolio_id):
    print(f"\nPortfolio {portfolio_id}")

    cash = number(input("Cash balance: "))
    if cash is None or cash < 0:
        raise ValueError("Cash balance must be a non-negative number.")

    restricted = input("Restricted security IDs (comma-separated, or Enter for none): ")
    restricted_securities = [
        security_id.strip() for security_id in restricted.split(",") if security_id.strip()
    ]

    max_pct = number(input("Maximum position percentage (enter 25 for 25%): "))
    if max_pct is None or max_pct < 0 or max_pct > 100:
        raise ValueError("Maximum position percentage must be between 0 and 100.")

    holdings = []
    print("Enter holdings as: security ID, quantity, market price.")
    print("Example: AAPL, 10, 150. Press Enter when finished.")
    while True:
        line = input("Holding: ").strip()
        if not line:
            break
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 3:
            raise ValueError("Enter each holding as: security ID, quantity, market price.")

        quantity = number(parts[1])
        market_price = number(parts[2])
        if not parts[0] or quantity is None or quantity < 0:
            raise ValueError("Holding needs a security ID and non-negative quantity.")
        if market_price is None or market_price <= 0:
            raise ValueError("Holding market price must be a positive number.")
        holdings.append((parts[0], quantity, market_price))

    return {
        "cash_balance": cash,
        "restricted_securities": restricted_securities,
        "max_position_pct": max_pct / Decimal("100"),
        "current_holdings": holdings,
    }


def check_trade(trade, portfolios):
    action = (trade.get("action") or "").strip().lower()
    quantity = number(trade.get("quantity", ""))
    price = number(trade.get("price", ""))
    if quantity is None or price is None or quantity <= 0 or price <= 0:
        return "Rejected", "Invalid trade data."
    if action not in ("buy", "sell"):
        return "Rejected", "Invalid trade data."

    portfolio_id = trade["portfolio_id"].strip()
    if portfolio_id not in portfolios:
        raise ValueError(f"No portfolio data was entered for {portfolio_id!r}.")

    portfolio = portfolios[portfolio_id]
    security_id = trade["security_id"].strip()
    if security_id in portfolio["restricted_securities"]:
        return "Rejected", "Security is restricted for this portfolio."

    holdings = portfolio["current_holdings"]
    held_quantity = sum(
        (qty for held_id, qty, _ in holdings if held_id == security_id),
        Decimal("0"),
    )

    if action == "sell":
        if held_quantity < quantity:
            return "Rejected", "Insufficient holdings to sell."
        return "Approved", "Passed all checks."

    cost = quantity * price
    if cost > portfolio["cash_balance"]:
        return "Rejected", "Insufficient cash for this buy order."

    other_holdings_value = sum(
        (
            qty * market_price
            for held_id, qty, market_price in holdings
            if held_id != security_id
        ),
        Decimal("0"),
    )
    post_trade_cash = portfolio["cash_balance"] - cost
    security_value = (held_quantity + quantity) * price
    total_value = post_trade_cash + security_value + other_holdings_value
    position_pct = security_value / total_value

    if position_pct > portfolio["max_position_pct"]:
        return (
            "Needs Manual Sign-off",
            "Exceeds maximum position concentration — requires approval.",
        )
    return "Approved", "Passed all checks."


def main():
    try:
        with TRADES_FILE.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            required = {
                "portfolio_id",
                "security_id",
                "action",
                "quantity",
                "price",
                "security_type",
            }
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise ValueError("The trades CSV is missing required columns.")
            fieldnames = reader.fieldnames
            trades = list(reader)

        portfolio_ids = sorted({trade["portfolio_id"].strip() for trade in trades})
        print(f"Found {len(portfolio_ids)} portfolios: {', '.join(portfolio_ids)}")

        portfolios = {}
        for portfolio_id in portfolio_ids:
            portfolios[portfolio_id] = enter_portfolio_data(portfolio_id)

        results = []
        for trade in trades:
            decision, reason = check_trade(trade, portfolios)
            results.append({**trade, "decision": decision, "reason": reason})

        with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file, fieldnames=[*fieldnames, "decision", "reason"]
            )
            writer.writeheader()
            writer.writerows(results)

        print(f"\nDone. Results saved to {OUTPUT_FILE}.")
        return 0
    except (OSError, ValueError, KeyError, TypeError, csv.Error, EOFError) as error:
        print(f"Error: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
