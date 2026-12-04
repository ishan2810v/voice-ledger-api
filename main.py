from fastapi import FastAPI

app=FastAPI()

@app.get("/")
def home():
    return {"app": "Voice Ledger", "status": "live"}
@app.get("/sample")
def sample():
    return {"customer": "Ramesh", "amount_inr": 120}