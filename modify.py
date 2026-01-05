from alice_blue import AliceBlue , ProductType, OrderType, TransactionType

with open("access_token_912455.txt", "r") as f:
    session_id = f.read().strip()   # VERY IMPORTANT

alice = AliceBlue(
    username="912455",
    session_id=session_id
)
order_no = 25122900028528
old_qty = 1
instrument = alice.get_instrument_by_symbol('MCX', 'CRUDEOIL14JAN26C5100')
product_type = ProductType.Normal


lot_size = int(instrument.lot_size)

broker_quantity = int(old_qty) * lot_size  # 1 × 100 = 100

response = alice.modify_order(
    transaction_type=TransactionType.Buy,
    instrument=instrument,
    product_type=product_type,   # ✅ MCX correct
    order_id=str(order_no),
    order_type=OrderType.Limit,
    quantity=broker_quantity,           # ✅ 100
    price=170.0
)

print(response)
