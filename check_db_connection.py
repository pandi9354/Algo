import pyodbc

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

    cursor = conn.cursor()
    cursor.execute("SELECT 1")
    print("✅ Database connected successfully")

    cursor.execute("SELECT COUNT(*) FROM users")
    print("Users count:", cursor.fetchone()[0])

    conn.close()

except Exception as e:
    print("❌ Connection failed")
    print(e)

