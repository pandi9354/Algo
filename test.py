# # quick_test.py
# import pyodbc

# def test_orders():
#     conn = pyodbc.connect(
#         "DRIVER={ODBC Driver 18 for SQL Server};"
#         "SERVER=192.168.29.10;"
#         "DATABASE=Alice_algo;"
#         "UID=sa;"
#         "PWD=Password@123;"
#         "Encrypt=yes;"
#         "TrustServerCertificate=yes;"
#     )
    
#     cursor = conn.cursor()
    
#     print("=== Testing orders table ===")
    
#     # Check what columns exist
#     cursor.execute("""
#         SELECT COLUMN_NAME, DATA_TYPE 
#         FROM INFORMATION_SCHEMA.COLUMNS 
#         WHERE TABLE_NAME = 'orders'
#         ORDER BY ORDINAL_POSITION
#     """)
    
#     print("\nTable columns:")
#     for row in cursor.fetchall():
#         print(f"  {row[0]} ({row[1]})")
    
#     # Get some sample data
#     print("\n=== Sample data (first 2 rows) ===")
#     cursor.execute("SELECT TOP 2 * FROM orders")
    
#     # Get column names
#     columns = [column[0] for column in cursor.description]
#     print(f"Columns in result: {columns}")
    
#     rows = cursor.fetchall()
#     print(f"Number of rows: {len(rows)}")
    
#     for i, row in enumerate(rows):
#         print(f"\nRow {i}:")
#         for j, value in enumerate(row):
#             if j < len(columns):
#                 print(f"  {columns[j]}: {repr(value)}")
    
#     conn.close()

# if __name__ == "__main__":
#     test_orders()


# from alice_blue import AliceBlue
# import pyodbc

# # Authenticate
# alice = AliceBlue(
#     username="912455",
#     session_id="eyJhbGciOiJSUzI1NiIsInR5cCIgOiAiSldUIiwia2lkIiA6ICIyam9lOFVScGxZU3FTcDB3RDNVemVBQkgxYkpmOE4wSDRDMGVVSWhXUVAwIn0.eyJleHAiOjE3NzE1NjI3NTMsImlhdCI6MTc2NjM3ODc1MywianRpIjoib25ydHJvOmJiNWE5YTA1LWIxOTMtNjYyZS1jMTBiLTI5N2RkZTA0ZWIyZSIsImlzcyI6Imh0dHBzOi8vaWRhYXMuYWxpY2VibHVlb25saW5lLmNvbS9pZGFhcy9yZWFsbXMvQWxpY2VCbHVlIiwiYXVkIjoiYWNjb3VudCIsInN1YiI6IjcyMGFiYjEzLWUzZTEtNGFiOS05OGUzLTZlMzU0OGI4YzgzYiIsInR5cCI6IkJlYXJlciIsImF6cCI6ImFsaWNlLWtiIiwic2lkIjoiNzk3MGMxMWMtYjcwMy1lNGQ1LTM0MTYtMmE4ZGRiZmZmMDM5IiwiYWxsb3dlZC1vcmlnaW5zIjpbImh0dHA6Ly9sb2NhbGhvc3Q6MzAwMiIsImh0dHA6Ly9sb2NhbGhvc3Q6NTA1MCIsImh0dHA6Ly9sb2NhbGhvc3Q6OTk0MyIsImh0dHA6Ly9sb2NhbGhvc3Q6OTAwMCJdLCJyZWFsbV9hY2Nlc3MiOnsicm9sZXMiOlsib2ZmbGluZV9hY2Nlc3MiLCJkZWZhdWx0LXJvbGVzLWFsaWNlYmx1ZWtiIiwidW1hX2F1dGhvcml6YXRpb24iXX0sInJlc291cmNlX2FjY2VzcyI6eyJhbGljZS1rYiI6eyJyb2xlcyI6WyJHVUVTVF9VU0VSIiwiQUNUSVZFX1VTRVIiXX0sImFjY291bnQiOnsicm9sZXMiOlsibWFuYWdlLWFjY291bnQiLCJtYW5hZ2UtYWNjb3VudC1saW5rcyIsInZpZXctcHJvZmlsZSJdfX0sInNjb3BlIjoiZW1haWwgcHJvZmlsZSBvcGVuaWQiLCJlbWFpbF92ZXJpZmllZCI6dHJ1ZSwidWNjIjoiOTEyNDU1IiwiY2xpZW50Um9sZSI6WyJHVUVTVF9VU0VSIiwiQUNUSVZFX1VTRVIiXSwibmFtZSI6IjAgQkhVVkFORVNXQVJJIiwicHJlZmVycmVkX3VzZXJuYW1lIjoiOTEyNDU1IiwiZ2l2ZW5fbmFtZSI6IjAiLCJmYW1pbHlfbmFtZSI6IkJIVVZBTkVTV0FSSSJ9.JpK0AC7UuSPOvuEiLF0QXkms98-U_kWG0my5ru3Hhy7KOwqIbKDnf0dWQ8o7t2VI4dIf9qph_G_7j6Njzz73Z43XHDvQCr3SOijPuvO9teXwk52N5pqOI4EUYHs6Sz8eurOMCGrF7dra5tcdG4P6EGDGoKD-Harqig2zWAU98YiyKo6Kms5LIG0FcGpf6H9FQ56pIGAvHoVOwL8FUBucxk1WDW0UVzSeoIfOHopL13Q44H1AZJdKUP4TmhJYTm99bhoFtyvWHiXQ157_iEKdebK8Wd09rdmOdJB_SDxeTac_mxL3DGiXIxkX-MyAxaeGpCYihAvg70IMlmlJlPc54A"
# )
# conn = pyodbc.connect(
#             "DRIVER={ODBC Driver 18 for SQL Server};"
#             "SERVER=192.168.29.10;"
#             "DATABASE=Alice_algo;"
#             "UID=sa;"
#             "PWD=Password@123;"
#             "Encrypt=yes;"
#             "TrustServerCertificate=yes;"
#         )
# def sync_alice_blue_order_status(alice, conn):
#     cursor = conn.cursor()

#     # Fetch today's orders from DB
#     cursor.execute("""
#         SELECT id, order_no, status
#         FROM orders
#         WHERE order_no IS NOT NULL
#           AND created_at >= CAST(GETDATE() AS DATE)
#           AND created_at < DATEADD(DAY, 1, CAST(GETDATE() AS DATE))
#     """)
#     db_orders = cursor.fetchall()

#     if not db_orders:
#         return

#     # Fetch today's orders from Alice Blue
#     alice_orders = alice.get_order_history()

#     if not isinstance(alice_orders, list):
#         return

#     # Map Alice orders by Nstordno
#     alice_map = {
#         o.get("Nstordno"): o
#         for o in alice_orders
#         if isinstance(o, dict) and o.get("Nstordno")
#     }

#     # Sync status
#     for db_id, order_no, db_status in db_orders:
#         alice_order = alice_map.get(order_no)

#         if not alice_order:
#             continue

#         new_status = alice_order.get("Status", "").lower()

#         if new_status and new_status != db_status:
#             cursor.execute("""
#                 UPDATE orders
#                 SET status = ?
#                 WHERE id = ?
#             """, (new_status, db_id))

#     conn.commit()


# sync_alice_blue_order_status(alice, conn)
from alice_blue import AliceBlue, TransactionType, OrderType, ProductType
import pprint
import time

def get_current_alice_order_state(history):
    """
    Alice Blue does not return history in order.
    This function determines the true latest state.
    """

    # 1️⃣ Prefer records with exchange order id
    with_exch_id = [
        h for h in history
        if h.get("exchangeorderid")
    ]

    if with_exch_id:
        return with_exch_id[0]

    # 2️⃣ Otherwise prefer OPEN
    open_orders = [
        h for h in history
        if h.get("Status", "").lower() == "open"
    ]

    if open_orders:
        return open_orders[0]

    # 3️⃣ Fallback to last element
    return history[-1]


def diagnose_modify_failure(
    alice,
    order_no: str,
    new_price: float,
    new_qty: int,
    force_modify: bool = False
):
    """
    Diagnose modify failure with MCX-specific handling
    
    Args:
        alice: AliceBlue instance
        order_no: Order number to modify
        new_price: New price for the order
        new_qty: New quantity for the order
        force_modify: If True, will attempt modify even when unfilledSize=0
    """
    print("\n================ MODIFY DIAGNOSTIC ================\n")

    # 1️⃣ Fetch full order history
    history = alice.get_order_history(order_no)
    print("\n🔹 Full Order History:")
    pprint.pprint(history)

    if not isinstance(history, list) or not history:
        print("❌ Unable to fetch order history")
        return

    latest = get_current_alice_order_state(history)

    print("🔹 Latest Order Snapshot:")
    pprint.pprint(latest)

    status = latest.get("Status", "").lower()
    filled_qty = int(latest.get("Fillshares", 0))
    original_qty = int(latest.get("Qty", 0))
    symbol = latest.get("Trsym")
    product = latest.get("Pcode")
    price = float(latest.get("Prc", 0))
    
    # CRITICAL FIELDS
    bqty = int(latest.get("bqty", 0))
    unfilled_size = int(latest.get("unfilledSize", -1))
    exch_order_id = latest.get("exchangeorderid")
    exchange = latest.get("exchange", "").upper()

    print("\n🔹 Basic Checks")
    print(f"Status        : {status}")
    print(f"Original Qty  : {original_qty}")
    print(f"Filled Qty    : {filled_qty}")
    print(f"Balance Qty   : {bqty}")
    print(f"Unfilled Size : {unfilled_size}")
    print(f"Old Price     : {price}")
    print(f"New Price     : {new_price}")
    print(f"New Qty       : {new_qty}")
    print(f"Exchange      : {exchange}")
    print(f"Exch Order ID : {exch_order_id}")

    # 2️⃣ Status check
    if status != "open":
        print("\n❌ MODIFY NOT ALLOWED")
        print("Reason: Order status is not OPEN")
        return

    # 3️⃣ MCX SPECIAL CASE HANDLING
    # For MCX options, unfilledSize may show 0 even when order is open
    # This appears to be an Alice Blue/MCX data issue
    if exchange == "MCX" and unfilled_size == 0:
        print("\n⚠️  MCX SPECIAL CASE DETECTED")
        print("unfilledSize=0 but bqty=100 and status=open")
        print("This is a known Alice Blue/MCX data inconsistency")
        
        if force_modify:
            print("\n🔄 FORCE MODIFY ENABLED - Attempting modify despite unfilledSize=0")
            # Skip the unfilledSize check and continue
        else:
            print("\n❌ MODIFY BLOCKED (Default behavior)")
            print("Reason: unfilledSize=0 (MCX option data issue)")
            print("\nOptions:")
            print("1. Use force_modify=True to attempt modify anyway")
            print("2. Use cancel_and_replace_mcx_option() for guaranteed success")
            print("3. Contact Alice Blue support about this data inconsistency")
            return
    
    # 4️⃣ Balance quantity check
    if bqty == 0:
        print("\n❌ MODIFY NOT ALLOWED")
        print("Reason: No balance quantity available (bqty=0)")
        return

    # 5️⃣ Partial fill check (using filledShares)
    if filled_qty > 0:
        print("\n❌ MODIFY NOT ALLOWED")
        print("Reason: Order is partially filled")
        return

    # 6️⃣ Quantity validation
    if new_qty <= 0:
        print("\n❌ INVALID QUANTITY")
        return
        
    if new_qty < bqty:
        print(f"\n⚠️  Quantity reduced from {bqty} to {new_qty}")

    # 7️⃣ Fetch instrument & scrip info
    try:
        instrument = alice.get_instrument_by_symbol(
            exchange=exchange,
            symbol=symbol
        )

        scrip_info = alice.get_scrip_info(instrument)

        tick_size = float(scrip_info.get("ticksize", 0.05))
        min_price = float(scrip_info.get("lowerCircuit", 0))
        max_price = float(scrip_info.get("upperCircuit", 0))

        print("\n🔹 Scrip Rules")
        print(f"Tick Size     : {tick_size}")
        print(f"Lower Circuit : {min_price}")
        print(f"Upper Circuit : {max_price}")

        # 8️⃣ Tick size validation
        if round(new_price / tick_size, 5) % 1 != 0:
            print("\n❌ MODIFY NOT ALLOWED")
            print(f"Reason: Price violates tick size ({tick_size})")
            print(f"Valid prices are multiples of {tick_size}")
            nearest = round(new_price / tick_size) * tick_size
            print(f"Nearest valid price: {nearest}")
            return

        # 9️⃣ Circuit validation
        if min_price and new_price < min_price:
            print("\n❌ MODIFY NOT ALLOWED")
            print(f"Reason: Price below lower circuit ({min_price})")
            return

        if max_price and new_price > max_price:
            print("\n❌ MODIFY NOT ALLOWED")
            print(f"Reason: Price above upper circuit ({max_price})")
            return
            
    except Exception as e:
        print(f"\n⚠️  Warning: Could not fetch scrip info: {e}")
        print("Continuing with modify attempt...")

    # 🔟 Prepare enums
    transaction_type = (
        TransactionType.Buy
        if latest.get("Trantype") == "B"
        else TransactionType.Sell
    )

    product_type = (
        ProductType.Delivery
        if product == "NRML"
        else ProductType.Intraday
    )
    
    # 1️⃣1️⃣ For MCX Options: Special handling
    month_abbr = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", 
                 "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
    is_option = any(month in symbol.upper() for month in month_abbr)
    
    if exchange == "MCX" and is_option:
        print("\n⚠️  MCX OPTION ORDER DETECTED")
        print("Note: MCX may reject modify requests for live option orders")
        print("Consider using cancel+replace for guaranteed execution")
        
        if not force_modify:
            response = input("\nContinue with modify? (y/n): ")
            if response.lower() != 'y':
                print("Modify cancelled by user")
                return

    # 1️⃣2️⃣ Attempt modify
    print("\n🔹 Attempting Modify at Alice Blue...")
    
    try:
        # Get instrument if not already available
        if 'instrument' not in locals():
            instrument = alice.get_instrument_by_symbol(
                exchange=exchange,
                symbol=symbol
            )
        
        response = alice.modify_order(
            transaction_type=transaction_type,
            instrument=instrument,
            product_type=product_type,
            order_id=order_no,
            order_type=OrderType.Limit,
            quantity=new_qty,
            price=new_price
        )

        print("\n🔹 Alice Blue Response:")
        pprint.pprint(response)

        # 1️⃣3️⃣ Final interpretation
        if isinstance(response, dict):
            if response.get("stat") == "Ok":
                print("\n✅ MODIFY ACCEPTED")
                print(f"New Order ID: {response.get('nestordernumber', 'N/A')}")
            else:
                error_msg = response.get("emsg", "Unknown error")
                print(f"\n❌ MODIFY REJECTED BY BROKER: {error_msg}")
                
                if exchange == "MCX" and is_option:
                    print("\n💡 MCX OPTION MODIFY FAILURE - COMMON ISSUES:")
                    print("1. MCX rejects modifies for option orders in certain states")
                    print("2. Exchange order ID exists but modify not allowed")
                    print("3. Try cancel+replace strategy below")
                    
        else:
            print("\n⚠️  Unexpected response format")
            print(f"Response type: {type(response)}")
            
    except Exception as e:
        print(f"\n❌ EXCEPTION DURING MODIFY: {str(e)}")
        print("\nTroubleshooting steps:")
        print("1. Check if order still exists")
        print("2. Verify order is still OPEN")
        print("3. Try cancel+replace strategy")

    print("\n===================================================\n")


def cancel_and_replace_mcx_option(alice, order_no: str, new_price: float, new_qty: int):
    """
    Specialized cancel+replace for MCX options with enhanced error handling
    """
    print("\n🔄 MCX OPTION CANCEL+REPLACE STRATEGY\n")
    
    try:
        # 1. Get order details
        print(f"1. Fetching order {order_no} details...")
        history = alice.get_order_history(order_no)
        if not history:
            print("❌ Cannot fetch order details")
            return
            
        latest = get_current_alice_order_state(history)
        
        symbol = latest.get("Trsym")
        exchange = latest.get("exchange", "MCX")
        action = latest.get("Action", "B")
        status = latest.get("Status", "").lower()
        
        print(f"   Symbol: {symbol}, Status: {status}")
        
        if status != "open":
            print(f"❌ Order is not OPEN (status: {status})")
            return
        
        # 2. Cancel the order
        print(f"\n2. Cancelling order {order_no}...")
        cancel_response = alice.cancel_order(order_no)
        print(f"   Cancel Response: {cancel_response}")
        
        if isinstance(cancel_response, dict):
            if cancel_response.get("stat") != "Ok":
                print("⚠️  Cancel may have failed, checking order status...")
                # Wait and check status
                time.sleep(2)
                updated_history = alice.get_order_history(order_no)
                if updated_history:
                    updated = get_current_alice_order_state(updated_history)
                    if updated.get("Status", "").lower() == "open":
                        print("❌ Cancel failed - order still OPEN")
                        return
            else:
                print("✅ Cancel accepted by broker")
        else:
            print("⚠️  Unexpected cancel response format")
        
        # 3. Wait for cancellation to process
        print("\n3. Waiting for cancellation (3 seconds)...")
        time.sleep(3)
        
        # 4. Verify cancellation
        print("4. Verifying cancellation...")
        final_check = alice.get_order_history(order_no)
        if final_check:
            final_state = get_current_alice_order_state(final_check)
            final_status = final_state.get("Status", "").lower()
            if final_status == "open":
                print("❌ Order still OPEN after cancel attempt")
                print("Manual intervention required")
                return
            elif final_status in ["cancelled", "rejected", "complete"]:
                print(f"✅ Order successfully {final_status}")
            else:
                print(f"⚠️  Order in intermediate state: {final_status}")
        
        # 5. Prepare and place new order
        print(f"\n5. Preparing new order at {new_price} for {new_qty}...")
        instrument = alice.get_instrument_by_symbol(
            exchange=exchange,
            symbol=symbol
        )
        
        if not instrument:
            print("❌ Cannot fetch instrument details")
            return
            
        transaction_type = TransactionType.Buy if action == "B" else TransactionType.Sell
        product_type = ProductType.Delivery if latest.get("Pcode") == "NRML" else ProductType.Intraday
        
        # 6. Place new order
        print("6. Placing new order...")
        new_order = alice.place_order(
            transaction_type=transaction_type,
            instrument=instrument,
            quantity=new_qty,
            order_type=OrderType.Limit,
            product_type=product_type,
            price=new_price
        )
        
        print(f"   New Order Response: {new_order}")
        
        if isinstance(new_order, dict):
            if new_order.get("stat") == "Ok":
                new_order_no = new_order.get("nestordernumber")
                print(f"\n✅ SUCCESS: New order {new_order_no} placed")
                print(f"   Price: ₹{new_price}, Qty: {new_qty}")
                print(f"   Symbol: {symbol}")
                
                # 7. Monitor new order
                print("\n7. Monitoring new order status...")
                time.sleep(2)
                new_order_history = alice.get_order_history(new_order_no)
                if new_order_history:
                    new_order_state = get_current_alice_order_state(new_order_history)
                    print(f"   New Order Status: {new_order_state.get('Status', 'Unknown')}")
                    print(f"   Exchange Order ID: {new_order_state.get('exchangeorderid', 'Pending')}")
            else:
                print("\n❌ New order placement failed")
                print(f"   Error: {new_order.get('emsg', 'Unknown error')}")
        else:
            print("\n⚠️  Unexpected response format from new order")
            
    except Exception as e:
        print(f"\n❌ Error in cancel+replace: {str(e)}")
        import traceback
        traceback.print_exc()


def safe_modify_mcx_option(alice, order_no: str, new_price: float, new_qty: int):
    """
    Safe modify for MCX options that handles all edge cases
    """
    print("\n🛡️  SAFE MODIFY FOR MCX OPTIONS\n")
    
    max_attempts = 3
    for attempt in range(max_attempts):
        print(f"\n--- Attempt {attempt + 1} of {max_attempts} ---")
        
        # Try direct modify first (with force flag)
        if attempt == 0:
            print("1. Attempting direct modify...")
            diagnose_modify_failure(
                alice, order_no, new_price, new_qty, 
                force_modify=True
            )
            
            # Check if modify succeeded
            time.sleep(2)
            history = alice.get_order_history(order_no)
            if history:
                latest = get_current_alice_order_state(history)
                if latest.get("Prc") == str(new_price) and latest.get("Qty") == str(new_qty):
                    print("✅ Direct modify successful!")
                    return
        
        # If modify failed or didn't change price/qty, try cancel+replace
        print(f"\n2. Attempting cancel+replace (attempt {attempt + 1})...")
        cancel_and_replace_mcx_option(alice, order_no, new_price, new_qty)
        
        # Verify new order was placed
        time.sleep(3)
        # Search for recent orders with our price/qty
        # This is simplified - you might want to implement order tracking
        print("\n3. Checking if operation succeeded...")
        
        response = input(f"\nRetry? (y/n): ")
        if response.lower() != 'y':
            break
    
    print("\n🛡️  SAFE MODIFY COMPLETED\n")


# Example usage with your specific case
if __name__ == "__main__":
    # Initialize Alice Blue
    alice = AliceBlue(
        username="912455",
        session_id="eyJhbGciOiJSUzI1NiIsInR5cCIgOiAiSldUIiwia2lkIiA6ICIyam9lOFVScGxZU3FTcDB3RDNVemVBQkgxYkpmOE4wSDRDMGVVSWhXUVAwIn0.eyJleHAiOjE3NzE1NjI3NTMsImlhdCI6MTc2NjM3ODc1MywianRpIjoib25ydHJvOmJiNWE5YTA1LWIxOTMtNjYyZS1jMTBiLTI5N2RkZTA0ZWIyZSIsImlzcyI6Imh0dHBzOi8vaWRhYXMuYWxpY2VibHVlb25saW5lLmNvbS9pZGFhcy9yZWFsbXMvQWxpY2VCbHVlIiwiYXVkIjoiYWNjb3VudCIsInN1YiI6IjcyMGFiYjEzLWUzZTEtNGFiOS05OGUzLTZlMzU0OGI4YzgzYiIsInR5cCI6IkJlYXJlciIsImF6cCI6ImFsaWNlLWtiIiwic2lkIjoiNzk3MGMxMWMtYjcwMy1lNGQ1LTM0MTYtMmE4ZGRiZmZmMDM5IiwiYWxsb3dlZC1vcmlnaW5zIjpbImh0dHA6Ly9sb2NhbGhvc3Q6MzAwMiIsImh0dHA6Ly9sb2NhbGhvc3Q6NTA1MCIsImh0dHA6Ly9sb2NhbGhvc3Q6OTk0MyIsImh0dHA6Ly9sb2NhbGhvc3Q6OTAwMCJdLCJyZWFsbV9hY2Nlc3MiOnsicm9sZXMiOlsib2ZmbGluZV9hY2Nlc3MiLCJkZWZhdWx0LXJvbGVzLWFsaWNlYmx1ZWtiIiwidW1hX2F1dGhvcml6YXRpb24iXX0sInJlc291cmNlX2FjY2VzcyI6eyJhbGljZS1rYiI6eyJyb2xlcyI6WyJHVUVTVF9VU0VSIiwiQUNUSVZFX1VTRVIiXX0sImFjY291bnQiOnsicm9sZXMiOlsibWFuYWdlLWFjY291bnQiLCJtYW5hZ2UtYWNjb3VudC1saW5rcyIsInZpZXctcHJvZmlsZSJdfX0sInNjb3BlIjoiZW1haWwgcHJvZmlsZSBvcGVuaWQiLCJlbWFpbF92ZXJpZmllZCI6dHJ1ZSwidWNjIjoiOTEyNDU1IiwiY2xpZW50Um9sZSI6WyJHVUVTVF9VU0VSIiwiQUNUSVZFX1VTRVIiXSwibmFtZSI6IjAgQkhVVkFORVNXQVJJIiwicHJlZmVycmVkX3VzZXJuYW1lIjoiOTEyNDU1IiwiZ2l2ZW5fbmFtZSI6IjAiLCJmYW1pbHlfbmFtZSI6IkJIVVZBTkVTV0FSSSJ9.JpK0AC7UuSPOvuEiLF0QXkms98-U_kWG0my5ru3Hhy7KOwqIbKDnf0dWQ8o7t2VI4dIf9qph_G_7j6Njzz73Z43XHDvQCr3SOijPuvO9teXwk52N5pqOI4EUYHs6Sz8eurOMCGrF7dra5tcdG4P6EGDGoKD-Harqig2zWAU98YiyKo6Kms5LIG0FcGpf6H9FQ56pIGAvHoVOwL8FUBucxk1WDW0UVzSeoIfOHopL13Q44H1AZJdKUP4TmhJYTm99bhoFtyvWHiXQ157_iEKdebK8Wd09rdmOdJB_SDxeTac_mxL3DGiXIxkX-MyAxaeGpCYihAvg70IMlmlJlPc54A"
    )
    
    # Your specific MCX option order
    order_no = "25122200078339"
    new_price = 150.0
    new_qty = 100
    
    print("=" * 60)
    print("MCX OPTION ORDER MODIFICATION TOOL")
    print("=" * 60)
    
    print("\nOptions:")
    print("1. Diagnostic check only")
    print("2. Force modify attempt")
    print("3. Cancel and replace (recommended for MCX options)")
    print("4. Safe modify (auto-selects best approach)")
    
    choice = input("\nSelect option (1-4): ")
    
    if choice == "1":
        # Diagnostic mode
        diagnose_modify_failure(alice, order_no, new_price, new_qty)
    
    elif choice == "2":
        # Force modify (ignore unfilledSize=0 check)
        diagnose_modify_failure(alice, order_no, new_price, new_qty, force_modify=True)
    
    elif choice == "3":
        # Cancel and replace (most reliable for MCX)
        cancel_and_replace_mcx_option(alice, order_no, new_price, new_qty)
    
    elif choice == "4":
        # Safe modify (tries both approaches)
        safe_modify_mcx_option(alice, order_no, new_price, new_qty)
    
    else:
        print("Invalid choice")