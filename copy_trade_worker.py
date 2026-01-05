"""
copy_trade_worker.py
Copy-trade worker: mirror main account trades into a client account.

Prereqs:
- alice_blue SDK installed and working
- valid session tokens saved at TOKEN_FILE paths for each account
- test on demo before live run
"""

import time
import logging
from alice_blue import AliceBlue, TransactionType, OrderType, ProductType

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

# ---------- CONFIG ----------
MAIN_USER = "912455"
MAIN_TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"

CLIENT_USER = "1886855"
CLIENT_TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_1886855.txt"

# allocation percentage of available cash margin to use for each new trade on client
ALLOCATION_PER_TRADE = 0.50   # 50% per your requirement

# Poll interval seconds
POLL_INTERVAL = 10

# Safety: maximum lots per trade (limit for accidental huge orders)
MAX_LOTS_PER_TRADE = 10

# Choose which position type to watch (NET or DAY). NET will reflect overnight positions.
POSITION_RET = "NET"
# ----------------------------

def read_access_token(path):
    with open(path, "r") as f:
        return f.read().strip()

def make_client(user_id, token_file):
    token = read_access_token(token_file)
    print(f"Created AliceBlue client for user {user_id}")
    # print(f"Using token: {token}")
    return AliceBlue(username=user_id, session_id=token)

def parse_netqty(p):
    # Try to parse Netqty field robustly
    n = p.get("Netqty") or p.get("netqty") or p.get("NetQty") or "0"
    try:
        return int(float(n))
    except Exception:
        return 0

def get_positions_map(alice):
    """
    Returns dict mapping instrument token or Tsym -> position dict for faster lookup.
    We use 'Tsym' when available; fallback to token string.
    """
    pos_list = alice.get_netwise_positions()  # this returns either list or {'stat':...}
    # Some versions return dict with 'stat': 'Not_Ok' and emsg; handle gracefully
    if not pos_list:
        return {}
    if isinstance(pos_list, dict):
        # if 'stat' present and Ok, possibly data under 'data' or returns single dict
        if pos_list.get("stat") and pos_list.get("stat").lower() != "ok":
            return {}
        # try to standardize
        if "data" in pos_list:
            pos_list = pos_list["data"]
        else:
            # single dict
            pos_list = [pos_list]

    pos_map = {}
    for p in pos_list:
        # keys: Tsym (trading symbol), token field maybe "Token" or "token", instrument token numeric
        tsym = p.get("Tsym") or p.get("tsym") or p.get("trading_symbol") or None
        token = p.get("Token") or p.get("token") or p.get("symbol_id") or None
        key = tsym if tsym else str(token)
        pos_map[key] = p
    return pos_map

def compute_crude_margin_per_lot(p):
    """
    Crude Oil only:
    1 lot = 100 qty
    Margin estimate = LTP * 100
    """
    try:
        ltp = p.get("LTP")
        if not ltp:
            return None
        return float(ltp) * 100
    except Exception:
        return None



def compute_lots(available_cash, margin_per_lot, allocation_pct):
    """
    Compute integer lots to place:
        allocation = available_cash * allocation_pct
        lots = floor(allocation / margin_per_lot)
    Cap to MAX_LOTS_PER_TRADE
    """
    if margin_per_lot is None or margin_per_lot <= 0:
        return 0
    allocation = float(available_cash) * float(allocation_pct)
    lots = int(allocation // margin_per_lot)
    if lots > MAX_LOTS_PER_TRADE:
        lots = MAX_LOTS_PER_TRADE
    return max(0, lots)

def safe_lot_size(instrument):
    try:
        return int(float(instrument.lot_size))
    except:
        return 1


def ensure_multiple_of_lot(qty, lot_size):
    """ Convert qty (units) to nearest valid multiple of lot_size (round down) """
    if lot_size <= 0:
        return qty
    # qty is expected in units (e.g., 100 for one lot). Ensure multiples of lot_size.
    # If user passed number of lots, caller should multiply by lot_size.
    if qty % lot_size == 0:
        return qty
    # reduce to nearest lower multiple
    return (qty // lot_size) * lot_size

def opposite_transaction(txn):
    return TransactionType.Sell if txn == TransactionType.Buy else TransactionType.Buy

def place_limit_order_for_instrument(alice_client, instrument, side, lots, price):
    lot_size = safe_lot_size(instrument)
    quantity_units = int(lot_size * lots)
    quantity_units = ensure_multiple_of_lot(quantity_units, lot_size)

    # 🔍 DEBUG LOG — PLACE IT HERE
    logging.info(
        f"DEBUG → lots={lots}, lot_size={lot_size}, "
        f"quantity_units={quantity_units}, price={price}"
    )

    disclosed_qty = quantity_units
    if quantity_units <= 0:
        raise ValueError("Computed quantity is zero after enforcing lot size multiples.")

    logging.info(
        f"Placing {side.name} LIMIT order: "
        f"symbol={instrument.symbol}, qty={quantity_units}, price={price}"
    )

    resp = alice_client.place_order(
        transaction_type=side,
        instrument=instrument,
        quantity=lots,
        order_type=OrderType.Limit,
        product_type=ProductType.Delivery,
        price=float(price),
        trigger_price=None,
        disclosed_quantity=disclosed_qty
    )
    return resp


def close_position_on_client(alice_client, instrument, client_pos):
    """
    Create an order to close client position by placing an opposite order for the net quantity.
    """
    netqty = parse_netqty(client_pos)
    if netqty == 0:
        return None
    # determine side: if client netqty > 0 means client is net BUY; to close, SELL same qty
    side = TransactionType.Sell if netqty > 0 else TransactionType.Buy
    qty_to_close = abs(netqty)
    # Ensure multiple of lot
    lot_size = safe_lot_size(instrument)
    qty_to_close = ensure_multiple_of_lot(qty_to_close, lot_size)
    if qty_to_close <= 0:
        logging.warning("Client position qty not multiple of lot; skipping forced close.")
        return None
    # Use market/limit? For safety, use LIMIT at current LTP (could be improved)
    # We'll use price = current LTP if available from client_pos or instrument
    price = client_pos.get("LTP") or client_pos.get("Sellavgprc") or client_pos.get("Buyavgprc") or None
    if price is None:
        price = float(input(f"Enter limit price to close {instrument.symbol} qty {qty_to_close}: "))
    # convert qty_to_close in units -> lots
    lots = qty_to_close // lot_size
    return place_limit_order_for_instrument(alice_client, instrument, side, lots, float(price))

def sync_once(main_alice, client_alice, allocation_pct=ALLOCATION_PER_TRADE):
    """
    One cycle of sync:
    - Fetch main positions map
    - Fetch client positions map
    - For each open main position -> ensure client has that (if not place scaled order)
    - For each client open position that main does not have (main closed) -> close client
    """
    logging.info("Fetching positions from main and client accounts...")
    main_map = get_positions_map(main_alice)
    client_map = get_positions_map(client_alice)


    # Build mapping key sets by Tsym primarily
    main_keys = set(main_map.keys())
    client_keys = set(client_map.keys())
    print(f"Main positions: {main_keys}, Client positions: {client_keys}")

    # 1) Handle openings: main has open position, client doesn't (or qty 0)
    for key in main_keys:
        mp = main_map[key]
        main_net = parse_netqty(mp)
        if main_net == 0:
            continue  # main has no open exposure for this symbol
        # determine client's existing qty
        cp = client_map.get(key)
        client_net = parse_netqty(cp) if cp else 0

        if client_net == 0:
            # Place new order on client scaled to allocation_pct
            # get instrument object from client_alice to ensure instrument details for that user
            tsym = mp.get("Tsym") or key
            try:
                instrument = client_alice.get_instrument_by_symbol(mp.get("Exchange") or "MCX", tsym)
            except Exception as e:
                # try using main alice to get instrument (fallback)
                logging.warning(f"Could not get instrument using client SDK for {tsym}, trying main SDK: {e}")
                instrument = main_alice.get_instrument_by_symbol(mp.get("Exchange") or "MCX", tsym)

            if not instrument:
                logging.error(f"Unable to resolve instrument for {tsym}; skipping.")
                continue

            # Estimate margin per lot
            margin_per_lot = compute_crude_margin_per_lot(mp)
            if margin_per_lot is None:
                logging.info("LTP not available; cannot calculate crude margin per lot. Skipping.")
                continue


            # Get client free cash margin
            margin_info = client_alice.get_balance()
            # margin_info is a list with dicts; find ALL or first
            if isinstance(margin_info, list) and len(margin_info) > 0:
                cash_available = float(margin_info[0].get("cashmarginavailable", 0))
            elif isinstance(margin_info, dict):
                cash_available = float(margin_info.get("cashmarginavailable", 0))
            else:
                cash_available = 0.0

            lots = compute_lots(cash_available, margin_per_lot, allocation_pct)

            logging.info(
                f"DEBUG → cash={cash_available}, allocation={allocation_pct}, "
                f"margin_per_lot={margin_per_lot}, computed_lots={lots}"
            )

            if lots <= 0:
                logging.info(
                    f"Not enough margin for {instrument.symbol}. "
                    f"available={cash_available}, margin_per_lot={margin_per_lot}"
                )
                continue


            # But also ensure we don't exceed main position size: scale to main lots if needed
            # Determine main lots (main_net might already be in units; convert to lots)
            main_lot_size = safe_lot_size(instrument)
            main_lots = abs(main_net) // int(main_lot_size)
            if main_lots <= 0:
                main_lots = 1
            # final lots to place is min(main_lots, lots)
            lots_to_place = min(main_lots, lots)
            if lots_to_place <= 0:
                continue

            # Determine side
            side = TransactionType.Buy if main_net > 0 else TransactionType.Sell

            # Price: use LTP if available else Buyavgprc/Sellavgprc
            try:
                price = float(mp.get("LTP") or mp.get("Buyavgprc") or mp.get("Sellavgprc") or 0)
            except Exception:
                price = 0.0

            # For limit safety, try to round price to 2 decimals
            if price <= 0:
                logging.warning(f"No sensible price found for {instrument.symbol}, require user input. Skipping.")
                continue

            try:
                resp = place_limit_order_for_instrument(client_alice, instrument, side, lots, price)
                logging.info(f"Placed order for client: resp={resp}")
                
            except Exception as e:
                logging.exception(f"Failed to place order on client for {instrument.symbol}: {e}")
                

    # 2) Handle closings: client has open pos but main doesn't -> close client
    for key in client_keys:
        cp = client_map[key]
        client_net = parse_netqty(cp)
        main_pos = main_map.get(key)
        main_net = parse_netqty(main_pos) if main_pos else 0
        if client_net != 0 and main_net == 0:
            # Need to close client position
            tsym = cp.get("Tsym") or key
            try:
                instrument = client_alice.get_instrument_by_symbol(cp.get("Exchange") or "MCX", tsym)
            except Exception:
                instrument = main_alice.get_instrument_by_symbol(cp.get("Exchange") or "MCX", tsym)

            if not instrument:
                logging.error(f"Unable to resolve instrument for closing {tsym}; skipping.")
                continue

            try:
                resp = close_position_on_client(client_alice, instrument, cp)
                logging.info(f"Placed closing order for client: resp={resp}")
            except Exception as e:
                logging.exception(f"Failed to close client position for {tsym}: {e}")

def main_loop():
    main_alice = make_client(MAIN_USER, MAIN_TOKEN_FILE)
    client_alice = make_client(CLIENT_USER, CLIENT_TOKEN_FILE)

    # instrument = client_alice.get_instrument_by_symbol("MCX", "CRUDEOIL16DEC25C5200")
    # lot_size = safe_lot_size(instrument)
    # print(f"Instrument: {instrument}, Lot Size: {lot_size}")

    logging.info("Starting copy-trade worker.")
    while True:
        try:
            sync_once(main_alice, client_alice, allocation_pct=ALLOCATION_PER_TRADE)
        except Exception as e:
            logging.exception(f"Error in sync cycle: {e}")
        time.sleep(POLL_INTERVAL)

if __name__ == "__main__":
    main_loop()
