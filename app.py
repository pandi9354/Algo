from flask import Flask, render_template, request, redirect, url_for, flash, session,Blueprint,jsonify
import pyodbc
from werkzeug.security import generate_password_hash, check_password_hash
from flask import jsonify
from datetime import datetime,timedelta
import subprocess
import sys
import threading
import os
import pandas as pd
from alice_blue import AliceBlue, TransactionType, OrderType, ProductType
import logging
import traceback

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

app = Flask(__name__)
app.secret_key = "secret123"
script_lock = threading.Lock()

PYTHON_EXE = sys.executable
SCRIPT_PATH = r"D:\Desktop\ismail_muthu\instrumentdata.py"
INSTRUMENT_TIME_FILE = r"D:\Desktop\ismail_muthu\instrumentdatatime.txt"
INSTRUMENT_EXCEL = r"D:\Desktop\ismail_muthu\crudeoil_instruments.xlsx"
ACCESS_TOKEN_SCRIPT = r"D:\Desktop\ismail_muthu\access_token.py"
CLIENT_ACCOUNT_MAP = {
    4: {
        "username": "912455",
        "token_file": r"D:\Desktop\ismail_muthu\access_token_912455.txt"
    },
    5: {
        "username": "1886855",
        "token_file": r"D:\Desktop\ismail_muthu\access_token_1886855.txt"
    }
}

def get_db_connection():
    """Create and return a database connection"""
    try:
        conn = pyodbc.connect(
            "DRIVER={ODBC Driver 18 for SQL Server};"
            "SERVER=192.168.29.10;"
            "DATABASE=Alice_algo;"
            "UID=sa;"
            "PWD=Password@123;"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
        )
        return conn
    except Exception as e:
        logging.error(f"Database connection error: {e}")
        raise


def resolve_expiry(expiry_type):
    now = datetime.now()

    if expiry_type == "TODAY":
        return now.replace(hour=23, minute=59, second=59)
    elif expiry_type == "WEEK":
        return now + timedelta(days=7)
    elif expiry_type == "MONTH":
        return now + timedelta(days=30)
    elif expiry_type == "PERMANENT":
        return None
    else:
        return None


def sync_alice_blue_order_status(alice, conn):
  
    cursor = conn.cursor()

    # Fetch today's orders from DB
    cursor.execute("""
        SELECT id, order_no, status
        FROM orders
        WHERE order_no IS NOT NULL
          AND created_at >= CAST(GETDATE() AS DATE)
          AND created_at < DATEADD(DAY, 1, CAST(GETDATE() AS DATE))
    """)
    db_orders = cursor.fetchall()

    if not db_orders:
        return

    # Fetch today's orders from Alice Blue
    alice_orders = alice.get_order_history()

    if not isinstance(alice_orders, list):
        return

    # Map Alice orders by Nstordno
    alice_map = {
        o.get("Nstordno"): o
        for o in alice_orders
        if isinstance(o, dict) and o.get("Nstordno")
    }

    # Sync status
    for db_id, order_no, db_status in db_orders:
        alice_order = alice_map.get(order_no)

        if not alice_order:
            continue

        new_status = alice_order.get("Status", "").lower()

        if new_status and new_status != db_status:
            cursor.execute("""
                UPDATE orders
                SET status = ?
                WHERE id = ?
            """, (new_status, db_id))

    conn.commit()

def get_alice_client_by_client_id(client_id) -> AliceBlue:
    try:
        client_id = int(client_id)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid client_id type: {client_id}")

    account = CLIENT_ACCOUNT_MAP.get(client_id)
    if not account:
        raise ValueError(f"Invalid client_id: {client_id}")

    with open(account["token_file"], "r") as f:
        session_id = f.read().strip()

    return AliceBlue(
        username=account["username"],
        session_id=session_id,
        master_contracts_to_download=["MCX"]
    )

# ==================== ORDERS ENDPOINTS ====================

@app.route('/api/orders', methods=['GET'])
def get_orders():
    """Fetch today's orders with live Alice Blue status sync"""
    try:
        # 1️⃣ AUTH CHECK
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({
                'success': False,
                'message': 'User not authenticated'
            }), 401

        conn = get_db_connection()
        cursor = conn.cursor()

# 2️⃣ FIND DISTINCT CLIENT IDS FOR TODAY
        cursor.execute("""
            SELECT DISTINCT client_id
            FROM orders
            WHERE user_id = ?
              AND created_at >= CAST(GETDATE() AS DATE)
              AND created_at < DATEADD(DAY, 1, CAST(GETDATE() AS DATE))
        """, (user_id,))
        client_ids = [row[0] for row in cursor.fetchall() if row[0]]

        # 3️⃣ SYNC EACH CLIENT WITH ALICE BLUE
        for client_id in client_ids:
            try:
                alice = get_alice_client_by_client_id(client_id)
                sync_alice_blue_order_status(alice, conn)
            except Exception as e:
                logging.error(f"Order sync failed for client {client_id}: {e}")

        # 4️⃣ QUERY PARAMS
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        status = request.args.get('status')
        symbol = request.args.get('symbol')
        order_type = request.args.get('order_type')
        offset = (page - 1) * limit

        # 5️⃣ BASE QUERY
        query = """
            SELECT 
                id, user_id, symbol, quantity, price,
                order_type, status, created_at,
                client_id, product, validity, order_no
            FROM orders
            WHERE user_id = ?
              AND created_at >= CAST(GETDATE() AS DATE)
              AND created_at < DATEADD(DAY, 1, CAST(GETDATE() AS DATE))
        """
        params = [user_id]

        if status:
            query += " AND status = ?"
            params.append(status)

        if symbol:
            query += " AND symbol LIKE ?"
            params.append(f"%{symbol}%")

        if order_type:
            query += " AND order_type = ?"
            params.append(order_type)

        query += " ORDER BY created_at DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
        params.extend([offset, limit])

        cursor.execute(query, tuple(params))
        rows = cursor.fetchall()
        column_names = [col[0] for col in cursor.description]

        # 6️⃣ COUNT QUERY
        count_query = """
            SELECT COUNT(*)
            FROM orders
            WHERE user_id = ?
              AND created_at >= CAST(GETDATE() AS DATE)
              AND created_at < DATEADD(DAY, 1, CAST(GETDATE() AS DATE))
        """
        count_params = [user_id]

        if status:
            count_query += " AND status = ?"
            count_params.append(status)

        if symbol:
            count_query += " AND symbol LIKE ?"
            count_params.append(f"%{symbol}%")

        if order_type:
            count_query += " AND order_type = ?"
            count_params.append(order_type)

        count_cursor = conn.cursor()
        count_cursor.execute(count_query, tuple(count_params))
        total_count = count_cursor.fetchone()[0]
        count_cursor.close()

        # 7️⃣ FORMAT RESPONSE
        orders_list = []
        for row in rows:
            order = dict(zip(column_names, row))
            orders_list.append({
                'id': order['id'],
                'user_id': order['user_id'],
                'symbol': order['symbol'],
                'quantity': int(order['quantity']),
                'price': float(order['price']) if order['price'] else None,
                'order_type': order['order_type'],
                'status': order['status'],
                'created_at': order['created_at'].isoformat(),
                'client_id': order['client_id'],
                'product': order['product'],
                'validity': order['validity'],
                'order_no': order['order_no']
            })

        cursor.close()
        conn.close()

        return jsonify({
            'success': True,
            'orders': orders_list,
            'pagination': {
                'page': page,
                'limit': limit,
                'total': total_count,
                'pages': (total_count + limit - 1) // limit
            }
        })

    except Exception as e:
        logging.error(f"Error in get_orders: {e}")
        logging.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': 'Server error'
        }), 500


@app.route('/api/trade-history', methods=['GET'])
def get_trade_history():
    """Get trade history for a specific client"""
    conn = None
    cursor = None

    try:
        # 1️⃣ Authentication
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'message': 'User not authenticated'}), 401

        # 2️⃣ Query params
        client_id = request.args.get('client_id')
        date_range = request.args.get('date_range', 'TODAY')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')

        if not client_id:
            return jsonify({'success': False, 'message': 'Client ID is required'}), 400

        # 3️⃣ Validate client
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name FROM clients WHERE id = ? AND user_id = ?",
            (client_id, user_id)
        )
        client = cursor.fetchone()

        if not client:
            return jsonify({'success': False, 'message': 'Client not found'}), 404

        client_name = client[1]

        # 4️⃣ Alice client
        alice = get_alice_client_by_client_id(int(client_id))

        # 5️⃣ Fetch trade book
        raw_trades = alice.get_trade_book()
        if not isinstance(raw_trades, list) or not raw_trades:
            return jsonify({
                'success': True,
                'trades': [],
                'summary': {'total_trades': 0, 'total_volume': 0, 'total_value': 0},
                'client_id': client_id,
                'client_name': client_name
            })

        # 6️⃣ Group by order number
        trades_by_order = {}

        for trade in raw_trades:
            if not isinstance(trade, dict):
                continue

            order_no = str(trade.get("Nstordno", "")).strip()
            if not order_no:
                continue

            filled_qty = int(float(trade.get("Filledqty", 0)))
            avg_price = float(trade.get("AvgPrice", 0))
            fill_id = int(trade.get("FillId", 0))

            if order_no not in trades_by_order:
                trades_by_order[order_no] = {
                    "fills": [],
                    "max_filled_qty": 0,
                    "last_fill": None,
                    "first_fill": trade
                }

            trades_by_order[order_no]["fills"].append(trade)

            # Track final executed quantity (cumulative)
            if filled_qty > trades_by_order[order_no]["max_filled_qty"]:
                trades_by_order[order_no]["max_filled_qty"] = filled_qty
                trades_by_order[order_no]["last_fill"] = trade

        # 7️⃣ Date filtering + formatting
        today = datetime.now().date()
        filtered_trades = []

        for order_no, data in trades_by_order.items():
            first = data["first_fill"]
            last = data["last_fill"]

            if not last:
                continue

            # Parse date
            fill_date_str = first.get("Filldate")
            try:
                fill_date = datetime.strptime(fill_date_str, "%d-%b-%Y").date()
            except Exception:
                fill_date = today

            # Date filter
            include = True
            if date_range == "TODAY":
                include = fill_date == today
            elif date_range == "WEEK":
                include = fill_date >= today - timedelta(days=7)
            elif date_range == "MONTH":
                include = fill_date >= today - timedelta(days=30)
            elif date_range == "CUSTOM" and start_date and end_date:
                start = datetime.strptime(start_date, "%Y-%m-%d").date()
                end = datetime.strptime(end_date, "%Y-%m-%d").date()
                include = start <= fill_date <= end

            if not include:
                continue

            executed_qty = data["max_filled_qty"]
            Qty = int(executed_qty) * 100  # Lot size assumed 100
            avg_price = float(last.get("AvgPrice", 0))
            trade_value = round(Qty * avg_price, 2)

            side = "BUY" if last.get("Trantype") == "B" else "SELL"

            product = last.get("Pcode", "")
            product = {"M": "MIS", "NR": "NRML", "C": "CNC"}.get(product, product)

            filtered_trades.append({
                "date": fill_date.strftime("%Y-%m-%d"),
                "time": last.get("Filltime", ""),
                "order_id": order_no,
                "symbol": last.get("Tsym", ""),
                "side": side,
                "quantity": Qty,
                "avg_price": avg_price,
                "exchange": last.get("Exchange", ""),
                "product": product,
                "fill_count": len(data["fills"]),
                "trade_value": trade_value
            })

        # 8️⃣ Sort newest first
        filtered_trades.sort(
            key=lambda x: (x["date"], x["time"]),
            reverse=True
        )

        # 9️⃣ Summary
        total_trades = len(filtered_trades)
        total_volume = sum(t["quantity"] for t in filtered_trades)
        total_value = sum(t["trade_value"] for t in filtered_trades)

        return jsonify({
            "success": True,
            "trades": filtered_trades,
            "summary": {
                "total_trades": total_trades,
                "total_volume": total_volume,
                "total_value": round(total_value, 2)
            },
            "client_id": client_id,
            "client_name": client_name,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logging.error(traceback.format_exc())
        return jsonify({'success': False, 'message': str(e)}), 500

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()



@app.route('/api/cancel-order/<int:order_id>', methods=['POST'])
def cancel_order(order_id):
    """Cancel an order at Alice Blue and update DB"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 401

        data = request.json or {}
        order_no = data.get('order_no')

        if not order_no:
            return jsonify({'success': False, 'message': 'order_no required'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()

        # Fetch order + client
        cursor.execute("""
            SELECT status, client_id
            FROM orders
            WHERE id = ? AND user_id = ?
        """, (order_id, user_id))
        row = cursor.fetchone()

        if not row:
            return jsonify({'success': False, 'message': 'Order not found'}), 404

        current_status, client_id = row
        current_status = current_status.lower()

        if current_status not in ['open', 'pending', 'placed', 'transit']:
            return jsonify({
                'success': False,
                'message': f'Order cannot be cancelled (status: {current_status})'
            }), 400

        # 🔥 CANCEL AT ALICE BLUE
        alice = get_alice_client_by_client_id(client_id)
        broker_response = alice.cancel_order(order_no)

        # Alice Blue returns list/dict – basic validation
        if isinstance(broker_response, dict) and broker_response.get('stat') != 'Ok':
            return jsonify({
                'success': False,
                'message': broker_response.get('emsg', 'Broker cancel failed')
            }), 400

        # ✅ UPDATE DB ONLY AFTER BROKER CONFIRMATION
        cursor.execute("""
            UPDATE orders
            SET status = 'cancelled'
            WHERE id = ?
        """, (order_id,))
        conn.commit()

        return jsonify({
            'success': True,
            'message': 'Order cancelled successfully',
            'broker_response': broker_response
        })

    except Exception as e:
        logging.error(f'Cancel order error: {e}')
        logging.error(traceback.format_exc())
        return jsonify({'success': False, 'message': 'Server error'}), 500

@app.route('/api/ltp', methods=['GET'])
def get_ltp_simple():
    """Simple LTP endpoint using Alice Blue API"""
    try:
        token = request.args.get('token')
        exchange = request.args.get('exchange', 'MCX')
        client_id = 4
        
        if not token:
            return jsonify({'success': False, 'message': 'Token is required'}), 400
        
        # Get user ID
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 401
        
        # Get any client
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, name FROM clients WHERE id = ? AND user_id = ?",
            (client_id, user_id)
        )
        client = cursor.fetchone()
        conn.close()
        
        if not client:
            return jsonify({'success': False, 'message': 'No client found'}), 404
        
        # Connect to Alice Blue
        alice = get_alice_client_by_client_id(client[0])
        
        # Get instrument and LTP
        try:
            instrument = alice.get_instrument_by_token(exchange, int(token))
            scrip_info = alice.get_scrip_info(instrument)
            
            # Extract LTP
            ltp = 0.0
            if scrip_info:
                ltp = float(scrip_info.get('LTP') or scrip_info.get('Ltp') or 0.0)
            
            return jsonify({
                'success': ltp > 0,
                'ltp': round(ltp, 2),
                'timestamp': datetime.now().isoformat()
            })
            
        except Exception as e:
            return jsonify({
                'success': False,
                'message': f'Failed to get LTP: {str(e)}'
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Server error: {str(e)}'
        }), 500

@app.route("/api/live-positions-dropdown", methods=["GET"])
def live_positions_dropdown():
    """Get positions formatted for dropdown (Symbol + Client ID)"""
    try:
        user_id = session.get("user_id")
        if not user_id:
            return jsonify({
                "success": False,
                "message": "User not authenticated"
            }), 401

        conn = get_db_connection()
        cursor = conn.cursor()

        # Get client names for better display
        cursor.execute("""
            SELECT id, name FROM clients WHERE user_id = ?
        """, (user_id,))
        
        clients = {row[0]: row[1] for row in cursor.fetchall()}
        client_ids = list(clients.keys())
        
        positions_for_dropdown = []

        for client_id in client_ids:
            try:
                alice = get_alice_client_by_client_id(client_id)
                positions = get_live_positions(alice)
                
                for p in positions:
                    positions_for_dropdown.append({
                        "value": p.get("symbol", ""),
                        "display": f"{p.get('symbol', '')} (Client: {clients.get(client_id, client_id)})",
                        "client_id": client_id,
                        "client_name": clients.get(client_id, ""),
                        "net_qty": p.get("net_qty", 0),
                        "side": p.get("side", ""),
                        "product": p.get("product", "")
                    })
                    
            except Exception as e:
                logging.error(f"Client {client_id} position error: {e}")
                continue

        cursor.close()
        conn.close()

        return jsonify({
            "success": True,
            "positions": positions_for_dropdown,
            "timestamp": datetime.now().isoformat()
        })

    except Exception as e:
        logging.error(traceback.format_exc())
        return jsonify({
            "success": False,
            "message": "Server error"
        }), 500

def get_live_positions(alice):
    """Return live positions based ONLY on Netqty"""
    live_positions = []

    try:
        positions = alice.get_netwise_positions()
        print(positions)

        if not isinstance(positions, list):
            return live_positions

        for p in positions:
            try:
                net_qty = int(p.get("Netqty", 0))

                # ✅ ONLY THIS CHECK
                if net_qty != 0:
                    live_positions.append({
                        "symbol": p.get("Tsym", ""),
                        "exchange": p.get("Exchange", ""),
                        "net_qty": net_qty,
                        "avg_price": float(p.get("Buyavgprc") or p.get("Sellavgprc") or 0),
                        "ltp": float(p.get("LTP") or 0),
                        "product": p.get("Pcode", ""),
                        "token": p.get("Token", ""),
                        "side": "BUY" if net_qty > 0 else "SELL",
                        "realized_pnl": float(p.get("realisedprofitloss", 0)),
                        "unrealized_pnl": float(p.get("unrealisedprofitloss", 0))
                    })

            except Exception as e:
                logging.error(f"Error processing position: {e}")

    except Exception as e:
        logging.error(f"Error in get_live_positions: {e}")

    return live_positions




@app.route('/api/order/<int:order_id>', methods=['GET'])
def get_order_details(order_id):
    """Get single order details"""
    try:
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({
                'success': False,
                'message': 'User not authenticated'
            }), 401
        
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    id, user_id, symbol, quantity, price, 
                    order_type, status, created_at, 
                    client_id, product, validity, order_no
                FROM orders 
                WHERE id = ? AND user_id = ?
            """, (order_id, user_id))
            
            order = cursor.fetchone()
            
            if not order:
                return jsonify({
                    'success': False,
                    'message': 'Order not found'
                }), 404
            
            # Get column names
            column_names = [column[0] for column in cursor.description]
            order_dict = {}
            for i, col_name in enumerate(column_names):
                order_dict[col_name] = order[i]
            
            return jsonify({
                'success': True,
                'order': {
                    'id': order_dict.get('id'),
                    'user_id': order_dict.get('user_id'),
                    'symbol': order_dict.get('symbol', ''),
                    'quantity': order_dict.get('quantity', 0),
                    'price': float(order_dict.get('price', 0)) if order_dict.get('price') else None,
                    'order_type': order_dict.get('order_type', ''),
                    'status': order_dict.get('status', ''),
                    'created_at': order_dict.get('created_at').isoformat() if order_dict.get('created_at') else None,
                    'client_id': order_dict.get('client_id'),
                    'product': order_dict.get('product', ''),
                    'validity': order_dict.get('validity', ''),
                    'order_no': order_dict.get('order_no', '')
                }
            })
            
        except Exception as e:
            logging.error(f"Database error in get_order_details: {str(e)}")
            return jsonify({
                'success': False,
                'message': f'Database error: {str(e)}'
            }), 500
            
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        
    except Exception as e:
        logging.error(f'Error in get_order_details endpoint: {str(e)}')
        return jsonify({
            'success': False,
            'message': f'Server error: {str(e)}'
        }), 500

@app.route("/api/instruments", methods=["GET"])
def get_instruments():
    search_term = request.args.get("search", "").upper().strip()
    
    df = pd.read_excel(INSTRUMENT_EXCEL)
    df.columns = df.columns.str.strip().str.lower()
    
    if search_term:
        # Search for partial match in the 'name' column
        df = df[df["name"].str.upper().str.contains(search_term, na=False)]
    
    # Return relevant columns
    data = (
        df[["exchange", "token", "symbol", "name", "expiry", "lot_size"]]
        .sort_values(["name", "expiry"])
        .to_dict(orient="records")
    )
    
    return jsonify(data)

@app.route("/api/alerts", methods=["POST"])
def create_alert():
    data = request.get_json()
    
    # Log incoming data for debugging
    print(f"Received alert data: {data}")
    
    required_fields = [
        "instrument_token",
        "instrument_name",
        "condition",
        "trigger_value",
        "expiry",
        "notifications"
    ]

    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({
                "success": False,
                "message": f"Missing field: {field}"
            }), 400

    # Get exchange from data or default to MCX
    exchange = data.get("exchange", "MCX")
    
    # Get trading_symbol from data, use instrument_name as fallback
    trading_symbol = data.get("trading_symbol", data.get("instrument_name", ""))
    
    # Notification flags
    notifications = data["notifications"]
    notify_in_app = 1 if "IN_APP" in notifications else 0
    notify_email = 1 if "EMAIL" in notifications else 0
    notify_sms = 1 if "SMS" in notifications else 0
    notify_whatsapp = 1 if "WHATSAPP" in notifications else 0

    expires_at = resolve_expiry(data["expiry"])

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO price_alerts (
                exchange,
                instrument_token,
                instrument_name,
                trading_symbol,
                condition_type,
                trigger_value,
                notify_in_app,
                notify_email,
                notify_sms,
                notify_whatsapp,
                expiry_type,
                expires_at,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            exchange,
            int(data["instrument_token"]),
            data["instrument_name"],
            trading_symbol,  # Use the trading_symbol from frontend
            data["condition"],
            float(data["trigger_value"]),
            notify_in_app,
            notify_email,
            notify_sms,
            notify_whatsapp,
            data["expiry"],
            expires_at,
            datetime.now()
        ))

        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Price alert created successfully"
        })

    except Exception as e:
        print(f"Error creating alert: {e}")  # Log the error
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route("/api/get-alerts", methods=["GET"])
def get_alerts():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                id,
                exchange,
                instrument_token,
                instrument_name,
                trading_symbol,
                condition_type,
                trigger_value,
                notify_in_app,
                notify_email,
                notify_sms,
                notify_whatsapp,
                expiry_type,
                expires_at,
                is_triggered,
                created_at
            FROM price_alerts
            WHERE expires_at > GETDATE()
            ORDER BY created_at DESC
        """)
        
        alerts = cursor.fetchall()
        cursor.close()
        conn.close()
        
        # Convert to list of dicts
        alerts_list = []
        for alert in alerts:
            alerts_list.append({
                "id": alert[0],
                "exchange": alert[1],
                "instrument_token": alert[2],
                "instrument_name": alert[3],
                "trading_symbol": alert[4],
                "condition_type": alert[5],
                "trigger_value": alert[6],
                "notify_in_app": bool(alert[7]),
                "notify_email": bool(alert[8]),
                "notify_sms": bool(alert[9]),
                "notify_whatsapp": bool(alert[10]),
                "expiry_type": alert[11],
                "expires_at": alert[12],
                "is_triggered": bool(alert[13]),
                "created_at": alert[14]
            })
        
        return jsonify({
            "success": True,
            "alerts": alerts_list
        })
        
    except Exception as e:
        print(f"Error fetching alerts: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route("/api/get-alert/<int:alert_id>", methods=["GET"])
def get_alert(alert_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                id,
                exchange,
                instrument_token,
                instrument_name,
                trading_symbol,
                condition_type,
                trigger_value,
                notify_in_app,
                notify_email,
                notify_sms,
                notify_whatsapp,
                expiry_type,
                expires_at,
                is_triggered,
                created_at
            FROM price_alerts
            WHERE id = ?
        """, (alert_id,))
        
        alert = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if not alert:
            return jsonify({
                "success": False,
                "message": "Alert not found"
            }), 404
        
        alert_dict = {
            "id": alert[0],
            "exchange": alert[1],
            "instrument_token": alert[2],
            "instrument_name": alert[3],
            "trading_symbol": alert[4],
            "condition_type": alert[5],
            "trigger_value": alert[6],
            "notify_in_app": bool(alert[7]),
            "notify_email": bool(alert[8]),
            "notify_sms": bool(alert[9]),
            "notify_whatsapp": bool(alert[10]),
            "expiry_type": alert[11],
            "expires_at": alert[12],
            "is_triggered": bool(alert[13]),
            "created_at": alert[14]
        }
        
        return jsonify({
            "success": True,
            "alert": alert_dict
        })
        
    except Exception as e:
        print(f"Error fetching alert: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route("/api/delete-alert/<int:alert_id>", methods=["DELETE"])
def delete_alert(alert_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM price_alerts WHERE id = ?", (alert_id,))
        conn.commit()
        
        affected_rows = cursor.rowcount
        cursor.close()
        conn.close()
        
        if affected_rows == 0:
            return jsonify({
                "success": False,
                "message": "Alert not found"
            }), 404
        
        return jsonify({
            "success": True,
            "message": "Alert deleted successfully"
        })
        
    except Exception as e:
        print(f"Error deleting alert: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route("/api/update-alert/<int:alert_id>", methods=["PUT"])
def update_alert(alert_id):
    data = request.get_json()
    
    required_fields = [
        "instrument_token",
        "instrument_name",
        "condition",
        "trigger_value",
        "expiry",
        "notifications"
    ]

    for field in required_fields:
        if field not in data or not data[field]:
            return jsonify({
                "success": False,
                "message": f"Missing field: {field}"
            }), 400

    # Get exchange from data or default to MCX
    exchange = data.get("exchange", "MCX")
    
    # Get trading_symbol from data, use instrument_name as fallback
    trading_symbol = data.get("trading_symbol", data.get("instrument_name", ""))
    
    # Notification flags
    notifications = data["notifications"]
    notify_in_app = 1 if "IN_APP" in notifications else 0
    notify_email = 1 if "EMAIL" in notifications else 0
    notify_sms = 1 if "SMS" in notifications else 0
    notify_whatsapp = 1 if "WHATSAPP" in notifications else 0

    expires_at = resolve_expiry(data["expiry"])

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE price_alerts SET
                exchange = ?,
                instrument_token = ?,
                instrument_name = ?,
                trading_symbol = ?,
                condition_type = ?,
                trigger_value = ?,
                notify_in_app = ?,
                notify_email = ?,
                notify_sms = ?,
                notify_whatsapp = ?,
                expiry_type = ?,
                expires_at = ?,
                updated_at = ?
            WHERE id = ?
        """, (
            exchange,
            int(data["instrument_token"]),
            data["instrument_name"],
            trading_symbol,
            data["condition"],
            float(data["trigger_value"]),
            notify_in_app,
            notify_email,
            notify_sms,
            notify_whatsapp,
            data["expiry"],
            expires_at,
            datetime.now(),
            alert_id
        ))

        conn.commit()
        affected_rows = cursor.rowcount
        cursor.close()
        conn.close()

        if affected_rows == 0:
            return jsonify({
                "success": False,
                "message": "Alert not found"
            }), 404

        return jsonify({
            "success": True,
            "message": "Alert updated successfully"
        })

    except Exception as e:
        print(f"Error updating alert: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route('/api/modify-order/<int:order_id>', methods=['POST'])
def modify_order(order_id):
    """Modify an order at Alice Blue and update DB"""
    step = "START"
    try:
        print("\n================ MODIFY ORDER START ================")
        print(f"Incoming request for order_id={order_id}")

        # -------------------------------------------------
        step = "AUTH_CHECK"
        user_id = session.get('user_id')
        print(f"[{step}] user_id from session:", user_id)

        if not user_id:
            print("[AUTH_CHECK] FAILED: No user_id in session")
            return jsonify({'success': False, 'message': 'Unauthorized'}), 401

        # -------------------------------------------------
        step = "READ_REQUEST"
        data = request.get_json() or {}
        new_price = data.get('price')
        new_quantity = data.get('quantity')

        print(f"[{step}] Raw request JSON:", data)
        print(f"[{step}] Parsed → price={new_price}, quantity={new_quantity}")

        if new_price is None and new_quantity is None:
            print("[READ_REQUEST] FAILED: No modifiable fields provided")
            return jsonify({
                'success': False,
                'message': 'No modification data provided'
            }), 400

        # -------------------------------------------------
        step = "DB_CONNECT"
        print(f"[{step}] Connecting to DB...")
        conn = get_db_connection()
        cursor = conn.cursor()
        print(f"[{step}] DB connection OK")

        # -------------------------------------------------
        step = "FETCH_ORDER"
        print(f"[{step}] Fetching order from DB...")
        cursor.execute("""
            SELECT 
                status, client_id, order_no, symbol,
                order_type, product, quantity, price
            FROM orders
            WHERE id = ? AND user_id = ?
        """, (order_id, user_id))

        row = cursor.fetchone()
        print(f"[{step}] DB row fetched:", row)

        if not row:
            print("[FETCH_ORDER] FAILED: Order not found")
            return jsonify({'success': False, 'message': 'Order not found'}), 404

        (
            status, client_id, order_no, symbol,
            db_order_type, product, old_qty, old_price
        ) = row

        print(f"""
        [{step}] Order Details:
            status      = {status}
            client_id  = {client_id}
            order_no   = {order_no}
            symbol     = {symbol}
            side       = {db_order_type}
            product    = {product}
            old_qty    = {old_qty}
            old_price  = {old_price}
        """)

        # -------------------------------------------------
        step = "STATUS_CHECK"
        print(f"[{step}] Checking order status...")
        if status.lower() != 'open':
            print(f"[STATUS_CHECK] FAILED: status={status}")
            return jsonify({
                'success': False,
                'message': f'Order cannot be modified (status: {status})'
            }), 400
        print(f"[{step}] Status OK")

        # -------------------------------------------------
        step = "ALICE_CLIENT"
        print(f"[{step}] Creating Alice client for client_id={client_id}")
        alice = get_alice_client_by_client_id(client_id)
        print(f"[{step}] Alice client created:", alice)

        # -------------------------------------------------
        step = "INSTRUMENT_LOOKUP"
        print(f"[{step}] Looking up instrument for symbol={symbol}")
        instrument = get_instrument_object(alice, symbol)
        print(f"[{step}] Instrument returned:", instrument)

        if not instrument:
            print("[INSTRUMENT_LOOKUP] FAILED: Instrument is None")
            return jsonify({
                'success': False,
                'message': 'Instrument lookup failed'
            }), 400

        # -------------------------------------------------
        step = "ENUM_MAPPING"
        transaction_type = (
            TransactionType.Buy
            if db_order_type.upper() == 'BUY'
            else TransactionType.Sell
        )

        order_type = OrderType.Limit
        product_type = ProductType.Delivery


        quantity = int(new_quantity) if new_quantity is not None else int(old_qty)
        price = float(new_price) if new_price is not None else float(old_price)

        print(f"""
        [{step}] Final payload to Alice:
            transaction_type = {transaction_type}
            order_type       = {order_type}
            product_type     = {product_type}
            order_id         = {order_no}
            quantity         = {quantity}
            price            = {price}
        """)

        # -------------------------------------------------
        step = "ALICE_MODIFY_CALL"
        print(f"[{step}] Calling alice.modify_order()")
        broker_response = alice.modify_order(
            transaction_type=transaction_type,
            instrument=instrument,
            product_type=product_type,
            order_id=str(order_no),
            order_type=order_type,
            quantity=100,
            price=price
        )

        print(f"[{step}] Raw Alice response:", broker_response)

        if not broker_response:
            print("[ALICE_MODIFY_CALL] FAILED: Empty response from Alice")
            return jsonify({
                'success': False,
                'message': 'Empty response from broker'
            }), 400

        if isinstance(broker_response, dict) and broker_response.get('stat') != 'Ok':
            print("[ALICE_MODIFY_CALL] FAILED:", broker_response)
            return jsonify({
                'success': False,
                'message': broker_response.get('emsg', 'Broker modify failed')
            }), 400

        print(f"[{step}] Modify accepted by Alice")

        # -------------------------------------------------
        step = "DB_UPDATE"
        print(f"[{step}] Updating DB with new values...")
        cursor.execute("""
            UPDATE orders
            SET price = ?, quantity = ?, updated_at = GETDATE()
            WHERE id = ?
        """, (price, quantity, order_id))

        conn.commit()
        print(f"[{step}] DB update committed")

        print("================ MODIFY ORDER SUCCESS ================\n")

        return jsonify({
            'success': True,
            'message': 'Order modified successfully',
            'broker_response': broker_response
        })

    except Exception as e:
        print("\n================ MODIFY ORDER ERROR ================")
        print(f"[ERROR] step={step}")
        print(traceback.format_exc())
        print("===================================================\n")

        return jsonify({
            'success': False,
            'message': f'Error at step: {step}'
        }), 500


# ==================== MARGIN ENDPOINTS ====================



@app.route('/api/margin-details', methods=['POST'])
def get_margin_details():
    try:
        data = request.get_json()
        client_ids = data.get('client_ids', [])
        refresh = data.get('refresh', False)
        
        if not client_ids:
            return jsonify({
                'clients': []
            })
        
        # If refresh is requested, fetch live data from Alice Blue
        if refresh:
            updated_clients = fetch_live_margin_details(client_ids)
        else:
            # Just get data from database
            updated_clients = []
        
        # Fetch margin details from database
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            # Use parameterized query for safety
            placeholders = ','.join('?' * len(client_ids))
            query = f"""
                SELECT 
                    id, 
                    name,
                    balance,
                    available_margin,
                    used_margin,
                    last_updated
                FROM clients 
                WHERE id IN ({placeholders})
                ORDER BY name
            """
            
            cursor.execute(query, client_ids)
            rows = cursor.fetchall()
            
            clients = []
            for row in rows:
                clients.append({
                    'id': row[0],
                    'name': row[1],
                    'balance': float(row[2] or 0),
                    'available_margin': float(row[3] or 0),
                    'used_margin': float(row[4] or 0),
                    'last_updated': row[5].strftime('%H:%M:%S') if row[5] else 'Never'
                })
            
            return jsonify({
                'clients': clients,
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'refreshed': refresh
            })
            
        except Exception as e:
            logging.error(f"Database error in get_margin_details: {str(e)}")
            return jsonify({
                'error': 'Failed to fetch margin details',
                'clients': []
            }), 500
            
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        
    except Exception as e:
        logging.error(f"Error in get_margin_details endpoint: {e}")
        return jsonify({
            'error': 'Failed to fetch margin details',
            'clients': []
        }), 500

def fetch_live_margin_details(client_ids):
    """
    Fetch live margin data from Alice Blue API and update database
    """
    updated_clients = []

    for client_id in client_ids:
        try:
            client_id = int(client_id)
            alice_client = get_alice_client_by_client_id(client_id)
            margin_info = alice_client.get_balance()

            if isinstance(margin_info, list) and margin_info:
                item = margin_info[0]
            elif isinstance(margin_info, dict):
                item = margin_info
            else:
                raise ValueError("Unexpected margin response format")

            # Get margin values
            balance = float(item.get("net", 0))
            cash_available = float(item.get("cashmarginavailable", 0))
            used_margin = float(item.get("cncMarginUsed", 0))

            conn = None
            cursor = None
            try:
                conn = get_db_connection()
                cursor = conn.cursor()

                cursor.execute("""
                    UPDATE clients 
                    SET 
                        balance = ?,
                        available_margin = ?,
                        used_margin = ?,
                        last_updated = ?
                    WHERE id = ?
                """, (
                    balance,
                    cash_available,
                    used_margin,
                    datetime.now(),
                    client_id
                ))

                conn.commit()
                
                updated_clients.append({
                    "client_id": client_id,
                    "balance": balance,
                    "available_margin": cash_available,
                    "used_margin": used_margin,
                    "success": True
                })

            except Exception as e:
                logging.error(f"Database error updating margin for client {client_id}: {e}")
                updated_clients.append({
                    "client_id": client_id,
                    "error": f"Database error: {str(e)}",
                    "success": False
                })
            finally:
                if cursor:
                    cursor.close()
                if conn:
                    conn.close()

        except Exception as e:
            logging.error(f"Error fetching margin for client {client_id}: {e}")
            updated_clients.append({
                "client_id": client_id,
                "error": str(e),
                "success": False
            })

    return updated_clients

@app.route('/api/refresh-margin', methods=['POST'])
def refresh_margin():
    try:
        data = request.get_json()
        client_ids = data.get('client_ids', [])
        
        if not client_ids:
            return jsonify({
                'success': False,
                'message': 'No clients selected'
            }), 400
        
        # Fetch live data and update database
        results = fetch_live_margin_details(client_ids)
        
        success_count = sum(1 for r in results if r.get('success'))
        failed_count = len(results) - success_count
        
        message = f"Refreshed margin for {success_count} client(s)"
        if failed_count > 0:
            message += f", failed for {failed_count} client(s)"
        
        return jsonify({
            'success': True,
            'message': message,
            'results': results,
            'timestamp': datetime.now().strftime('%Y-%m-d %H:%M:%S')
        })
        
    except Exception as e:
        logging.error(f"Error in refresh_margin: {e}")
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500

# ==================== OTHER FUNCTIONS ====================

def get_instrument_object(alice: AliceBlue, symbol: str):
    alice.get_master_contract("MCX")
    instruments = alice.search_instruments("MCX", symbol)

    if not instruments:
        raise ValueError(f"Instrument not found in AliceBlue: {symbol}")

    return instruments[0]

def resolve_symbol_from_excel(
    instrument: str,
    expiry_date: str,
    option_type: str | None,
    strike_price: int | None
) -> str:

    try:
        df = pd.read_excel(INSTRUMENT_EXCEL)
        
        # Convert to uppercase for case-insensitive comparison
        df["symbol_upper"] = df["symbol"].astype(str).str.upper()
        instrument_upper = instrument.upper()
        
        # Filter by exchange first
        df_mcx = df[df["exchange"] == "MCX"].copy()
        
        if df_mcx.empty:
            raise ValueError("No MCX instruments found in Excel file")
        
        # Convert expiry dates properly
        df_mcx["expiry_clean"] = pd.to_datetime(
            df_mcx["expiry"].astype(str).str.replace(".", ":", regex=False),
            errors='coerce'
        )
        
        # Convert input expiry
        input_expiry = pd.to_datetime(expiry_date)
        
        # For OPTIONS
        if option_type and strike_price:
            # Search for symbols containing: instrument name + strike price + option type
            # Example: CRUDEOIL + 5100 + C
            search_pattern = f"{option_type.upper()}{strike_price}"
            filtered = df_mcx[
                df_mcx["symbol_upper"].str.contains(instrument_upper, na=False) &
                ~df_mcx["symbol_upper"].str.startswith(f"{instrument_upper}M") &
                df_mcx["symbol_upper"].str.contains(search_pattern, na=False) &
                (df_mcx["expiry_clean"].dt.date == input_expiry.date())
            ]

            if filtered.empty:
                # Try without exact expiry match (sometimes expiry in symbol is different)
                filtered = df_mcx[
                    df_mcx["symbol_upper"].str.contains(instrument_upper, na=False) &
                    df_mcx["symbol_upper"].str.contains(search_pattern, na=False)
                ]
        
        # For FUTURES
        else:
            # Look for FUT in symbol
            filtered = df_mcx[
                df_mcx["symbol_upper"].str.contains(instrument_upper, na=False) &
                df_mcx["symbol_upper"].str.contains("FUT", na=False) &
                (df_mcx["expiry_clean"].dt.date == input_expiry.date())
            ]
            
            if filtered.empty:
                # Try without exact expiry match
                filtered = df_mcx[
                    df_mcx["symbol_upper"].str.contains(instrument_upper, na=False) &
                    df_mcx["symbol_upper"].str.contains("FUT", na=False)
                ]
        
        if filtered.empty:
            # Debug info
            logging.error(f"Search criteria: Instrument={instrument}, Expiry={expiry_date}, "
                  f"OptionType={option_type}, Strike={strike_price}")
            logging.error(f"Available {instrument} instruments in Excel:")
            instrument_matches = df_mcx[
                df_mcx["symbol_upper"].str.contains(instrument_upper, na=False)
            ]
            for idx, row in instrument_matches.iterrows():
                logging.error(f"  - {row['symbol']} (Expiry: {row['expiry']})")
            
            raise ValueError(f"No matching instrument found in Excel")
        
        if len(filtered) > 1:
            logging.info(f"Multiple matches found. Selecting first one:")
            for idx, row in filtered.iterrows():
                logging.info(f"  - {row['symbol']}")
        
        symbol = filtered.iloc[0]["symbol"]
        logging.info(f"Resolved symbol: {symbol}")
        return symbol
        
    except Exception as e:
        logging.error(f"Error in resolve_symbol_from_excel: {str(e)}")
        raise

def map_product_type(frontend_product: str) -> ProductType:
    if not frontend_product:
        return ProductType.Delivery  # safe default

    product = frontend_product.upper()

    if product == "MIS":
        return ProductType.Intraday
    elif product == "NRML":
        return ProductType.Delivery
    else:
        raise ValueError(f"Unsupported product type: {frontend_product}")

def place_limit_order_for_instrument(
    alice_client: AliceBlue,
    instrument,
    side: TransactionType,
    quantity: int,
    price: float,
    product: str
):
    product_type = map_product_type(product)
    disclosed_qty = quantity * 100

    logging.info(
        f"Placing {side.name} LIMIT order | "
        f"symbol={instrument.symbol}, quantity={quantity}, price={price}, "
        f"product={product_type.name}"
    )

    response = alice_client.place_order(
        transaction_type=side,
        instrument=instrument,
        quantity=quantity,
        order_type=OrderType.Limit,
        product_type=product_type,
        price=float(price),
        trigger_price=None,
        disclosed_quantity=disclosed_qty
    )

    logging.info(f"Order response: {response}")

    return response

def get_live_positions(alice):
    """Return live positions based on actual Alice Blue API response"""
    live_positions = []

    try:
        positions = alice.get_netwise_positions()
        print("ggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg")
        print(positions)
        
        if not isinstance(positions, list):
            return live_positions

        for p in positions:
            try:
                if not isinstance(p, dict):
                    continue
                
                # Get net quantity - from your data it's 'Netqty'
                net_qty = int(p.get("Netqty", 0))
                
                # Skip zero quantity positions
                if net_qty == 0:
                    continue

                # Get symbol details from your data
                symbol = p.get("Tsym", "")
                company_name = p.get("companyname", "")
                exchange = p.get("Exchange", "")
                
                # Get average price
                avg_price = 0
                if net_qty > 0:  # Long position
                    avg_price = float(p.get("Buyavgprc", 0))
                else:  # Short position
                    avg_price = float(p.get("Sellavgprc", 0))
                
                # Get LTP
                ltp = float(p.get("LTP", 0))
                
                # Get product
                product = p.get("Pcode", "")
                # Map product codes if needed
                if product == 'M':
                    product = 'MIS'
                elif product == 'NR':
                    product = 'NRML'
                elif product == 'C':
                    product = 'CNC'
                
                # Get P&L from your data
                unrealized_pnl = float(p.get("unrealisedprofitloss", 0))
                realized_pnl = float(p.get("realisedprofitloss", 0))
                
                # Get strike price and option type (for options)
                strike_price = p.get("Stikeprc", "")
                option_type = p.get("Opttype", "")
                
                live_positions.append({
                    "symbol": symbol,
                    "company_name": company_name,
                    "exchange": exchange,
                    "net_qty": net_qty,
                    "avg_price": avg_price,
                    "ltp": ltp,
                    "product": product,
                    "token": p.get("Token", ""),
                    "side": "BUY" if net_qty > 0 else "SELL",
                    "realized_pnl": realized_pnl,
                    "unrealized_pnl": unrealized_pnl,
                    "strike_price": strike_price,
                    "option_type": option_type,
                    "expiry_date": p.get("Expdate", ""),
                    "instrument_type": p.get("Instname", "")
                })

            except Exception as e:
                logging.error(f"Error processing position: {e}")
                logging.error(f"Problematic position data: {p}")
                continue

    except Exception as e:
        logging.error(f"Error in get_live_positions: {e}")
        logging.error(traceback.format_exc())

    return live_positions

# ==================== BASIC ROUTES ====================

@app.route("/")
def login():
    return render_template("login.html")

@app.route("/login", methods=["POST"])
def login_post():
    email = request.form["email"]
    password = request.form["password"]

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name, password FROM users WHERE email = ?",
            (email,)
        )
        user = cursor.fetchone()
        
        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            session["user_name"] = user[1]
            flash("Login successful", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password", "danger")
        return redirect(url_for("login"))
        
    except Exception as e:
        logging.error(f"Login error: {e}")
        flash("Login failed. Please try again.", "danger")
        return redirect(url_for("login"))
    finally:
        if conn:
            conn.close()

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form.get("name", "")
        PhoneNo = request.form.get("phone", "")
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        
        if not name or not email or not password:
            flash("All fields are required", "danger")
            return redirect(url_for("signup"))

        hashed_password = generate_password_hash(password)

        conn = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            cursor.execute(
                "INSERT INTO users (name, email, password, phoneNo) VALUES (?, ?, ?, ?)",
                (name, email, hashed_password, PhoneNo)
            )
            conn.commit()

            flash("Account created successfully. Please login.", "success")
            return redirect(url_for("login"))

        except pyodbc.IntegrityError:
            flash("Email already exists", "danger")
            return redirect(url_for("signup"))
        except Exception as e:
            logging.error(f"Signup error: {e}")
            flash("An error occurred. Please try again.", "danger")
            return redirect(url_for("signup"))
        finally:
            if conn:
                conn.close()

    return render_template("signup.html")

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("index.html")

@app.route("/strategies")
def strategies():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("algostrategies.html")

@app.route("/marketanalysis")
def market_analysis():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("marketanalyze.html")

@app.route("/tradehistory")
def trade_history():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("tradehistory.html")

@app.route("/portfolio")
def portfolio():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("portfolio.html")


@app.route("/settings")
def settings():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("settings.html")
@app.route("/api/place-limit-order", methods=["POST"])
def place_limit_order():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.json

    instrument_name = data.get("instrument")
    expiry_date = data.get("expiryDate")
    option_type = data.get("optionType")
    strike_price = data.get("strikePrice")
    price = float(data.get("price"))
    order_type = data.get("order_type")   # BUY / SELL
    product = data.get("product")
    validity = data.get("validity")
    orders = data.get("orders", [])

    if not instrument_name or not expiry_date or not order_type or not orders:
        return jsonify({"success": False, "message": "Missing required fields"}), 400

    side = TransactionType.Buy if order_type == "BUY" else TransactionType.Sell

    try:
        # 1️⃣ Resolve trading symbol
        symbol = resolve_symbol_from_excel(
            instrument=instrument_name,
            expiry_date=expiry_date,
            option_type=option_type,
            strike_price=strike_price
        )

        conn = get_db_connection()
        cursor = conn.cursor()

        results = []

        for order in orders:
            quantity = int(order.get("qty", 0))
            client_id = int(order.get("client_id"))

            if quantity <= 0:
                continue

            # 2️⃣ Alice Blue client
            alice = get_alice_client_by_client_id(client_id)

            # 3️⃣ Instrument object
            instrument_obj = get_instrument_object(alice, symbol)

            # 4️⃣ Place order
            response = place_limit_order_for_instrument(
                alice_client=alice,
                instrument=instrument_obj,
                side=side,
                quantity=quantity,
                price=price,
                product=product
            )

            # 5️⃣ Extract order number safely
            order_no = None
            status = "FAILED"

            if isinstance(response, list) and response:
                item = response[0]

                if item.get("stat") == "Ok":
                    order_no = item.get("Nstordno") or item.get("NOrdNo")
                    status = item.get("Status", "open").lower()
                else:
                    status = item.get("emsg", "FAILED")


            # 6️⃣ Insert into DB (including order_no)
            cursor.execute("""
            INSERT INTO orders
            (user_id, client_id, symbol, quantity, price, order_type,
            product, validity, status, order_no, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session["user_id"],
            client_id,
            symbol,
            quantity,
            price,
            order_type,
            product,
            validity,
            status,        # <-- open / rejected / cancelled
            order_no,
            datetime.now()
        ))


            results.append({
                "client_id": client_id,
                "symbol": symbol,
                "quantity": quantity,
                "order_no": order_no,
                "status": status
            })

        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Limit orders processed",
            "results": results
        })

    except Exception as e:
        logging.error(f"Error placing limit order: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route('/api/place-stop-loss', methods=['POST'])
def place_stop_loss():
    """Place a stop loss order at Alice Blue and record in database"""
    try:
        # 1️⃣ Authentication
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'message': 'User not authenticated'}), 401

        # 2️⃣ Request data
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400

        symbol = data.get('symbol', '').strip()
        client_id = int(data.get('client_id', 0))
        quantity = int(data.get('quantity', 0))
        trigger_price = float(data.get('trigger_price', 0))
        order_price = data.get('order_price')
        order_type_str = data.get('order_type', 'SL').upper()
        transaction = data.get('transaction', '').upper()
        product = data.get('product', 'MIS')

        # 3️⃣ Validation
        if not symbol:
            return jsonify({'success': False, 'message': 'Symbol required'}), 400
        if client_id <= 0:
            return jsonify({'success': False, 'message': 'Invalid client ID'}), 400
        if quantity <= 0:
            return jsonify({'success': False, 'message': 'Quantity must be > 0'}), 400
        if trigger_price <= 0:
            return jsonify({'success': False, 'message': 'Trigger price must be > 0'}), 400
        if transaction not in ['BUY', 'SELL']:
            return jsonify({'success': False, 'message': 'Transaction must be BUY or SELL'}), 400

        # 4️⃣ Alice client
        alice = get_alice_client_by_client_id(client_id)

        # 5️⃣ Instrument
        instrument = get_instrument_object(alice, symbol)
        exchange = getattr(instrument, "exchange", "").upper()

        # 6️⃣ Lot size
        lot_size = int(
            getattr(instrument, "lot_size", None)
            or getattr(instrument, "lotsize", None)
            or getattr(instrument, "LotSize", None)
            or 1
        )

        if quantity % lot_size != 0:
            return jsonify({
                'success': False,
                'message': f'Quantity must be multiple of lot size ({lot_size})'
            }), 400

        order_lots = quantity // lot_size

        # 7️⃣ Enum mapping
        transaction_type = (
            TransactionType.Buy if transaction == 'BUY'
            else TransactionType.Sell
        )

        product_type = map_product_type(product)

        # 8️⃣ MCX rule enforcement
        BUFFER = 1.0  # MCX safe buffer

        if exchange == "MCX":
            alice_order_type = OrderType.StopLossLimit

            if transaction == "BUY":
                price_to_use = trigger_price + BUFFER
            else:
                price_to_use = trigger_price - BUFFER

        else:
            if order_type_str == "SL-LIMIT":
                alice_order_type = OrderType.StopLossLimit
                price_to_use = float(order_price)
            else:
                alice_order_type = OrderType.StopLossMarket
                price_to_use = 0.0

        # 9️⃣ Place order
        response = alice.place_order(
            transaction_type=transaction_type,
            instrument=instrument,
            quantity=order_lots,                 # LOTS
            order_type=alice_order_type,
            product_type=product_type,
            price=price_to_use,
            trigger_price=trigger_price,
            disclosed_quantity=quantity           # ACTUAL QTY
        )

        # 🔟 Parse response
        order_no = None
        status = "FAILED"
        message = "Order failed"

        if isinstance(response, list) and response:
            res = response[0]
        else:
            res = response

        if res.get("stat") == "Ok":
            order_no = res.get("Nstordno") or res.get("NOrdNo")
            status = res.get("Status", "open").lower()
            message = "Stop loss order placed successfully"
        else:
            message = res.get("emsg", "Order rejected")

        # 1️⃣1️⃣ DB insert
        conn = get_db_connection()
        cursor = conn.cursor()

        db_price = trigger_price if alice_order_type == OrderType.StopLossMarket else price_to_use

        # Insert and get the inserted ID using OUTPUT clause
        cursor.execute("""
            INSERT INTO orders
            (user_id, client_id, symbol, quantity, price,
             order_type, product, status, order_no, created_at)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            client_id,
            symbol,
            quantity,
            db_price,
            "SL-LIMIT" if alice_order_type == OrderType.StopLossLimit else "SL",
            product,
            status,
            order_no,
            datetime.now()
        ))

        # Fetch the inserted ID
        row = cursor.fetchone()
        if row:
            order_id = row[0]
        else:
            # Alternative method if OUTPUT doesn't work
            cursor.execute("SELECT @@IDENTITY")
            order_id = cursor.fetchone()[0]

        conn.commit()

        return jsonify({
            'success': True,
            'message': message,
            'order_id': order_id,
            'order_no': order_no,
            'status': status,
            'symbol': symbol,
            'quantity': quantity,
            'trigger_price': trigger_price,
            'limit_price': price_to_use
        })

    except Exception as e:
        logging.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': str(e)
        }), 500


@app.route('/api/account/profile', methods=['GET', 'POST'])
def account_profile():
    conn = None
    cursor = None
    try:
        user_id = session.get('user_id')
        
        if not user_id:
            return jsonify({
                'success': False,
                'message': 'User not authenticated'
            }), 401
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        if request.method == 'GET':
            # GET: Fetch user profile
            cursor.execute("""
                SELECT id, name, email, PhoneNo, created_at
                FROM users
                WHERE id = ?
            """, (user_id,))
            
            row = cursor.fetchone()
            
            if not row:
                return jsonify({
                    'success': False,
                    'message': 'User not found'
                }), 404
            
            return jsonify({
                'success': True,
                'data': {
                    'id': row[0],
                    'name': row[1] if row[1] else '',
                    'email': row[2] if row[2] else '',
                    'phone': row[3] if row[3] else '',
                    'created_at': row[4]
                }
            })
        
        elif request.method == 'POST':
            # POST: Update user profile
            data = request.json
            
            # Validate required fields
            if not data.get('name'):
                return jsonify({
                    'success': False,
                    'message': 'Name is required'
                }), 400
            
            if not data.get('email'):
                return jsonify({
                    'success': False,
                    'message': 'Email is required'
                }), 400
            
            # Check if email already exists for another user
            cursor.execute("""
                SELECT id FROM users 
                WHERE email = ? AND id != ?
            """, (data['email'], user_id))
            
            existing_user = cursor.fetchone()
            if existing_user:
                return jsonify({
                    'success': False,
                    'message': 'Email already in use by another account'
                }), 400
            
            # Update user profile
            cursor.execute("""
                UPDATE users 
                SET name = ?, email = ?, PhoneNo = ?
                WHERE id = ?
            """, (
                data['name'].strip(),
                data['email'].strip(),
                data.get('phone', '').strip(),
                user_id
            ))
            
            conn.commit()
            
            return jsonify({
                'success': True,
                'message': 'Profile updated successfully',
                'data': {
                    'name': data['name'].strip(),
                    'email': data['email'].strip(),
                    'phone': data.get('phone', '').strip()
                }
            })
            
    except Exception as e:
        print(f"Error in account_profile: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'An error occurred while processing your request'
        }), 500
    
    finally:
        try:
            if cursor:
                cursor.close()
            if conn:
                conn.close()
        except Exception:
            pass

@app.route('/api/create-client', methods=['POST'])
def create_client():
    try:
        # 1. Auth check
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({
                'success': False,
                'message': 'User not authenticated'
            }), 401

        # 2. Read JSON payload
        data = request.get_json()
        if not data:
            return jsonify({
                'success': False,
                'message': 'Invalid JSON payload'
            }), 400

        name = data.get('name', '').strip()
        account = data.get('account', '').strip()
        password = data.get('password', '')
        api_key = data.get('api_key', '').strip()

        # 3. Server-side validation
        if not all([name, account, password, api_key]):
            return jsonify({
                'success': False,
                'message': 'All fields are required'
            }), 400

        if len(password) < 8:
            return jsonify({
                'success': False,
                'message': 'Password must be at least 8 characters'
            }), 400

        # 4. Hash password
        hashed_password = generate_password_hash(password)

        # 5. Insert into DB
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO clients (
                user_id,
                name,
                account,
                password,
                api_key,
                created_at,
                balance,
                available_margin,
                used_margin,
                last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            name,
            account,
            hashed_password,
            api_key,
            datetime.utcnow(),
            0,      # balance
            0,      # available_margin
            0,      # used_margin
            datetime.utcnow()
        ))

        conn.commit()

        return jsonify({
            'success': True,
            'message': 'Client created successfully'
        }), 201

    except Exception as e:
        logging.exception("Create client failed")
        return jsonify({
            'success': False,
            'message': 'Server error occurred'
        }), 500

    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
            pass    


@app.route('/api/place-market-order', methods=['POST'])
def place_market_order():
    """Place a market order at Alice Blue and record in database"""
    try:
        # 1️⃣ Authentication
        user_id = session.get('user_id')
       
        if not user_id:
            return jsonify({'success': False, 'message': 'User not authenticated'}), 401

        # 2️⃣ Request data
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400

        symbol = data.get('symbol', '').strip().upper()
        quantity = int(data.get('quantity', 0))
        transaction = data.get('transaction', 'BUY').upper()
        product = data.get('product', 'MIS')
        validity = data.get('validity', 'DAY')
        client_ids = data.get('client_ids', [])  # Array of selected client IDs

        # 3️⃣ Validation
        validation_errors = []
        if not symbol:
            validation_errors.append('Symbol is required')
        if not client_ids:
            validation_errors.append('No clients selected')
        if quantity <= 0:
            validation_errors.append('Quantity must be greater than 0')
        if transaction not in ['BUY', 'SELL']:
            validation_errors.append('Transaction must be BUY or SELL')
        
        if validation_errors:
            return jsonify({
                'success': False,
                'message': '; '.join(validation_errors)
            }), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        
        results = []
        success_count = 0
        
        for client_id in client_ids:
            try:
                client_id = int(client_id)
                
                # 4️⃣ Get Alice client
                alice = get_alice_client_by_client_id(client_id)
                
                # 5️⃣ Get instrument object
                try:
                    instrument = get_instrument_object(alice, symbol)
                except Exception as e:
                    results.append({
                        'client_id': client_id,
                        'success': False,
                        'message': f'Symbol {symbol} not found: {str(e)}'
                    })
                    continue
                
                # 6️⃣ Lot size check
                lot_size = int(
                    getattr(instrument, "lot_size", None)
                    or getattr(instrument, "lotsize", None)
                    or getattr(instrument, "LotSize", None)
                    or 1
                )
                
                if quantity % lot_size != 0:
                    results.append({
                        'client_id': client_id,
                        'success': False,
                        'message': f'Quantity must be multiple of lot size ({lot_size})'
                    })
                    continue
                
                order_lots = quantity // lot_size
                
                # 7️⃣ Enum mapping
                transaction_type = (
                    TransactionType.Buy if transaction == 'BUY'
                    else TransactionType.Sell
                )
                
                product_type = map_product_type(product)
                
                # 8️⃣ Place market order
                logging.info(
                    f"Placing market order: Client={client_id}, Symbol={symbol}, "
                    f"Quantity={quantity} ({order_lots} lots), Transaction={transaction}"
                )
                
                response = alice.place_order(
                    transaction_type=transaction_type,
                    instrument=instrument,
                    quantity=order_lots,  # Send lots, not quantity
                    order_type=OrderType.Market,
                    product_type=product_type,
                    price=0.0,  # Market order
                    trigger_price=None,
                    disclosed_quantity=quantity  # Actual quantity for disclosure
                )
                
                # 9️⃣ Parse response
                order_no = None
                status = "FAILED"
                message = "Order failed"
                
                # Handle different response formats
                if isinstance(response, list) and response:
                    res = response[0]
                else:
                    res = response
                
                if isinstance(res, dict):
                    if res.get("stat") == "Ok":
                        order_no = res.get("Nstordno") or res.get("NOrdNo")
                        status = res.get("Status", "open").lower()
                        message = "Market order placed successfully"
                        success_count += 1
                        logging.info(f"Order successful: Client={client_id}, OrderNo={order_no}")
                    else:
                        message = res.get("emsg", "Order rejected")
                        logging.error(f"Order rejected for client {client_id}: {message}")
                else:
                    message = "Invalid broker response format"
                    logging.error(f"Unexpected broker response for client {client_id}: {response}")
                
                # 🔟 DB insert
                cursor.execute("""
                    INSERT INTO orders
                    (user_id, client_id, symbol, quantity, price,
                     order_type, product, validity, status, order_no, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    SELECT SCOPE_IDENTITY();
                """, (
                    user_id,
                    client_id,
                    symbol,
                    quantity,
                    0.0,  # Market order has no price
                    "MARKET",  # Order type in database
                    product,
                    validity,
                    status,
                    order_no,
                    datetime.now()
                ))
                
                # Get inserted ID
                row = cursor.fetchone()
                order_id = row[0] if row else None
                
                results.append({
                    'client_id': client_id,
                    'success': status != "FAILED",
                    'message': message,
                    'order_id': order_id,
                    'order_no': order_no,
                    'status': status,
                    'symbol': symbol,
                    'quantity': quantity
                })
                
            except Exception as e:
                error_msg = str(e)
                logging.error(f"Market order error for client {client_id}: {error_msg}")
                logging.error(traceback.format_exc())
                results.append({
                    'client_id': client_id,
                    'success': False,
                    'message': error_msg
                })
        
        conn.commit()
        conn.close()
        
        # Prepare response
        total_count = len(client_ids)
        
        if success_count == total_count:
            return jsonify({
                'success': True,
                'message': f'All market orders placed successfully ({success_count}/{total_count})',
                'results': results
            })
        elif success_count > 0:
            return jsonify({
                'success': False,
                'message': f'Partial success ({success_count}/{total_count})',
                'results': results
            })
        else:
            return jsonify({
                'success': False,
                'message': f'All orders failed ({success_count}/{total_count})',
                'results': results
            })
            
    except Exception as e:
        logging.error(f"Error in place_market_order: {e}")
        logging.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Server error: {str(e)}'
        }), 500
    
@app.route('/api/square-off', methods=['POST'])
def square_off():
    """Square off positions for selected clients"""
    try:
        # 1️⃣ Authentication
        user_id = session.get('user_id')
        if not user_id:
            return jsonify({'success': False, 'message': 'User not authenticated'}), 401

        # 2️⃣ Request data
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': 'No data provided'}), 400

        square_off_type = data.get('type', 'ALL').upper()
        symbol = data.get('symbol', '').strip()
        method = data.get('method', 'MARKET').upper()
        price = data.get('price')
        client_ids = data.get('client_ids', [])  # Array of selected client IDs

        # 3️⃣ Validation
        if not client_ids:
            return jsonify({'success': False, 'message': 'No clients selected'}), 400
        
        if square_off_type == 'SYMBOL' and not symbol:
            return jsonify({'success': False, 'message': 'Symbol required for symbol-based square off'}), 400
        
        if method == 'LIMIT' and (price is None or float(price) <= 0):
            return jsonify({'success': False, 'message': 'Valid price required for limit orders'}), 400

        conn = get_db_connection()
        cursor = conn.cursor()
        
        results = []
        success_count = 0
        total_positions_squared = 0
        
        for client_id in client_ids:
            try:
                client_id = int(client_id)
                
                # 4️⃣ Get Alice client
                alice = get_alice_client_by_client_id(client_id)
                
                # 5️⃣ Get positions based on type
                positions = get_positions_for_square_off(alice, square_off_type, symbol)
                
                if not positions:
                    results.append({
                        'client_id': client_id,
                        'success': False,
                        'message': 'No positions found matching criteria'
                    })
                    continue
                
                client_positions_squared = 0
                client_errors = []
                
                # 6️⃣ Square off each position
                for position in positions:
                    try:
                        # Get instrument object
                        instrument = get_instrument_object(alice, position['symbol'])
                        
                        # Determine transaction type (opposite of current position)
                        transaction_type = (
                            TransactionType.Sell if position['side'] == 'BUY' 
                            else TransactionType.Buy
                        )
                        
                        # Determine product type
                        product_type = map_product_type(position['product'])
                        
                        # Determine order type
                        order_type = OrderType.Market if method == 'MARKET' else OrderType.Limit
                        
                        # Get quantity (absolute value)
                        quantity = abs(position['net_qty'])
                        
                        # Get lot size
                        lot_size = int(
                            getattr(instrument, "lot_size", None)
                            or getattr(instrument, "lotsize", None)
                            or getattr(instrument, "LotSize", None)
                            or 1
                        )
                        
                        # Convert quantity to lots
                        if quantity % lot_size != 0:
                            client_errors.append(f"Quantity {quantity} not multiple of lot size {lot_size} for {position['symbol']}")
                            continue
                        
                        order_lots = quantity // lot_size
                        
                        # 7️⃣ Place square off order
                        if method == 'MARKET':
                            # Use market order for square off
                            response = alice.place_order(
                                transaction_type=transaction_type,
                                instrument=instrument,
                                quantity=order_lots,
                                order_type=OrderType.Market,
                                product_type=product_type,
                                price=0.0,
                                trigger_price=None,
                                disclosed_quantity=quantity
                            )
                        else:
                            # Use limit order for square off
                            response = alice.place_order(
                                transaction_type=transaction_type,
                                instrument=instrument,
                                quantity=order_lots,
                                order_type=OrderType.Limit,
                                product_type=product_type,
                                price=float(price),
                                trigger_price=None,
                                disclosed_quantity=quantity
                            )
                        
                        # 8️⃣ Parse response
                        order_no = None
                        status = "FAILED"
                        message = "Square off failed"
                        
                        if isinstance(response, list) and response:
                            res = response[0]
                        else:
                            res = response
                        
                        if isinstance(res, dict):
                            if res.get("stat") == "Ok":
                                order_no = res.get("Nstordno") or res.get("NOrdNo")
                                status = res.get("Status", "open").lower()
                                message = f"Squared off {position['symbol']} ({position['side']} {quantity})"
                                
                                # 9️⃣ Insert into orders table
                                cursor.execute("""
                                    INSERT INTO orders
                                    (user_id, client_id, symbol, quantity, price,
                                     order_type, product, status, order_no, created_at)
                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                                    SELECT SCOPE_IDENTITY();
                                """, (
                                    user_id,
                                    client_id,
                                    position['symbol'],
                                    quantity,
                                    0.0 if method == 'MARKET' else float(price),
                                    "SQUAREOFF",
                                    position['product'],
                                    status,
                                    order_no,
                                    datetime.now()
                                ))
                                
                                # Get inserted ID
                                row = cursor.fetchone()
                                order_id = row[0] if row else None
                                
                                client_positions_squared += 1
                                total_positions_squared += 1
                                
                                logging.info(f"Square off successful: Client={client_id}, "
                                          f"Symbol={position['symbol']}, Qty={quantity}, "
                                          f"OrderNo={order_no}")
                                
                            else:
                                error_msg = res.get("emsg", "Square off rejected")
                                client_errors.append(f"{position['symbol']}: {error_msg}")
                                logging.error(f"Square off failed for {position['symbol']}: {error_msg}")
                        else:
                            client_errors.append(f"{position['symbol']}: Invalid broker response")
                            logging.error(f"Invalid broker response for {position['symbol']}: {response}")
                            
                    except Exception as e:
                        error_msg = str(e)
                        symbol_name = position.get('symbol', 'unknown')
                        client_errors.append(f"{symbol_name}: {error_msg}")
                        logging.error(f"Error squaring off {symbol_name} for client {client_id}: {error_msg}")
                        logging.error(traceback.format_exc())
                
                # 1️⃣0️⃣ Compile results for this client
                if client_positions_squared > 0:
                    success_count += 1
                    
                    if client_errors:
                        message = f"Squared off {client_positions_squared} position(s) with some errors"
                    else:
                        message = f"Successfully squared off {client_positions_squared} position(s)"
                else:
                    message = "No positions squared off"
                
                results.append({
                    'client_id': client_id,
                    'success': client_positions_squared > 0,
                    'message': message,
                    'positions_squared': client_positions_squared,
                    'errors': client_errors if client_errors else None
                })
                
            except Exception as e:
                error_msg = str(e)
                logging.error(f"Error processing client {client_id}: {error_msg}")
                logging.error(traceback.format_exc())
                results.append({
                    'client_id': client_id,
                    'success': False,
                    'message': f'Client error: {error_msg}'
                })
        
        conn.commit()
        conn.close()
        
        # 1️⃣1️⃣ Prepare final response
        total_clients = len(client_ids)
        
        if success_count == total_clients:
            return jsonify({
                'success': True,
                'message': f'Square off completed successfully ({success_count}/{total_clients} clients, {total_positions_squared} positions)',
                'results': results,
                'summary': {
                    'clients_success': success_count,
                    'clients_total': total_clients,
                    'positions_squared': total_positions_squared
                }
            })
        elif success_count > 0:
            return jsonify({
                'success': False,
                'message': f'Partial success ({success_count}/{total_clients} clients, {total_positions_squared} positions)',
                'results': results,
                'summary': {
                    'clients_success': success_count,
                    'clients_total': total_clients,
                    'positions_squared': total_positions_squared
                }
            })
        else:
            return jsonify({
                'success': False,
                'message': f'Square off failed for all clients',
                'results': results
            })
            
    except Exception as e:
        logging.error(f"Error in square_off: {e}")
        logging.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Server error: {str(e)}'
        }), 500
    
@app.route('/api/client-positions/<int:client_id>', methods=['GET'])
def get_client_positions(client_id):
    """Get live positions for a specific client from Alice Blue - Simplified version"""
    try:
        # 1️⃣ Authentication
        # user_id = session.get('user_id')
        user_id = 1
        print("User ID from session:", user_id)
        if not user_id:
            return jsonify({
                'success': False,
                'message': 'User not authenticated'
            }), 401

        # 2️⃣ Validate client ownership
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT id, name 
            FROM clients 
            WHERE id = ? AND user_id = ?
        """, (client_id, user_id))
        
        client = cursor.fetchone()
        conn.close()
        
        if not client:
            return jsonify({
                'success': False,
                'message': 'Client not found or unauthorized'
            }), 404
            
        client_name = client[1]

        # 3️⃣ Get Alice Blue client
        try:
            alice = get_alice_client_by_client_id(client_id)
        except Exception as e:
            logging.error(f"Error getting Alice Blue client for client {client_id}: {e}")
            return jsonify({
                'success': False,
                'message': f'Failed to connect to Alice Blue: {str(e)}'
            }), 500

        # 4️⃣ Fetch positions directly using your existing get_live_positions function
        try:
            positions_data = alice.get_netwise_positions()
            
            if not isinstance(positions_data, list):
                return jsonify({
                    'success': True,
                    'client_id': client_id,
                    'client_name': client_name,
                    'positions': [],
                    'message': 'No positions found or invalid response format',
                    'timestamp': datetime.now().isoformat()
                })
            
            all_positions = []
            
            for position in positions_data:
                try:
                    if not isinstance(position, dict):
                        continue
                    
                    # Extract data from your position output
                    net_qty = int(position.get('Netqty', 0))
                    
                    # Skip zero quantity positions
                    if net_qty == 0:
                        continue
                    
                    # Get symbol and other details from your actual data
                    symbol = position.get('Tsym', '')
                    company_name = position.get('companyname', '')
                    exchange = position.get('Exchange', '')
                    
                    # Get average price - from your data it's Buyavgprc
                    avg_price = float(position.get('Buyavgprc', 0))
                    
                    # Get LTP
                    ltp = float(position.get('LTP', 0))
                    
                    # Get product type
                    product = position.get('Pcode', '')
                    
                    # Get strike price and option type (for options)
                    strike_price = position.get('Stikeprc', '')
                    option_type = position.get('Opttype', '')
                    
                    # Calculate P&L from your data (it's already provided)
                    unrealized_pnl = float(position.get('unrealisedprofitloss', 0))
                    realized_pnl = float(position.get('realisedprofitloss', 0))
                    
                    # Determine side
                    side = 'BUY' if net_qty > 0 else 'SELL'
                    
                    # Create a readable symbol for display
                    display_symbol = company_name or symbol
                    if option_type:
                        display_symbol = f"{company_name} {option_type} {strike_price}"
                    
                    position_obj = {
                        'symbol': symbol,
                        'display_symbol': display_symbol,
                        'company_name': company_name,
                        'exchange': exchange,
                        'quantity': abs(net_qty),
                        'net_qty': net_qty,
                        'side': side,
                        'average_price': avg_price,
                        'last_price': ltp,
                        'product': product,
                        'option_type': option_type,
                        'strike_price': strike_price,
                        'unrealized_pnl': unrealized_pnl,
                        'realized_pnl': realized_pnl,
                        'total_pnl': unrealized_pnl + realized_pnl,
                        'expiry_date': position.get('Expdate', ''),
                        'token': position.get('Token', ''),
                        'instrument_type': position.get('Instname', '')
                    }
                    
                    all_positions.append(position_obj)
                    
                except Exception as e:
                    logging.error(f"Error processing position item: {e}")
                    continue
            
            # Sort positions by symbol
            all_positions.sort(key=lambda x: x['symbol'])
            
            # Calculate totals
            total_positions = len(all_positions)
            total_quantity = sum(p['quantity'] for p in all_positions)
            total_investment = sum(p['average_price'] * p['quantity'] for p in all_positions)
            total_unrealized_pnl = sum(p['unrealized_pnl'] for p in all_positions)
            total_realized_pnl = sum(p['realized_pnl'] for p in all_positions)
            total_pnl = total_unrealized_pnl + total_realized_pnl
            print("Positions:", all_positions)
            return jsonify({
                'success': True,
                'client_id': client_id,
                'client_name': client_name,
                'positions': all_positions,
                'summary': {
                    'total_positions': total_positions,
                    'total_quantity': total_quantity,
                    'total_investment': round(total_investment, 2),
                    'total_unrealized_pnl': round(total_unrealized_pnl, 2),
                    'total_realized_pnl': round(total_realized_pnl, 2),
                    'total_pnl': round(total_pnl, 2),
                    'timestamp': datetime.now().isoformat()
                }
            })
            
        except Exception as e:
            logging.error(f"Error fetching positions from Alice Blue: {e}")
            logging.error(traceback.format_exc())
            return jsonify({
                'success': False,
                'message': f'Error fetching positions: {str(e)}',
                'positions': []
            }), 500

    except Exception as e:
        logging.error(f"Error in get_client_positions: {e}")
        logging.error(traceback.format_exc())
        return jsonify({
            'success': False,
            'message': f'Internal server error: {str(e)}'
        }), 500

def get_positions_for_square_off(alice, square_off_type, symbol=''):
    """Get positions based on square off criteria"""
    try:
        positions = get_live_positions(alice)
        
        if not positions:
            return []
        
        filtered_positions = []
        
        for position in positions:
            if square_off_type == 'ALL':
                filtered_positions.append(position)
            elif square_off_type == 'SYMBOL' and symbol:
                if position['symbol'].upper() == symbol.upper():
                    filtered_positions.append(position)
            elif square_off_type == 'INTRADAY':
                if position['product'].upper() == 'MIS':
                    filtered_positions.append(position)
            elif square_off_type == 'DELIVERY':
                if position['product'].upper() == 'NRML':
                    filtered_positions.append(position)
        
        return filtered_positions
        
    except Exception as e:
        logging.error(f"Error getting positions for square off: {e}")
        return []

@app.route("/api/expiry-dates", methods=["GET"])
def get_expiry_dates():
    try:
        with open("expiry_dates.txt", "r") as f:
            dates = [line.strip() for line in f if line.strip()]

        return jsonify({
            "success": True,
            "dates": dates
        })

    except Exception as e:
        logging.error(f"Error getting expiry dates: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.route("/api/clients", methods=["GET"])
def get_clients():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, account
            FROM clients
            WHERE user_id = ?
            ORDER BY name
        """, (session["user_id"],))

        clients = []
        for row in cursor.fetchall():
            clients.append({
                "id": row[0],
                "name": row[1],
                "account": row[2]
            })

        return jsonify({
            "success": True,
            "clients": clients
        })

    except Exception as e:
        logging.error(f"Error getting clients: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500
    finally:
        if conn:
            conn.close()

@app.route("/api/get-instrument-data", methods=["GET", "POST"])
def get_instrument_data():
    if "user_id" not in session:
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    if not script_lock.acquire(blocking=False):
        return jsonify({
            "status": "error",
            "message": "Instrument download already in progress"
        }), 429

    try:
        result = subprocess.run(
            [PYTHON_EXE, SCRIPT_PATH],
            capture_output=True,
            text=True,
            timeout=300
        )

        if result.returncode != 0:
            return jsonify({
                "status": "error",
                "message": result.stderr or "Script execution failed"
            }), 500

        # Update date & time file
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(INSTRUMENT_TIME_FILE, "w") as f:
            f.write(f"Last instrument update: {now}")

        return jsonify({
            "status": "success",
            "message": "Instrument data downloaded successfully",
            "last_updated": now,
            "output": result.stdout
        })

    except subprocess.TimeoutExpired:
        return jsonify({
            "status": "error",
            "message": "Instrument download timed out"
        }), 504
    finally:
        script_lock.release()

@app.route("/api/instrument-last-update", methods=["GET"])
def instrument_last_update():
    if not os.path.exists(INSTRUMENT_TIME_FILE):
        return jsonify({
            "status": "warning",
            "message": "Instrument data never generated",
            "last_updated": None,
            "hours_diff": None
        })

    try:
        with open(INSTRUMENT_TIME_FILE, "r") as f:
            content = f.read().strip()

        timestamp_str = content.replace("Last instrument update:", "").strip()
        last_updated = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")

        now = datetime.now()
        hours_diff = (now - last_updated).total_seconds() / 3600

        return jsonify({
            "status": "success",
            "last_updated": last_updated.strftime("%Y-%m-%d %H:%M:%S"),
            "hours_diff": round(hours_diff, 2)
        })

    except Exception as e:
        logging.error(f"Error getting instrument last update: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500
    
@app.route("/api/get-access-token", methods=["POST"])
def get_access_token():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    try:
        result = subprocess.run(
            [PYTHON_EXE, ACCESS_TOKEN_SCRIPT],
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode != 0:
            return jsonify({
                "success": False,
                "message": "Token generation failed",
                "error": result.stderr
            }), 500

        return jsonify({
            "success": True,
            "message": "Access token generated successfully",
            "output": result.stdout
        })

    except subprocess.TimeoutExpired:
        return jsonify({
            "success": False,
            "message": "Token generation timed out"
        }), 504
    except Exception as e:
        logging.error(f"Error generating access token: {e}")
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

@app.after_request
def disable_cache(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully", "info")
    return redirect(url_for("login"))

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)