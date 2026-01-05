from alice_blue import AliceBlue, TransactionType, OrderType, ProductType

USER_ID = "912455"
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"

def read_access_token():
    with open(TOKEN_FILE, "r") as f:
        return f.read().strip()

session_id = read_access_token()

alice = AliceBlue(username=USER_ID, session_id=session_id)

# Instrument (MCX Crude Oil PE)
instrument = alice.get_instrument_by_symbol("MCX", "CRUDEOIL16DEC25P5300")
print(instrument)

limit_price = 115.00
qty=int(input("Enter quantity: "))
disqty = qty*100
order = alice.place_order(
    transaction_type = TransactionType.Buy,
    instrument = instrument,
    quantity =qty,
    order_type = OrderType.Limit,
    product_type = ProductType.Delivery, 
    price = float(limit_price),
    trigger_price = None,
    disclosed_quantity = disqty   # IMPORTANT FIX
)

print("ORDER RESPONSE:", order)
