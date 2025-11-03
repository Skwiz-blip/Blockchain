"""
Modèles Pydantic pour l'API Blockchain
"""
from pydantic import BaseModel, Field, validator
from typing import Optional
from decimal import Decimal


class KeyPairResponse(BaseModel):
    """Réponse de génération de clés"""
    private_key: str = Field(..., description="Clé privée (À GARDER SECRÈTE)")
    public_key: str = Field(..., description="Clé publique (adresse publique)")
    address: str = Field(..., description="Adresse dérivée de la clé publique")


class TransactionCreate(BaseModel):
    """Création de transaction (signée par le client)"""
    from_address: str = Field(..., description="Clé publique de l'expéditeur")
    to_address: str = Field(..., description="Clé publique du destinataire")
    amount: float = Field(..., gt=0, description="Montant à transférer (> 0)")
    timestamp: int = Field(..., description="Timestamp Unix")
    signature: str = Field(..., description="Signature ECDSA de la transaction")
    
    @validator('from_address', 'to_address')
    def validate_address(cls, v):
        if not v or len(v) < 10:
            raise ValueError("Adresse invalide")
        return v
    
    @validator('signature')
    def validate_signature(cls, v):
        if not v or len(v) < 10:
            raise ValueError("Signature invalide")
        return v


class TransactionSign(BaseModel):
    """Données pour signer une transaction côté client"""
    private_key: str = Field(..., description="Clé privée de l'expéditeur")
    to_address: str = Field(..., description="Clé publique du destinataire")
    amount: float = Field(..., gt=0, description="Montant à transférer")
    
    @validator('amount')
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError("Le montant doit être positif")
        return v


class TransactionVerify(BaseModel):
    """Vérification de transaction"""
    from_address: str
    to_address: str
    amount: float
    timestamp: int
    signature: str


class MineConfig(BaseModel):
    """Configuration de minage"""
    difficulty: Optional[int] = Field(default=3, ge=1, le=10, description="Difficulté PoW (1-10)")
    
    @validator('difficulty')
    def validate_difficulty(cls, v):
        if v < 1 or v > 10:
            raise ValueError("Difficulté doit être entre 1 et 10")
        return v


class BalanceResponse(BaseModel):
    """Réponse de solde"""
    address: str
    confirmed: float = Field(..., description="Solde confirmé dans la blockchain")
    pending: float = Field(..., description="Montant en attente (transactions pending)")
    available: float = Field(..., description="Solde disponible (confirmed - pending)")


class BlockchainStats(BaseModel):
    """Statistiques de la blockchain"""
    total_blocks: int
    pending_transactions: int
    confirmed_transactions: int
    last_block_hash: Optional[str]
    last_block_index: Optional[int]
    mining_in_progress: bool


class ValidationResult(BaseModel):
    """Résultat de validation"""
    is_valid: bool
    message: str
    details: Optional[dict] = None
