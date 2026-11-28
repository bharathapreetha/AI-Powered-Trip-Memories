from vector_db.chroma_store import search_trip_memories

questions = [
    "What did I enjoy in Ooty?",
    "Tell me about my Alaska trip",
    "Where did I enjoy traditional South Indian food?",
    "Tell me about my Kerala experience"
]

for question in questions:

   # print("\nQuestion:", question)

    results = search_trip_memories(question)

   # for memory in results:
       # print("Retrieved:", memory)