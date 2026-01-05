from alice_blue import AliceBlue

# ---------- CONFIG ----------
USERNAME = "912455"
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"

# ---------- AUTH ----------
def get_alice():
    with open(TOKEN_FILE, "r") as f:
        token = f.read().strip()
    return AliceBlue(username=USERNAME, session_id=token)

alice = get_alice()

# ---------- GET LTP ----------
symbol = alice.get_instrument_by_symbol(
    exchange="MCX",
    symbol="CRUDEOILM14JAN26C6350"
)

ltp_data = alice.get_scrip_info(symbol)

ltp = float(ltp_data["Ltp"])

print("LTP:", ltp)
