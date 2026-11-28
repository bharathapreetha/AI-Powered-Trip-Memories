from database import get_db_connection
from vector_db.chroma_store import store_trip_memory

connection = None
cursor = None

try:
    #1.Connect to mysql
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    #2.Retrieve all exisitng trip
    cursor.execute("""SELECT id,place_name,notes FROM trips""")
    trips = cursor.fetchall()
    
    print(f"Total trips found : {len(trips)}")
     # 3. Store each trip in ChromaDB
    for trip in trips:
        store_trip_memory(
            trip_id=trip["id"],
            place_name=trip["place_name"],
            notes=trip["notes"] or ""
        )
    print("All trips synchronized successfully!")
except Exception as e:
    print("Synchronization error:", str(e))
finally:
    if cursor:
        cursor.close()
    if connection:
        connection.close()