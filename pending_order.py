from alice_blue import AliceBlue, TransactionType, OrderType, ProductType
from datetime import datetime
import logging
import json

# ---------------- CONFIG ----------------
USER_ID = "912455"
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"
PENDING_ORDERS_FILE = "pending_orders.json"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
# ---------------------------------------


# ---------- JSON HELPERS ----------
def load_pending_orders():
    try:
        with open(PENDING_ORDERS_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_pending_orders(orders):
    with open(PENDING_ORDERS_FILE, "w") as f:
        json.dump(orders, f, indent=2)


# ---------- AUTH ----------
def read_access_token():
    with open(TOKEN_FILE, "r") as f:
        return f.read().strip()


def make_client():
    token = read_access_token()
    return AliceBlue(username=USER_ID, session_id=token)


# ---------- ORDER FUNCTION ----------
def place_limit_order_for_instrument(alice_client, instrument, side, lots, price):
    """
    Places a LIMIT order and stores it in JSON as PENDING
    """

    lot_size = int(instrument.lot_size)
    quantity_units = lots * lot_size

    # ---- DUPLICATE CHECK ----
    pending_orders = load_pending_orders()
    for o in pending_orders:
        if o["symbol"] == instrument.symbol and o["status"] == "PENDING":
            logging.info("Pending order already exists. Skipping new order.")
            return None

    logging.info(
        f"Placing LIMIT order → symbol={instrument.symbol}, "
        f"side={side.name}, lots={lots}, qty={quantity_units}, price={price}"
    )

    # ---- PLACE ORDER (FIXED QUANTITY) ----
    resp = alice_client.place_order(
        transaction_type=side,
        instrument=instrument,
        quantity=1,   # ✅ FIX
        order_type=OrderType.Limit,
        product_type=ProductType.Delivery,
        price=float(price),
        trigger_price=None,
        disclosed_quantity=quantity_units
    )

    # ---- NORMALIZE RESPONSE ----
    if isinstance(resp, list) and len(resp) > 0:
        resp_data = resp[0]
    elif isinstance(resp, dict):
        resp_data = resp
    else:
        resp_data = {}

    order_id = resp_data.get("NOrdNo") or resp_data.get("order_id")

    # ---- STORE ORDER ----
    order_record = {
        "order_id": order_id,
        "symbol": instrument.symbol,
        "exchange": instrument.exchange,
        "side": side.name,
        "price": float(price),
        "quantity": quantity_units,
        "lots": lots,
        "status": "PENDING",
        "timestamp": datetime.now().isoformat()
    }

    pending_orders.append(order_record)
    save_pending_orders(pending_orders)

    logging.info(f"Stored pending order in JSON: {order_record}")
    return resp
def get_order_status(alice_client, order_id):
    """
    Fetch live order status from Alice Blue using order_id
    """
    try:
        orders = alice_client.get_order_history()

        # Normalize response
        if isinstance(orders, dict) and "data" in orders:
            orders = orders["data"]

        if not isinstance(orders, list):
            logging.error("Unexpected order history format")
            return None

        for o in orders:
            if str(o.get("NOrdNo")) == str(order_id):
                return o.get("Status")

        logging.warning(f"Order ID {order_id} not found in order history")
        return None

    except Exception as e:
        logging.exception(f"Failed to fetch order status: {e}")
        return None



# ---------- EXAMPLE USAGE ----------
if __name__ == "__main__":
    alice = make_client()

    # Example: CRUDE OIL
    instrument = alice.get_instrument_by_symbol("MCX", "CRUDEOIL16DEC25C5200")

    # place_limit_order_for_instrument(
    #     alice_client=alice,
    #     instrument=instrument,
    #     side=TransactionType.Buy,
    #     lots=1,
    #     price=72
    # )
    # Example: Check order status
    order_status = get_order_status(alice, "25121500110827")
    print(f"Order Status: {order_status}")
