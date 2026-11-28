
from vector_db.chroma_store import (
    collection,
    generate_embedding
)

print("ChromaDB connected successfully!")

sample_text = "I visited Ooty and enjoyed boating."

embedding = generate_embedding(sample_text)

print("Embedding generated successfully!")
print("Vector dimensions:", len(embedding))
print("Collection name:", collection.name)
