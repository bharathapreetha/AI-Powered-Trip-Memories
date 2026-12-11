import chromadb
import ollama
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CHROMA_PATH = BASE_DIR / "chroma_data"
chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_PATH)
)

# 1. Initialize persistent ChromaDB
#chroma_client = chromadb.PersistentClient(path="./chroma_data")

# 2. Create or retrieve collection
collection = chroma_client.get_or_create_collection(
    name="trip_memories",
    metadata={"hnsw:space" : "cosine"}
)

# print("ChromaDB path:", CHROMA_PATH)
# print("Total stored documents:", collection.count())

# 3. Initialize Ollama client
ollama_client=ollama.Client(host="http://localhost:11434")

# 4. Generate embeddings
def generate_embedding(text):
    response = ollama_client.embed(model="nomic-embed-text",input=text)
    return response["embeddings"][0]

# 5. Store trip memory
def store_trip_memory(trip_id,place_name,notes):
    #1. convert trip details into document
    document=f""" Destination : {place_name}
               Travel Memories : {notes or ""}
               """
    #2.Generate embedding 
    embedding = generate_embedding(document)
    
    #3. store document and embedding into chromadb
    collection.upsert(
        ids=[f"trip_{trip_id}"],
        documents=[document],
        embeddings=[embedding],
        metadatas=[{
            "trip_id": trip_id,
            "place_name":place_name
        }]
    )
    # print(f"Trip memory stored: {place_name}")
    
    
#search trip memories
def search_trip_memories(query,top_k=3):
    #1. Convert user question into embedding
    query_embedding = generate_embedding(query)
    
    #2.Search similar memories in ChromaDb
    results = collection.query(
        query_embeddings = [query_embedding],
        n_results = top_k
    )
    # print("ChromaDB search results:", results)
    #3. Extract matching documents
    memories = results.get("documents" , [[]])[0]
   # print("Retrieved memories:", memories)
    return memories


#Trip memory deletion
def delete_trip_memory(trip_id : int):
    collection.delete(ids=[f"trip_id_{trip_id}"])

    
    
               