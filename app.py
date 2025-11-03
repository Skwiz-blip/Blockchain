from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from database import get_db
import hashlib
import time
from typing import Optional
import ecdsa
import binascii

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En production: mettre votre domaine
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = get_db()


# ==================== MODELS ====================
class UserRegister(BaseModel):
    username: Optional[str] = None
    public_key: str


class TransactionSubmit(BaseModel):
    from_address: str
    to_address: str
    amount: float
    timestamp: int
    signature: str


class MineConfig(BaseModel):
    difficulty: Optional[int] = 3
    miner_address: Optional[str] = None


# ==================== CRYPTO UTILITIES ====================
def simple_hash(text: str) -> str:
    """Simple hash function for address derivation"""
    hash_val = 0
    for char in text:
        hash_val = ((hash_val << 5) - hash_val) + ord(char)
        hash_val = hash_val & 0xFFFFFFFF
    return format(abs(hash_val), '064x')[:40]


def verify_signature(public_key: str, signature: str, message: str) -> bool:
    """Verify transaction signature using ECDSA"""
    try:
        from ecdsa import VerifyingKey, SECP256k1, BadSignatureError
        import hashlib

        # Reconstituer la clé publique
        vk = VerifyingKey.from_string(bytes.fromhex(public_key), curve=SECP256k1)

        # Hash du message
        message_hash = hashlib.sha256(message.encode()).digest()

        # Vérifier la signature
        vk.verify(bytes.fromhex(signature), message_hash)

        return True

    except (BadSignatureError, ValueError, Exception) as e:
        print(f"Signature verification failed: {e}")
        return False

def calculate_block_hash(index: int, timestamp: int, transactions: list, previous_hash: str, nonce: int) -> str:
    """Calculate block hash"""
    block_string = str(index) + str(timestamp) + str(transactions) + previous_hash + str(nonce)
    return hashlib.sha256(block_string.encode()).hexdigest()


# ==================== BLOCKCHAIN VALIDATION ====================
def validate_blockchain(difficulty: int = 3) -> tuple[bool, str]:
    """Validate entire blockchain"""
    try:
        blocks = db.table("blocks").select("*").order("index", desc=False).execute()

        if not blocks.data:
            return True, "Blockchain is empty"

        # Check genesis block
        genesis = blocks.data[0]
        if genesis["index"] != 0 or genesis["previous_hash"] != "0":
            return False, "Invalid genesis block"

        # Validate all blocks
        for i in range(1, len(blocks.data)):
            current = blocks.data[i]
            previous = blocks.data[i - 1]

            # Check index
            if current["index"] != previous["index"] + 1:
                return False, f"Invalid block index at block {current['index']}"

            # Check previous hash
            if current["previous_hash"] != previous["hash"]:
                return False, f"Invalid previous hash at block {current['index']}"

            # Check hash
            calculated_hash = calculate_block_hash(
                current["index"],
                current["timestamp"],
                current["transactions"],
                current["previous_hash"],
                current["nonce"]
            )

            if calculated_hash != current["hash"]:
                return False, f"Invalid hash at block {current['index']}"

            # Check proof of work
            if not current["hash"].startswith('0' * difficulty):
                return False, f"Invalid proof of work at block {current['index']}"

        return True, "Blockchain is valid"

    except Exception as e:
        return False, f"Validation error: {str(e)}"


# ==================== USER BALANCE ====================
def get_user_balance(public_key: str) -> dict:
    """Calculate user balance from transactions"""
    try:
        # Get all confirmed transactions
        confirmed_txs = db.table("transactions").select("*").eq("status", "confirmed").execute()

        # Get pending transactions
        pending_txs = db.table("transactions").select("*").eq("status", "pending").execute()

        confirmed_received = sum(
            float(tx["amount"]) for tx in confirmed_txs.data
            if tx["to_address"] == public_key
        )

        confirmed_sent = sum(
            float(tx["amount"]) for tx in confirmed_txs.data
            if tx["from_address"] == public_key
        )

        pending_received = sum(
            float(tx["amount"]) for tx in pending_txs.data
            if tx["to_address"] == public_key
        )

        pending_sent = sum(
            float(tx["amount"]) for tx in pending_txs.data
            if tx["from_address"] == public_key
        )

        confirmed_balance = confirmed_received - confirmed_sent
        pending_balance = pending_received - pending_sent
        available_balance = confirmed_balance

        return {
            "confirmed": confirmed_balance,
            "pending": pending_balance,
            "available": available_balance,
            "total": confirmed_balance + pending_balance
        }

    except Exception as e:
        print(f"Balance calculation error: {e}")
        return {"confirmed": 0, "pending": 0, "available": 0, "total": 0}


# ==================== MINING LOGIC ====================
def mine_new_block(difficulty: int = 3, miner_address: str = None):
    """Mine a new block with mining reward"""
    try:
        # Get pending transactions
        pending = db.table("transactions").select("*").eq("status", "pending").execute()

        if not pending.data:
            return {"message": "No pending transactions", "success": False}

        # Get last block
        last_block = db.table("blocks").select("*").order("index", desc=True).limit(1).execute()

        if last_block.data:
            index = last_block.data[0]["index"] + 1
            previous_hash = last_block.data[0]["hash"]
        else:
            # Genesis block
            index = 0
            previous_hash = "0"

        # Add mining reward
        mining_reward = 50.0
        transactions_to_mine = list(pending.data)

        if miner_address:
            reward_tx = {
                "from_address": "COINBASE",
                "to_address": miner_address,
                "amount": mining_reward,
                "status": "confirmed",
                "timestamp": int(time.time()),
                "signature": "MINING_REWARD"
            }
            transactions_to_mine.append(reward_tx)

        # Proof of Work
        timestamp = int(time.time())
        nonce = 0

        print(f"⛏️  Mining block {index} with difficulty {difficulty}...")
        start_time = time.time()

        while True:
            block_hash = calculate_block_hash(index, timestamp, transactions_to_mine, previous_hash, nonce)

            if block_hash.startswith('0' * difficulty):
                break

            nonce += 1

            # Timeout after 60 seconds
            if time.time() - start_time > 60:
                raise Exception("Mining timeout - reduce difficulty")

        mining_time = time.time() - start_time

        # Save block
        block_result = db.table("blocks").insert({
            "index": index,
            "timestamp": timestamp,
            "transactions": transactions_to_mine,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "hash": block_hash
        }).execute()

        # Confirm transactions
        for tx in pending.data:
            db.table("transactions").update({"status": "confirmed"}).eq("id", tx["id"]).execute()

        # Save mining reward transaction
        if miner_address:
            db.table("transactions").insert({
                "from_address": "COINBASE",
                "to_address": miner_address,
                "amount": mining_reward,
                "status": "confirmed",
                "timestamp": timestamp,
                "signature": "MINING_REWARD"
            }).execute()

        print(f"✅ Block {index} mined in {mining_time:.2f}s")

        return {
            "message": "Block mined successfully",
            "success": True,
            "block": block_result.data[0],
            "mining_time": mining_time,
            "transactions_count": len(pending.data),
            "mining_reward": mining_reward if miner_address else 0
        }

    except Exception as e:
        print(f"❌ Mining error: {str(e)}")
        return {"message": str(e), "success": False}


# ==================== ROUTES ====================

@app.get("/")
def read_root():
    return {
        "message": "Surf Chain API",
        "status": "running",
        "version": "1.0"
    }


# ==================== USER ROUTES ====================

@app.post("/users/register")
def register_user(user: UserRegister):
    """Register a new user with their public key"""
    try:
        # Check if public key already exists
        existing = db.table("users").select("*").eq("public_key", user.public_key).execute()
        if existing.data:
            return {"message": "User already registered", "user": existing.data[0]}

        # Create user
        user_data = {"public_key": user.public_key}
        if user.username:
            user_data["username"] = user.username

        result = db.table("users").insert(user_data).execute()

        # Give initial balance of 50 (via a transaction from COINBASE)
        initial_tx = db.table("transactions").insert({
            "from_address": "COINBASE",
            "to_address": user.public_key,
            "amount": 50.0,
            "status": "confirmed",
            "timestamp": int(time.time()),
            "signature": "INITIAL_BALANCE"
        }).execute()

        return {
            "message": "User registered successfully",
            "user": result.data[0],
            "initial_balance": 50.0
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/users")
def get_all_users():
    """Get all registered users"""
    result = db.table("users").select("*").execute()
    return result.data


@app.get("/users/{public_key}")
def get_user(public_key: str):
    """Get user by public key"""
    result = db.table("users").select("*").eq("public_key", public_key).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="User not found")
    return result.data[0]


# ==================== BALANCE ROUTES ====================

@app.get("/balance/{public_key}")
def get_balance(public_key: str):
    """Get balance for a public key"""
    balance = get_user_balance(public_key)
    return balance


# ==================== TRANSACTION ROUTES ====================

@app.post("/transactions/submit")
def submit_transaction(tx: TransactionSubmit):
    """Submit a signed transaction"""
    try:
        # Verify sender exists (or register them)
        sender = db.table("users").select("*").eq("public_key", tx.from_address).execute()
        if not sender.data:
            # Auto-register sender
            db.table("users").insert({"public_key": tx.from_address}).execute()

        # Verify receiver exists (or register them)
        receiver = db.table("users").select("*").eq("public_key", tx.to_address).execute()
        if not receiver.data:
            # Auto-register receiver
            db.table("users").insert({"public_key": tx.to_address}).execute()

        # Check balance
        balance = get_user_balance(tx.from_address)
        if balance["available"] < tx.amount:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient balance. Available: {balance['available']}, Required: {tx.amount}"
            )

        # Verify signature
        message = f"{tx.from_address}|{tx.to_address}|{tx.amount}|{tx.timestamp}"
        if not verify_signature(tx.from_address, tx.signature, message):
            raise HTTPException(status_code=400, detail="Invalid signature")

        # Create transaction
        result = db.table("transactions").insert({
            "from_address": tx.from_address,
            "to_address": tx.to_address,
            "amount": tx.amount,
            "timestamp": tx.timestamp,
            "signature": tx.signature,
            "status": "pending"
        }).execute()

        return {
            "message": "Transaction submitted successfully",
            "transaction": result.data[0],
            "status": "pending"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/transactions")
def get_all_transactions():
    """Get all transactions"""
    result = db.table("transactions").select("*").order("timestamp", desc=True).execute()
    return result.data


@app.get("/transactions/pending")
def get_pending_transactions():
    """Get pending transactions"""
    result = db.table("transactions").select("*").eq("status", "pending").execute()
    return result.data


@app.get("/transactions/confirmed")
def get_confirmed_transactions():
    """Get confirmed transactions"""
    result = db.table("transactions").select("*").eq("status", "confirmed").order("timestamp", desc=True).execute()
    return result.data


@app.get("/transactions/address/{address}")
def get_address_transactions(address: str):
    """Get all transactions for an address"""
    result = db.table("transactions").select("*").or_(f"from_address.eq.{address},to_address.eq.{address}").order(
        "timestamp", desc=True).execute()
    return result.data


@app.get("/transactions/{tx_id}")
def get_transaction(tx_id: str):
    """Get transaction by ID"""
    result = db.table("transactions").select("*").eq("id", tx_id).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return result.data[0]


# ==================== BLOCKCHAIN ROUTES ====================

@app.post("/blockchain/mine")
def mine_block(config: MineConfig):
    """Mine a new block"""
    result = mine_new_block(config.difficulty, config.miner_address)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])

    return result


@app.get("/blockchain")
def get_blockchain():
    """Get entire blockchain"""
    result = db.table("blocks").select("*").order("index", desc=False).execute()
    return result.data


@app.get("/blockchain/latest")
def get_latest_block():
    """Get latest block"""
    result = db.table("blocks").select("*").order("index", desc=True).limit(1).execute()
    if not result.data:
        return {"message": "No blocks mined yet"}
    return result.data[0]


@app.get("/blockchain/block/{block_index}")
def get_block(block_index: int):
    """Get block by index"""
    result = db.table("blocks").select("*").eq("index", block_index).execute()
    if not result.data:
        raise HTTPException(status_code=404, detail="Block not found")
    return result.data[0]


@app.post("/blockchain/validate")
def validate_blockchain_endpoint():
    """Validate blockchain integrity"""
    is_valid, message = validate_blockchain()
    return {
        "is_valid": is_valid,
        "message": message
    }


@app.get("/blockchain/stats")
def get_blockchain_stats():
    """Get blockchain statistics"""
    try:
        blocks = db.table("blocks").select("*").execute()
        pending = db.table("transactions").select("*").eq("status", "pending").execute()
        confirmed = db.table("transactions").select("*").eq("status", "confirmed").execute()
        users = db.table("users").select("*").execute()

        total_volume = sum(
            float(tx["amount"]) for tx in confirmed.data
            if tx["from_address"] != "COINBASE"
        )

        last_block_index = blocks.data[-1]["index"] if blocks.data else None

        return {
            "total_blocks": len(blocks.data),
            "pending_transactions": len(pending.data),
            "confirmed_transactions": len(confirmed.data),
            "total_users": len(users.data),
            "total_volume": total_volume,
            "last_block_index": last_block_index,
            "last_block": blocks.data[-1] if blocks.data else None,
            "blockchain_valid": validate_blockchain()[0]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)