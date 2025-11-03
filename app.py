from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from database import get_db
import hashlib
import time

app = FastAPI()

# CORS pour permettre les requêtes depuis votre frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En production: mettre votre domaine
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = get_db()


# Models
class UserCreate(BaseModel):
    username: str
    initial_balance: float = 1000.0


class Transaction(BaseModel):
    from_user: str
    to_user: str
    amount: float


class Block(BaseModel):
    index: int
    timestamp: float
    transactions: list
    previous_hash: str
    nonce: int
    hash: str


# Routes

@app.get("/")
def read_root():
    return {"message": "Blockchain API", "status": "running"}


@app.post("/users/register")
def register_user(user: UserCreate):
    try:
        # Vérifier si l'utilisateur existe
        existing = db.table("users").select("*").eq("username", user.username).execute()
        if existing.data:
            raise HTTPException(status_code=400, detail="Username already exists")

        # Créer l'utilisateur
        result = db.table("users").insert({
            "username": user.username,
            "balance": user.initial_balance
        }).execute()

        return {"message": "User created", "data": result.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/users/login")
def login_user(username: str):
    result = db.table("users").select("*").eq("username", username).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="User not found")
    return result.data[0]


@app.get("/users")
def get_all_users():
    result = db.table("users").select("*").execute()
    return result.data


@app.get("/users/{username}")
def get_user(username: str):
    result = db.table("users").select("*").eq("username", username).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="User not found")
    return result.data[0]


@app.post("/transactions/create")
def create_transaction(transaction: Transaction):
    try:
        # Vérifier le solde
        sender = db.table("users").select("*").eq("username", transaction.from_user).execute()
        if not sender.data or sender.data[0]["balance"] < transaction.amount:
            raise HTTPException(status_code=400, detail="Insufficient balance")

        # Créer la transaction
        tx_result = db.table("transactions").insert({
            "from_user": transaction.from_user,
            "to_user": transaction.to_user,
            "amount": transaction.amount,
            "status": "pending",
            "timestamp": time.time()
        }).execute()

        # Mettre à jour les soldes
        new_balance_sender = sender.data[0]["balance"] - transaction.amount
        db.table("users").update({"balance": new_balance_sender}).eq("username", transaction.from_user).execute()

        receiver = db.table("users").select("*").eq("username", transaction.to_user).execute()
        new_balance_receiver = receiver.data[0]["balance"] + transaction.amount
        db.table("users").update({"balance": new_balance_receiver}).eq("username", transaction.to_user).execute()

        return {"message": "Transaction created", "data": tx_result.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/transactions")
def get_all_transactions():
    result = db.table("transactions").select("*").order("timestamp", desc=True).execute()
    return result.data


@app.get("/transactions/pending")
def get_pending_transactions():
    result = db.table("transactions").select("*").eq("status", "pending").execute()
    return result.data


@app.get("/transactions/user/{username}")
def get_user_transactions(username: str):
    result = db.table("transactions").select("*").or_(f"from_user.eq.{username},to_user.eq.{username}").execute()
    return result.data


@app.post("/blockchain/mine")
def mine_block():
    try:
        # Récupérer les transactions en attente
        pending = db.table("transactions").select("*").eq("status", "pending").execute()

        if not pending.data:
            raise HTTPException(status_code=400, detail="No pending transactions")

        # Récupérer le dernier bloc
        last_block = db.table("blocks").select("*").order("index", desc=True).limit(1).execute()

        if last_block.data:
            index = last_block.data[0]["index"] + 1
            previous_hash = last_block.data[0]["hash"]
        else:
            # Bloc genesis
            index = 0
            previous_hash = "0"

        # Miner le bloc (simplifié)
        timestamp = time.time()
        nonce = 0
        difficulty = 3

        while True:
            block_string = str(index) + str(timestamp) + str(pending.data) + previous_hash + str(nonce)
            block_hash = hashlib.sha256(block_string.encode()).hexdigest()

            if block_hash.startswith('0' * difficulty):
                break
            nonce += 1

        # Sauvegarder le bloc
        block_result = db.table("blocks").insert({
            "index": index,
            "timestamp": timestamp,
            "transactions": pending.data,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "hash": block_hash
        }).execute()

        # Marquer les transactions comme confirmées
        for tx in pending.data:
            db.table("transactions").update({"status": "confirmed"}).eq("id", tx["id"]).execute()

        return {"message": "Block mined", "block": block_result.data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/blockchain")
def get_blockchain():
    result = db.table("blocks").select("*").order("index", desc=False).execute()
    return result.data


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)