
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

# File paths
FOLDER = Path(__file__).resolve().parent
TRADES_FILE = FOLDER / "trades_test.csv"
OUTPUT_FILE = FOLDER / "trade_decisions.csv"


# Convert input into a valid number
def get_number(value):
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


# Enter portfolio reference data
def get_portfolio_data(portfolio_id):
    print(f"\nEnter reference data for {portfolio_id}")

    cash = get_number(input("Cash balance: "))
    if cash is None or cash < 0:
        raise ValueError("Invalid cash balance.")

    max_pct = get_number(input("Maximum position percentage (e.g. 25): "))
    if max_pct is None or not 0 <= max_pct <= 100:
        raise ValueError("Position percentage must be between 0 and 100.")

    restricted = input("Restricted securities (comma-separated): ")
    restricted = [s.strip() for s in restricted.split(",") if s.strip()]

    holdings = []
    print("Enter holdings: security_id, quantity, market_price")
    print("Example: AAPL, 10, 150")
    print("Press Enter when finished.")

    while True:
        line = input("Holding: ").strip()

        if not line:
            break

        parts = [x.strip() for x in line.split(",")]

        if len(parts) != 3:
            raise ValueError("Enter security_id, quantity, market_price.")

        security_id = parts[0]
        quantity = get_number(parts[1])
        price = get_number(parts[2])

        if not security_id or quantity is None or quantity < 0:
            raise ValueError("Invalid holding quantity or security ID.")

        if price is None or price <= 0:
            raise ValueError("Market price must be positive.")

        holdings.append((security_id, quantity, price))

    return {
        "cash": cash,
        "max_pct": max_pct / Decimal("100"),
        "restricted": restricted,
        "holdings": holdings
    }


# Check each trade against compliance rules
def check_trade(trade, portfolios):

    action = (trade.get("action") or "").strip().lower()
    quantity = get_number(trade.get("quantity", ""))
    price = get_number(trade.get("price", ""))

    # Step 1: Validate trade
    if quantity is None or price is None or quantity <= 0 or price <= 0:
        return "Rejected", "Invalid trade data."

    if action not in ("buy", "sell"):
        return "Rejected", "Invalid trade data."

    portfolio_id = (trade.get("portfolio_id") or "").strip()
    security_id = (trade.get("security_id") or "").strip()

    if not portfolio_id or not security_id:
        return "Rejected", "Invalid trade data."

    if portfolio_id not in portfolios:
        raise ValueError(f"Missing reference data for {portfolio_id}")

    portfolio = portfolios[portfolio_id]

    # Step 2: Restricted security check
    if security_id in portfolio["restricted"]:
        return "Rejected", "Security is restricted for this portfolio."

    holdings = portfolio["holdings"]

    # Calculate existing quantity of this security
    held_quantity = sum(
        (qty for sid, qty, market_price in holdings if sid == security_id),
        Decimal("0")
    )

    # Step 3: Sell check
    if action == "sell":
        if held_quantity < quantity:
            return "Rejected", "Insufficient holdings to sell."

        return "Approved", "Passed all checks."

    # Step 4: Buy affordability check
    cost = quantity * price

    if cost > portfolio["cash"]:
        return "Rejected", "Insufficient cash for this buy order."

    # Step 5: Position concentration check
    post_trade_cash = portfolio["cash"] - cost

    post_trade_quantity = held_quantity + quantity

    security_value = post_trade_quantity * price

    other_holdings_value = sum(
        (
            qty * market_price
            for sid, qty, market_price in holdings
            if sid != security_id
        ),
        Decimal("0")
    )

    total_value = (
        post_trade_cash + security_value + other_holdings_value
    )

    position_pct = security_value / total_value

    if position_pct > portfolio["max_pct"]:
        return (
            "Needs Manual Sign-off",
            "Exceeds maximum position concentration — requires approval."
        )

    # Step 6: All checks passed
    return "Approved", "Passed all checks."


# Main program
def main():

    with TRADES_FILE.open(newline="", encoding="utf-8-sig") as file:

        reader = csv.DictReader(file)
        trades = list(reader)

        required = {
            "portfolio_id", "security_id", "action",
            "quantity", "price", "security_type"
        }

        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("Missing required columns in trades CSV.")

        fieldnames = reader.fieldnames

    # Find all unique portfolios
    portfolio_ids = sorted({
        (trade.get("portfolio_id") or "").strip()
        for trade in trades
        if (trade.get("portfolio_id") or "").strip()
    })

    print("Portfolios found:", portfolio_ids)

    # Collect reference data for each portfolio
    portfolios = {}

    for portfolio_id in portfolio_ids:
        portfolios[portfolio_id] = get_portfolio_data(portfolio_id)

    # Process trades
    results = []

    for trade in trades:
        decision, reason = check_trade(trade, portfolios)

        results.append({
            **trade,
            "decision": decision,
            "reason": reason
        })

    # Save results
    with OUTPUT_FILE.open("w", newline="", encoding="utf-8") as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames + ["decision", "reason"]
        )

        writer.writeheader()
        writer.writerows(results)

    print("\nTrade checking completed!")
    print("Output saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, csv.Error, EOFError) as error:
        print("Error:", error)
