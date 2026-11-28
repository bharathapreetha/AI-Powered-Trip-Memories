
import ollama

client = ollama.Client(
    host="http://localhost:11434"
)

text = """
Trip: Ooty
Visited Botanical Garden and Ooty Lake.
Enjoyed homemade chocolates.
"""

response = client.embed(
    model="nomic-embed-text",
    input=text
)

embedding = response["embeddings"][0]

print("Embedding generated successfully!")
print("Vector dimensions:", len(embedding))
print("First 5 values:", embedding[:5])
