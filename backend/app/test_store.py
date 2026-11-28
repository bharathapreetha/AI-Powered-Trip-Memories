
from vector_db.chroma_store import store_trip_memory

store_trip_memory(
    trip_id=999,
    place_name="Ooty",
    notes="Visited Botanical Garden, enjoyed homemade chocolates and boating."
)

print("Test memory stored successfully!")
