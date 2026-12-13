import sqlite3
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class LedgerEntryCreate(BaseModel):
    customer: str
    item: str
    amount_inr: int
    is_paid: bool = False

class LedgerEntry(LedgerEntryCreate):
    id: int

class VoiceEntryInput(BaseModel):
    text: str

class VoiceParseResult(BaseModel):
    is_valid_entry: bool
    entry: LedgerEntryCreate | None = None
    
def get_db():
    conn = sqlite3.connect("ledger.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer TEXT NOT NULL,
            item TEXT NOT NULL,
            amount_inr INTEGER NOT NULL,
            is_paid INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

init_db()

@app.get("/")
def home():
    return {"app": "Voice Ledger", "status": "live"}

@app.get("/sample")
def sample():
    return {"customer": "Ramesh", "amount_inr": 120}

@app.post("/entries")
def add_entry(entry: LedgerEntryCreate):
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO entries (customer, item, amount_inr, is_paid) VALUES (?, ?, ?, ?)",
        (entry.customer, entry.item, entry.amount_inr, int(entry.is_paid))
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return {"message": "Entry added", "entry": {"id": new_id, **entry.model_dump()}}

@app.get("/entries")
def get_entries():
    conn = get_db()
    rows = conn.execute("SELECT * FROM entries").fetchall()
    conn.close()
    entries = [dict(row) for row in rows]
    return {"count": len(entries), "entries": entries}

@app.get("/entries/unpaid")
def get_unpaid_entries():
    conn = get_db()
    rows = conn.execute("SELECT * FROM entries WHERE is_paid = 0").fetchall()
    conn.close()
    unpaid = [dict(row) for row in rows]
    total_due = sum(entry["amount_inr"] for entry in unpaid)
    return {"unpaid": unpaid, "total_due": total_due}

@app.get("/entries/{customer_name}")
def get_customer_entries(customer_name: str):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM entries WHERE LOWER(customer) = LOWER(?)",
        (customer_name,)
    ).fetchall()
    conn.close()
    matches = [dict(row) for row in rows]
    return {"customer": customer_name, "entries": matches}

@app.patch("/entries/{entry_id}/pay")
def mark_paid(entry_id: int):
    conn = get_db()
    cursor = conn.execute(
        "UPDATE entries SET is_paid = 1 WHERE id = ?",
        (entry_id,)
    )
    conn.commit()
    if cursor.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail=f"Entry {entry_id} not found")
    row = conn.execute("SELECT * FROM entries WHERE id = ?", (entry_id,)).fetchone()
    conn.close()
    return {"message": "Marked as paid", "entry": dict(row)}

@app.delete("/entries/{entry_id}")
def delete_entry(entry_id: int):
    conn = get_db()
    cursor = conn.execute(
        "DELETE FROM entries WHERE id = ?",
        (entry_id,)
    )
    conn.commit()
    conn.close()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail=f"Entry {entry_id} not found")
    return {"message": f"Entry {entry_id} deleted"}

@app.post("/entries/voice")
def add_voice_entry(voice: VoiceEntryInput):
    if not voice.text.strip():
        raise HTTPException(status_code=400, detail="Voice text cannot be empty")

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=(
                "Extract the shopkeeper ledger entry from this text. "
                "If it does not mention a customer, item, and valid price, "
                f"set is_valid_entry to false: {voice.text}"
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VoiceParseResult,
            ),
        )
        parsed = response.parsed
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI parsing failed: {str(e)}")

    if not parsed or not parsed.is_valid_entry or not parsed.entry or parsed.entry.amount_inr <= 0:
        raise HTTPException(
            status_code=400,
            detail="Could not find a valid customer, item, and amount in that text",
        )

    return add_entry(parsed.entry)