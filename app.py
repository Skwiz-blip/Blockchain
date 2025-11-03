from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from database import get_db
import time
from typing import Optional, List

# Import des services
from services.crypto import crypto_service
from services.validation import validation_service
from services.balance import balance_service
from services.mining import mining_service

# Import des modèles
from models.schemas import (
    KeyPairResponse,
    TransactionCreate,
    TransactionSign,
    TransactionVerify,
    MineConfig,
    BalanceResponse,
    BlockchainStats,
    ValidationResult
)

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = get_db()


# ==================== CONFIGURATION ====================
DEFAULT_DIFFICULTY = 3


# Note: La logique de minage est maintenant dans services/mining.py


# ==================== ROUTES ====================

@app.get("/")
def read_root():
    return {
        "message": "Blockchain API",
        "status": "running",
        "version": "2.0"
    }


@app.post("/crypto/generate-keypair", response_model=KeyPairResponse)
def generate_keypair():
    """Génère une paire de clés ECDSA (comme Bitcoin)"""
    try:
        private_key, public_key = crypto_service.generate_keypair()
        address = crypto_service.public_key_to_address(public_key)
        
        return KeyPairResponse(
            private_key=private_key,
            public_key=public_key,
            address=address
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/balance/{address}", response_model=BalanceResponse)
def get_balance(address: str):
    """Récupère le solde d'une adresse (calculé depuis la blockchain)"""
    try:
        confirmed = balance_service.get_balance(address)
        pending = balance_service.get_pending_amount(address)
        available = balance_service.get_available_balance(address)
        
        return BalanceResponse(
            address=address,
            confirmed=confirmed,
            pending=pending,
            available=available
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/balances")
def get_all_balances():
    """Récupère tous les soldes (calculés depuis la blockchain)"""
    try:
        balances = balance_service.get_all_balances()
        return balances
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/transactions/sign")
def sign_transaction(tx_sign: TransactionSign):
    """Signe une transaction côté serveur (pour dev - en prod le client signe)"""
    try:
        # Récupérer la clé publique depuis la clé privée
        public_key = crypto_service.get_public_from_private(tx_sign.private_key)
        
        # Créer les données de transaction
        transaction_data = {
            'from_address': public_key,
            'to_address': tx_sign.to_address,
            'amount': tx_sign.amount,
            'timestamp': int(time.time())
        }
        
        # Signer
        signature = crypto_service.sign_transaction(tx_sign.private_key, transaction_data)
        
        return {
            "transaction": transaction_data,
            "signature": signature,
            "info": "Use POST /transactions/submit to broadcast this transaction"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/transactions/submit")
def submit_transaction(transaction: TransactionCreate):
    """Soumet une transaction signée à la blockchain (mempool)"""
    try:
        # Récupérer la blockchain pour vérifier le solde
        blocks = db.table("blocks").select("*").order("index").execute()
        
        # Valider la transaction
        is_valid, error = validation_service.validate_transaction(
            transaction.dict(),
            check_balance=True,
            blockchain=blocks.data
        )
        
        if not is_valid:
            raise HTTPException(status_code=400, detail=f"Transaction invalide: {error}")
        
        # Vérifier le solde disponible
        available = balance_service.get_available_balance(transaction.from_address)
        if available < transaction.amount:
            raise HTTPException(
                status_code=400,
                detail=f"Solde insuffisant: {available} disponible, {transaction.amount} requis"
            )
        
        # Ajouter à la mempool (transactions pending)
        tx_result = db.table("transactions").insert({
            "from_address": transaction.from_address,
            "to_address": transaction.to_address,
            "amount": transaction.amount,
            "timestamp": transaction.timestamp,
            "signature": transaction.signature,
            "status": "pending"
        }).execute()
        
        return {
            "message": "Transaction ajoutée à la mempool",
            "transaction_id": tx_result.data[0]["id"],
            "status": "pending",
            "info": "La transaction sera confirmée au prochain bloc miné"
        }
    except HTTPException:
        raise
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


@app.get("/transactions/address/{address}")
def get_address_transactions(address: str):
    """Récupère toutes les transactions d'une adresse"""
    result = db.table("transactions").select("*").or_(f"from_address.eq.{address},to_address.eq.{address}").execute()
    return result.data


@app.post("/transactions/verify", response_model=ValidationResult)
def verify_transaction(tx: TransactionVerify):
    """Vérifie qu'une transaction est valide (n'importe qui peut vérifier)"""
    try:
        is_valid, message = validation_service.validate_transaction(
            tx.dict(),
            check_balance=False
        )
        
        return ValidationResult(
            is_valid=is_valid,
            message=message
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/blockchain/mine")
def mine_block(config: Optional[MineConfig] = None):
    """Mine un nouveau bloc manuellement"""
    difficulty = config.difficulty if config else DEFAULT_DIFFICULTY

    result = mining_service.mine_pending_transactions(difficulty=difficulty)

    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])

    return result


@app.post("/blockchain/mine-background")
def mine_block_background(background_tasks: BackgroundTasks, config: Optional[MineConfig] = None):
    """Mine un bloc en arrière-plan (non-bloquant)"""
    difficulty = config.difficulty if config else DEFAULT_DIFFICULTY

    # Vérifier s'il y a des transactions
    pending = db.table("transactions").select("*").eq("status", "pending").execute()
    if not pending.data:
        raise HTTPException(status_code=400, detail="No pending transactions")

    background_tasks.add_task(mining_service.mine_pending_transactions, difficulty)

    return {
        "message": "Mining started in background",
        "pending_transactions": len(pending.data)
    }


@app.get("/blockchain/mining-info")
def get_mining_info():
    """Informations sur l'état du minage"""
    return mining_service.get_mining_info()


@app.get("/blockchain")
def get_blockchain():
    result = db.table("blocks").select("*").order("index", desc=False).execute()
    return result.data


@app.get("/blockchain/stats", response_model=BlockchainStats)
def get_blockchain_stats():
    """Statistiques de la blockchain"""
    blocks = db.table("blocks").select("*").execute()
    pending = db.table("transactions").select("*").eq("status", "pending").execute()
    confirmed = db.table("transactions").select("*").eq("status", "confirmed").execute()
    mining_info = mining_service.get_mining_info()

    last_block = blocks.data[-1] if blocks.data else None

    return BlockchainStats(
        total_blocks=len(blocks.data),
        pending_transactions=len(pending.data),
        confirmed_transactions=len(confirmed.data),
        last_block_hash=last_block["hash"] if last_block else None,
        last_block_index=last_block["index"] if last_block else None,
        mining_in_progress=mining_info["mining_in_progress"]
    )


@app.post("/blockchain/validate", response_model=ValidationResult)
def validate_blockchain():
    """Valide toute la blockchain (n'importe qui peut vérifier)"""
    try:
        blocks = db.table("blocks").select("*").order("index").execute()
        
        if not blocks.data:
            return ValidationResult(
                is_valid=True,
                message="Blockchain vide (pas encore de blocs)"
            )
        
        is_valid, message = validation_service.validate_blockchain(
            blocks.data,
            difficulty=DEFAULT_DIFFICULTY
        )
        
        return ValidationResult(
            is_valid=is_valid,
            message=message,
            details={"total_blocks": len(blocks.data)}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)