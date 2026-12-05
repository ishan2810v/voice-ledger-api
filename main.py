from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class LedgerEntry(BaseModel):
    customer: str
    item: str
    amount_inr: int
    is_paid: bool = False

ledger = []

@app.get("/")
def home():
    return {"app": "Voice Ledger", "status": "live"}

@app.get("/sample")
def sample():
    return {"customer": "Ramesh", "amount_inr": 120}

@app.post("/entries")
def add_entry(entry: LedgerEntry):
    ledger.append(entry)
    return {"message": "Entry added", "entry": entry}

@app.get("/entries")
def get_entries():
    return {"count": len(ledger), "entries": ledger}

@app.get("/entries/unpaid")
def get_unpaid_entries():
    unpaid = []
    total_due = 0
    for val in ledger:
        if val.is_paid == False:
            unpaid.append(val)
            total_due += val.amount_inr
    return {"unpaid": unpaid, "total_due": total_due}

@app.get("/entries/{customer_name}")
def get_customer_entries(customer_name: str):
    matches = []
    for val in ledger:
        if val.customer.lower() == customer_name.lower():
            matches.append(val)
    return {"customer": customer_name, "entries": matches}