import mysql.connector

try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="Kushan@2003",
        database="smarthotel"
    )

    print("✅ Database Connected Successfully!")

except Exception as e:
    print("❌ Error:", e)