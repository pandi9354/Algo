import datetime
import pandas as pd
import os
from alice_blue import AliceBlue, TransactionType, OrderType, ProductType

# Read your session ID from the token file
TOKEN_FILE = r"D:\Desktop\ismail_muthu\access_token_912455.txt"

def download_crudeoil_instruments():
    print("Reading session ID...")
    
    # Read your session ID from the file
    with open(TOKEN_FILE, 'r') as f:
        session_id = f.read().strip()
    
    # Extract username from session ID if needed
    # Usually format is "username session_token"
    parts = session_id.split()
    if len(parts) >= 2:
        username = parts[0]  # First part is username
        session_token = parts[1]  # Second part is session token
    else:
        username = "912455"  # You need to set this
        session_token = session_id
    
    print(f"Username: {username}")
    print(f"Session token length: {len(session_token)}")
    
    # Initialize AliceBlue object with your library
    # Note: Your library expects username and session_id
    try:
        alice = AliceBlue(username=username, session_id=session_token, 
                          master_contracts_to_download=["MCX"])
        
        print("Successfully connected to AliceBlue API")
        
        # Get master contract for MCX
        mcx_contracts = alice.get_master_contract("MCX")
        
        # Convert to DataFrame
        instruments_list = []
        for symbol, instrument in mcx_contracts.items():
            instruments_list.append({
                'exchange': instrument.exchange,
                'token': instrument.token,
                'symbol': instrument.symbol,
                'name': instrument.name,
                'expiry': instrument.expiry,
                'lot_size': instrument.lot_size
            })
        
        df = pd.DataFrame(instruments_list)
        
        print(f"Total MCX instruments: {len(df)}")
        
        # Filter for CRUDEOIL instruments
        crudeoil_df = df[
            df["symbol"].str.contains("CRUDEOIL", case=False, na=False)
        ].copy()
        
        if crudeoil_df.empty:
            print("No CRUDEOIL instruments found. Available symbols:")
            print(df["symbol"].unique()[:20])  # Show first 20 symbols
            # Try searching differently
            crudeoil_df = df[
                df["name"].str.contains("CRUDE", case=False, na=False)
            ].copy()
        
        if crudeoil_df.empty:
            print("Still no CRUDEOIL found. Showing all MCX instruments:")
            print(df[['symbol', 'name', 'expiry']].head(20))
            return
        
        # Sort by expiry if available
        if 'expiry' in crudeoil_df.columns:
            crudeoil_df["expiry"] = pd.to_datetime(crudeoil_df["expiry"], errors="coerce")
            crudeoil_df = crudeoil_df.sort_values("expiry")
        
        # Save to Excel
        OUTPUT_XLSX = "crudeoil_instruments.xlsx"
        crudeoil_df.to_excel(OUTPUT_XLSX, index=False)
        
        print(f" CRUDEOIL instruments saved to: {OUTPUT_XLSX}")
        print(f"Total CRUDEOIL contracts: {len(crudeoil_df)}")
        
        # Show sample
        print("\nFirst few CRUDEOIL contracts:")
        print(crudeoil_df[['symbol', 'token', 'lot_size', 'expiry']].head())
        
        return alice  # Return the alice object if you need to use it further
        
    except Exception as e:
        print(f" ERROR: {e}")
        import traceback
        traceback.print_exc()

# Alternative method using search
def search_crudeoil_instruments():
    """Alternative method to search for CRUDEOIL instruments"""
    with open(TOKEN_FILE, 'r') as f:
        session_id = f.read().strip()
    
    parts = session_id.split()
    if len(parts) >= 2:
        username = parts[0]
        session_token = parts[1]
    else:
        username = "912455"
        session_token = session_id
    
    alice = AliceBlue(username=username, session_id=session_token, 
                      master_contracts_to_download=["MCX"])
    
    # Search for CRUDEOIL instruments
    crude_instruments = alice.search_instruments("MCX", "CRUDEOIL")
    
    if crude_instruments:
        print(f"Found {len(crude_instruments)} CRUDEOIL instruments:")
        for instr in crude_instruments[:10]:  # Show first 10
            print(f"  {instr.symbol} - Token: {instr.token} - Expiry: {instr.expiry}")
        
        # Save to DataFrame
        df = pd.DataFrame([{
            'exchange': i.exchange,
            'token': i.token,
            'symbol': i.symbol,
            'name': i.name,
            'expiry': i.expiry,
            'lot_size': i.lot_size
        } for i in crude_instruments])
        
        df.to_excel("crudeoil_search_results.xlsx", index=False)
        print(f"\nSaved to crudeoil_search_results.xlsx")
    else:
        print("No CRUDEOIL instruments found via search")

if __name__ == "__main__":
    # Try the main method first
    alice_obj = download_crudeoil_instruments()
    
    # If that doesn't work, try the search method
    if alice_obj is None:
        print("\nTrying alternative search method...")
        search_crudeoil_instruments()