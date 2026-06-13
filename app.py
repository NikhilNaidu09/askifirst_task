import os
import re
from typing import List, Optional
from datetime import datetime

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI

import database as db_mod

# Load environment variables
load_dotenv(override=True)

# Initialize tables on startup using FastAPI lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        db_mod.create_tables()
    except Exception as e:
        print(f"Error initializing database tables: {e}")
    yield

app = FastAPI(
    title="AI Chat App with Universal Memory",
    description="FastAPI Backend for managing chat threads and sharing global memory.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend integration (Streamlit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database session dependency
def get_db():
    db = db_mod.SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# Pydantic Schemas
# ==========================================

class ThreadCreate(BaseModel):
    name: Optional[str] = Field(default="New Thread", description="The name of the thread")

class ThreadRename(BaseModel):
    name: str = Field(..., min_length=1, description="The new name of the thread")

class ThreadResponse(BaseModel):
    id: int
    name: str
    created_at: datetime

    class Config:
        from_attributes = True

class MessageResponse(BaseModel):
    id: int
    thread_id: int
    role: str
    content: str
    timestamp: datetime

    class Config:
        from_attributes = True

class ChatRequest(BaseModel):
    thread_id: int
    message: str = Field(..., min_length=1, description="The message content to send to the AI")
    provider: Optional[str] = Field(default="groq", description="LLM provider: 'groq' or 'gemini'")

class ChatResponse(BaseModel):
    response: str


# ==========================================
# Memory Extraction logic
# ==========================================

def extract_memory(text: str) -> List[str]:
    """
    Extracts meaningful facts from user input using simple keyword rules.
    1. Splits input into sentences.
    2. Strips leading greetings/fillers.
    3. Excludes sentences that end with '?' or start with question words.
    4. Matches personal patterns (e.g. 'i am', 'my name', 'myself', 'i live').
    """
    # Split text into sentences based on punctuation followed by spaces
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    extracted_facts = []

    # Target patterns indicating personal state, location, name, preferences, or health issues
    patterns = [
        r"\bi\b.*\bam\b",
        r"\bi'm\b",
        r"\bmy name\b",
        r"\bmyself\b",
        r"\bmy self\b",
        r"\bi\b.*\blive\b",
        r"\bi\b.*\bwork\b",
        r"\bi\b.*\blove\b",
        r"\bi\b.*\blike\b",
        r"\bi\b.*\bhate\b",
        r"\bi\b.*\bsuffer\b",
        r"\bmy favorite\b",
        r"\bmy favourite\b",
        r"\bi\b.*\bhave\b",
        r"\bi\b.*\bstudy\b",
        r"\bi\b.*\bgraduated\b",
    ]

    # Greetings and filler patterns to strip from the beginning of a sentence
    greetings_regex = r"^\s*(hi|hello|hey|greetings|thanks|thank you|okay|ok|yes|no|sure|how are you|good morning|good afternoon|good evening)[,!\-\s]*"

    # Query starter patterns indicating the sentence is a question/query rather than a fact statement
    question_starters = [
        r"^\s*what\b",
        r"^\s*where\b",
        r"^\s*who\b",
        r"^\s*why\b",
        r"^\s*how\b",
        r"^\s*when\b",
        r"^\s*which\b",
        r"^\s*do\b",
        r"^\s*does\b",
        r"^\s*did\b",
        r"^\s*is\b",
        r"^\s*are\b",
        r"^\s*can\b",
        r"^\s*could\b",
        r"^\s*will\b",
        r"^\s*would\b",
        r"^\s*should\b",
        r"^\s*tell\b",
        r"^\s*ask\b",
    ]

    for sentence in sentences:
        # 1. Skip if sentence ends with '?'
        if sentence.strip().endswith('?'):
            continue

        # 2. Strip leading greetings/fillers
        clean_sentence = re.sub(greetings_regex, "", sentence, flags=re.IGNORECASE).strip()
        if not clean_sentence:
            continue

        # 3. Skip if the remaining text starts with a question starter word
        is_question = False
        for qs in question_starters:
            if re.search(qs, clean_sentence, re.IGNORECASE):
                is_question = True
                break
        
        if is_question:
            continue

        # 4. Check if the sentence matches any target fact pattern
        matched = False
        for pattern in patterns:
            if re.search(pattern, clean_sentence, re.IGNORECASE):
                matched = True
                break
        
        if matched:
            extracted_facts.append(clean_sentence)

    return extracted_facts


# ==========================================
# LLM Initializations (Groq & Gemini)
# ==========================================

def get_groq_llm():
    """Returns a ChatGroq client if configured properly, else raises a ValueError."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key or api_key == "your_key_here" or api_key.strip() == "":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="GROQ_API_KEY is not configured in the backend environment. Please set it in the .env file."
        )
    try:
        # Llama3-8B-Instant replacement (llama-3.1-8b-instant)
        return ChatGroq(
            api_key=api_key,
            model_name="llama-3.1-8b-instant",
            temperature=0.7
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to initialize Groq LLM client: {str(e)}"
        )

def get_gemini_llm():
    """Returns a ChatGoogleGenerativeAI client if configured properly, else raises a ValueError."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_key_here" or api_key.strip() == "":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="GEMINI_API_KEY is not configured in the backend environment. Please set it in the .env file."
        )
    try:
        # Using gemini-2.5-flash as default Google Gemini model in LangChain
        return ChatGoogleGenerativeAI(
            api_key=api_key,
            model="gemini-2.5-flash",
            temperature=0.7
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to initialize Gemini LLM client: {str(e)}"
        )


# ==========================================
# FastAPI Endpoints
# ==========================================

@app.get("/")
def read_root():
    return {"status": "online", "message": "AI Chat Application with Universal Memory Backend"}

@app.post("/thread", response_model=dict, status_code=status.HTTP_201_CREATED)
def create_thread(thread_data: ThreadCreate = ThreadCreate(), db: Session = Depends(get_db)):
    """Creates a new thread and returns its ID."""
    try:
        new_thread = db_mod.Thread(name=thread_data.name)
        db.add(new_thread)
        db.commit()
        db.refresh(new_thread)
        
        # If the name is default, we can rename it to "Thread <ID>"
        if new_thread.name == "New Thread":
            new_thread.name = f"Thread {new_thread.id}"
            db.commit()
            db.refresh(new_thread)

        return {"thread_id": new_thread.id}
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during thread creation: {str(e)}"
        )

@app.get("/threads", response_model=List[ThreadResponse])
def get_threads(db: Session = Depends(get_db)):
    """Retrieves all active chat threads ordered by ID descending."""
    try:
        threads = db.query(db_mod.Thread).order_by(db_mod.Thread.id.desc()).all()
        return threads
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during threads retrieval: {str(e)}"
        )

@app.put("/thread/{id}", response_model=ThreadResponse)
def rename_thread(id: int, thread_data: ThreadRename, db: Session = Depends(get_db)):
    """Renames an existing thread."""
    try:
        thread = db.query(db_mod.Thread).filter(db_mod.Thread.id == id).first()
        if not thread:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Thread with ID {id} not found."
            )
        
        thread.name = thread_data.name
        db.commit()
        db.refresh(thread)
        return thread
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during thread rename: {str(e)}"
        )

@app.delete("/thread/{id}", response_model=dict)
def delete_thread(id: int, db: Session = Depends(get_db)):
    """Deletes a thread. Cascades and deletes associated messages."""
    try:
        thread = db.query(db_mod.Thread).filter(db_mod.Thread.id == id).first()
        if not thread:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Thread with ID {id} not found."
            )
        
        db.delete(thread)
        db.commit()
        return {"detail": f"Thread {id} deleted successfully."}
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during thread deletion: {str(e)}"
        )

@app.get("/thread/{id}/messages", response_model=List[MessageResponse])
def get_messages(id: int, db: Session = Depends(get_db)):
    """Retrieves all messages for a specific thread ordered chronologically."""
    try:
        # Ensure thread exists
        thread = db.query(db_mod.Thread).filter(db_mod.Thread.id == id).first()
        if not thread:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Thread with ID {id} not found."
            )
        
        messages = db.query(db_mod.Message).filter(
            db_mod.Message.thread_id == id
        ).order_by(db_mod.Message.timestamp.asc()).all()
        
        return messages
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during message retrieval: {str(e)}"
        )

@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """
    Executes a chat message. 
    1. Fetches global shared memory context.
    2. Fetches current thread message history.
    3. Runs LLM invocation using LangChain (Groq or Gemini).
    4. Saves user message and assistant reply to DB.
    5. Extracts user facts from the query and saves them to GlobalMemory.
    """
    # 0. Validate input and ensure thread exists
    user_input = request.message.strip()
    if not user_input:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message content cannot be empty."
        )

    thread = db.query(db_mod.Thread).filter(db_mod.Thread.id == request.thread_id).first()
    if not thread:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Thread with ID {request.thread_id} not found."
        )

    # Validate LLM Provider selection
    provider = request.provider.lower() if request.provider else "groq"
    if provider not in ["groq", "gemini"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid provider. Choose 'groq' or 'gemini'."
        )

    try:
        # 1. Fetch Global Shared Memory
        memories = db.query(db_mod.GlobalMemory).order_by(db_mod.GlobalMemory.timestamp.asc()).all()
        if memories:
            global_memory_str = "\n".join([f"- {m.content}" for m in memories])
        else:
            global_memory_str = "No previous shared memories."

        # 2. Fetch Thread History
        history = db.query(db_mod.Message).filter(
            db_mod.Message.thread_id == request.thread_id
        ).order_by(db_mod.Message.timestamp.asc()).all()

        history_lines = []
        for msg in history:
            role_lbl = "User" if msg.role == "user" else "AI"
            history_lines.append(f"{role_lbl}: {msg.content}")
        thread_history_str = "\n".join(history_lines) if history_lines else "No previous messages in this thread."

        # 3. Construct LLM prompt
        prompt = f"""You are an intelligent assistant.

Shared memory from all conversations:
{global_memory_str}

Current thread history:
{thread_history_str}

Current user message:
{user_input}

Answer naturally."""

        # 4. Invoke Selected LLM
        if provider == "gemini":
            llm = get_gemini_llm()
        else:
            llm = get_groq_llm()

        try:
            response = llm.invoke(prompt)
            ai_response = response.content
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"{provider.capitalize()} API Error: {str(e)}"
            )

        # 5. Save user message and AI response to the Message table
        user_msg = db_mod.Message(
            thread_id=request.thread_id,
            role="user",
            content=user_input
        )
        ai_msg = db_mod.Message(
            thread_id=request.thread_id,
            role="assistant",
            content=ai_response
        )
        db.add(user_msg)
        db.add(ai_msg)

        # 6. Extract user facts and update Global Memory
        new_facts = extract_memory(user_input)
        for fact in new_facts:
            # Check if this fact already exists in database to avoid duplicate redundancy
            exists = db.query(db_mod.GlobalMemory).filter(db_mod.GlobalMemory.content == fact).first()
            if not exists:
                new_memory = db_mod.GlobalMemory(content=fact)
                db.add(new_memory)

        db.commit()

        return {"response": ai_response}

    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database transaction error: {str(e)}"
        )

@app.get("/memories", response_model=List[dict])
def get_memories(db: Session = Depends(get_db)):
    """Retrieves all global memories. Useful for visualization in the sidebar."""
    try:
        memories = db.query(db_mod.GlobalMemory).order_by(db_mod.GlobalMemory.timestamp.desc()).all()
        return [{"id": m.id, "content": m.content, "timestamp": m.timestamp} for m in memories]
    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error during memory retrieval: {str(e)}"
        )
