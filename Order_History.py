from collections import defaultdict
from alice_blue import AliceBlue

USERNAME = "912455"
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"

def get_alice():
    with open(TOKEN_FILE) as f:
        return AliceBlue(username=USERNAME, session_id=f.read().strip())

alice = get_alice()

raw_trades = alice.get_trade_book()

trades_by_order = defaultdict(list)

for t in raw_trades:
    trades_by_order[t["Nstordno"]].append(t)

clean_trades = []

for order_no, fills in trades_by_order.items():
    # sort fills by time just to be safe
    fills.sort(key=lambda x: x["FillId"])

    first = fills[0]
    last = max(fills, key=lambda x: int(x["Filledqty"]))

    executed_qty = int(last["Filledqty"])
    avg_price = float(last["AvgPrice"])

    clean_trades.append({
        "date": first["Filldate"],
        "time": first["Filltime"],
        "symbol": first["Tsym"],
        "side": "BUY" if first["Trantype"] == "B" else "SELL",
        "quantity": executed_qty,
        "avg_price": avg_price,
        "exchange": first["Exchange"]
    })

for t in sorted(clean_trades, key=lambda x: (x["date"], x["time"])):
    print(
        f"{t['date']} {t['time']} | "
        f"{t['symbol']} | "
        f"{t['side']} | "
        f"Lots: {t['quantity']} | "
        f"Avg: {t['avg_price']} | "
        f"{t['exchange']}"
    )
