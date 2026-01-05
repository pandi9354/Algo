import json
from alice_blue import AliceBlue

USER_ID = "1886855"
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_1886855.txt"

def read_access_token():
    with open(TOKEN_FILE, "r") as f:
        return f.read().strip()

token = read_access_token()
alice = AliceBlue(username=USER_ID, session_id=token)

margin = alice.get_balance()  # returns a LIST

# margin[0] is the first (and usually only) segment summary
cash_available = float(margin[0]["cashmarginavailable"])
used_margin = float(cash_available/2)

print("Cash Margin Available:", cash_available)
print("Used Margin (50%):", used_margin)
qty = 100
primeum = float(input("Enter margin required per unit: "))
required_margin_per_lot = int(qty * primeum)  # Example margin required per lot
Lots_to_trade = int(used_margin / required_margin_per_lot)  # Assuming each lot is worth 100,000
print("Lots to Trade:", Lots_to_trade)