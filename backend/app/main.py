from fastapi import FastAPI,HTTPException,UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import uuid
import shutil
import json
import traceback
from pydantic import BaseModel
from app.database import get_db_connection
from fastapi.middleware.cors import CORSMiddleware
from app.vector_db.chroma_store import search_trip_memories,store_trip_memory

import os
from dotenv import load_dotenv
from google import genai
from google.genai import types,errors
import ollama

load_dotenv()
client = genai.Client(
    api_key = os.getenv("GEMINI_API_KEY")
)
GEMINI_MODEL = "gemini-3.8-flash"

# Ollama configuration
OLLAMA_MODEL = "llama3.2"

ollama_client = ollama.Client(
    host="http://localhost:11434"
)


#These are Python type hints. They help specify what type of data a variable or field should accept.
from typing import List, Literal
#connect with external API
import httpx  

app = FastAPI()

#Save image into local folder
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(exist_ok=True)

app.mount(
    "/uploads",
    StaticFiles(directory=UPLOAD_DIR),
    name="uploads"
)

#FastAPI Validation
class Expense(BaseModel):
    expense_name:str
    expense_amount: float
    
class Trip(BaseModel):
    place_name: str
    image_path : str | None=None
    notes : str | None=None
    expenses : list[Expense] = []
    
    
#Chat 
class ChatMessage(BaseModel):
    role : Literal["user","assistant"]
    content:str
    
class ChatRequest(BaseModel):
    messages : List[ChatMessage]
    
#Model Selection

def generate_ai_response(prompt):
    # STEP 1: Try Gemini first
    try:
        print("Using Gemini...")
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )
        if response and response.text:
            print("Gemini response successful")
            return response.text
        raise ValueError("Gemini returned an empty response")
    except errors.APIError as e:
        # Switch provider for temporary API errors
        if e.code in [429, 500, 502, 503, 504]:
            print(f"Gemini error {e.code}: Switching to Ollama...")
        else:
            raise
    # STEP 2: Fallback to Ollama
    try:
        print("Using Ollama fallback...")
        response = ollama_client.chat(
            model=OLLAMA_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        )
        answer = response.message.content
        print("Ollama response successful")
        return answer
    except Exception as e:
        print(f"Ollama error: {str(e)}")
        raise RuntimeError(
            "Both Gemini and Ollama are currently unavailable."
        )


    
#Add data into Tables
@app.post("/trips")
async def add_trip(
    place_name : str = Form(...),
    notes : str = Form(""),
    expenses : str = Form("[]"),
    image: UploadFile = File(None) 
    ):

    connection = None
    cursor =  None
    saved_file = None
    
    try:
        #1. Save image into upload folder
        image_path = None
        if image and image.filename:
            extension =  Path (image.filename).suffix.lower()
            filename = f"{uuid.uuid4().hex}{extension}"
            saved_file = UPLOAD_DIR / filename
            
            contents = await image.read()
            with open (saved_file, "wb") as f:
                f.write(contents)
                
            image_path = f"uploads/{filename}"
        #2. Convert expense JSON string into python list
            expense_list = json.loads(expenses)  # JSON string in to python object
            
        #3. Connect to MySQL
            connection = get_db_connection()
            cursor = connection.cursor()
        #4. Insert trip details
            query = """
            INSERT INTO trips(place_name,image_path,notes) VALUES(%s,%s,%s)
            """
            values = (place_name,image_path,notes)
            cursor.execute(query,values)
            trip_id = cursor.lastrowid
            
        #5. Insert Multiple expenses
        for exp in  expense_list:
            cursor.execute("""
                            INSERT INTO trip_expenses(trips_id,expense_name,expense_amount) VALUES(%s,%s,%s) """, (trip_id,exp["expense_name"],exp["expense_amount"]))
            
        #6. Save all changed
        connection.commit()
        
        #7. Store trip memory in ChromaDB
        try:
            store_trip_memory(
                trip_id=trip_id,
                place_name=place_name,
                notes=notes or ""
            )
            print("Trip successfully stored in ChromaDB!")
        except Exception as e:
            print("ChromaDB storage error:", str(e))
        return {
            "message" : "Trip added Sucessfully",
            "trip_id" : trip_id,
            "image_path" : image_path
        }
        
    except Exception as e:
        print("ERROR TYPE:", type(e))
        print("ERROR DETAILS:", repr(e))
        print("ERROR ARGS:", e.args)
        traceback.print_exc()

        if connection:
            connection.rollback()
         #Remove Uploaded image if database  insertion failes
        if saved_file and saved_file.exists():
            saved_file.unlink()
            print("Error while adding trip" , e)
            raise HTTPException(
                status_code = 500,
                detail = str(e)
            )

        raise HTTPException(status_code=500, detail=str(e))
       
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
            
            
#image display
app.mount("/uploads", StaticFiles(directory="uploads"),name="uploads")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5174",
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {"message": "AI Powered Trip memories running"}

@app.get("/trips")
def get_trips():
    try:
        connection =get_db_connection()
        cursor =  connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM trips")
        
        trips = cursor.fetchall()
        
        cursor.close()
        connection.close()
        
        return trips
    except Exception as e:
        print("Error", e)
        raise
    
#Conversational Chat
SYSTEM_PROMPT = """
You are a Friendly travel companion for the Trip Memories Application.

Help users:
-Explore travel destinations.
-Plan trips and itineraies.
-Suggest attractions, food and activities.
-Answer travel-related questions.
-Organize and recall their travel experiences.

Keep response friendly, helpful and easy to understand.
"""

@app.post('/chat')
async def chat(request: ChatRequest):
    try:
        # 1. Get the latest user question
        user_question = next(
            (message.content for message in reversed(request.messages)
             if message.role == "user"),
            None
        )

        if not user_question:
            raise HTTPException(
                status_code=400,
                detail="No user message found"
            )

        # 2. Retrieve matching trip memories from ChromaDB
        memories = search_trip_memories(user_question)

        # 3. Prepare retrieved memory context
        memory_context = "\n".join(memories) if memories else "No saved trip memories found."

        # 4. Prepare conversation history
        conversation_history = "\n".join(
            f"{message.role}: {message.content}"
            for message in request.messages
        )

        # 5. Build RAG prompt
        prompt = f"""
{SYSTEM_PROMPT}

You have access to the user's saved travel memories.

IMPORTANT INSTRUCTIONS:
- Use relevant saved trip memories naturally while answering.
- Never start responses with phrases like "Based on your saved memories",
  "According to your trip records", or "I found in your memories".
- Talk naturally, like a friendly travel companion who remembers the user's experiences.
- Do not invent personal experiences, places or activities.
- If the information is unavailable, casually say you don't remember that particular detail.
- For general travel questions, answer normally using your travel knowledge.
- Keep responses warm, friendly, short and conversational.

SAVED TRIP MEMORIES:
{memory_context}

CONVERSATION HISTORY:
{conversation_history}

Answer the latest user question.
"""

        # 6. Generate AI response
        response = generate_ai_response(prompt)

        return {
            "reply": response
        }

    except HTTPException:
        raise

    except Exception as e:
        print("Chat API Error:", str(e))
        raise HTTPException(
            status_code=502,
            detail=f"Chat API Error: {str(e)}"
        )
        

    
    