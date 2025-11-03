"""
Module de minage unifié (Proof of Work)
"""
import hashlib
import time
from typing import Optional, List, Dict
from database import get_db
import logging

logger = logging.getLogger(__name__)


class MiningService:
    """Service de minage avec Proof of Work"""
    
    def __init__(self):
        self.db = get_db()
    
    def mine_pending_transactions(self, difficulty: int = 3, timeout: int = 300) -> Dict:
        """
        Mine les transactions en attente dans un nouveau bloc
        
        Args:
            difficulty: Nombre de zéros requis au début du hash
            timeout: Temps maximum de minage en secondes
            
        Returns:
            Dict avec résultat du minage
        """
        try:
            # Vérifier le verrou de minage (éviter double-mining)
            if not self._acquire_mining_lock():
                return {
                    "success": False,
                    "message": "Mining already in progress"
                }
            
            try:
                # Récupérer transactions pending
                pending = self.db.table("transactions").select("*").eq("status", "pending").execute()
                
                if not pending.data:
                    return {
                        "success": False,
                        "message": "No pending transactions"
                    }
                
                logger.info(f"Found {len(pending.data)} pending transactions")
                
                # Récupérer le dernier bloc
                last_block = self.db.table("blocks").select("*").order("index", desc=True).limit(1).execute()
                
                if last_block.data:
                    index = last_block.data[0]["index"] + 1
                    previous_hash = last_block.data[0]["hash"]
                else:
                    index = 0
                    previous_hash = "0"
                
                # Proof of Work
                timestamp = time.time()
                nonce = 0
                start_time = time.time()
                
                logger.info(f"⛏️  Mining block {index} with difficulty {difficulty}...")
                
                while True:
                    # Calculer hash
                    block_hash = self._calculate_hash(
                        index, timestamp, pending.data, previous_hash, nonce
                    )
                    
                    # Vérifier PoW
                    if block_hash.startswith('0' * difficulty):
                        break
                    
                    nonce += 1
                    
                    # Log progress
                    if nonce % 100000 == 0:
                        logger.info(f"Mining attempt: {nonce}")
                    
                    # Timeout
                    if time.time() - start_time > timeout:
                        raise Exception(f"Mining timeout after {timeout}s")
                
                mining_time = time.time() - start_time
                
                # Sauvegarder le bloc
                block_result = self.db.table("blocks").insert({
                    "index": index,
                    "timestamp": int(timestamp),
                    "transactions": pending.data,
                    "previous_hash": previous_hash,
                    "nonce": nonce,
                    "hash": block_hash
                }).execute()
                
                # Confirmer les transactions
                tx_ids = [tx["id"] for tx in pending.data]
                for tx_id in tx_ids:
                    self.db.table("transactions").update({"status": "confirmed"}).eq("id", tx_id).execute()
                
                logger.info(f"✅ Block {index} mined successfully!")
                logger.info(f"   Hash: {block_hash}")
                logger.info(f"   Nonce: {nonce}")
                logger.info(f"   Time: {mining_time:.2f}s")
                logger.info(f"   Transactions: {len(pending.data)}")
                
                return {
                    "success": True,
                    "message": "Block mined successfully",
                    "block": block_result.data[0],
                    "mining_time": mining_time,
                    "transactions_count": len(pending.data),
                    "nonce": nonce,
                    "difficulty": difficulty
                }
                
            finally:
                # Toujours libérer le verrou
                self._release_mining_lock()
                
        except Exception as e:
            logger.error(f"❌ Mining error: {str(e)}")
            return {
                "success": False,
                "message": str(e)
            }
    
    def _calculate_hash(self, index: int, timestamp: float, transactions: List[dict], 
                       previous_hash: str, nonce: int) -> str:
        """Calcule le hash d'un bloc"""
        block_string = (
            str(index) +
            str(timestamp) +
            str(transactions) +
            str(previous_hash) +
            str(nonce)
        )
        return hashlib.sha256(block_string.encode()).hexdigest()
    
    def _acquire_mining_lock(self) -> bool:
        """
        Tente d'acquérir le verrou de minage
        Returns True si succès, False si déjà verrouillé
        """
        try:
            # Vérifier si un verrou existe déjà
            lock = self.db.table("locks").select("*").eq("name", "mining").execute()
            
            if lock.data:
                # Vérifier si le verrou est expiré (> 10 minutes)
                lock_time = lock.data[0].get('acquired_at')
                # Si lock trop ancien, le supprimer et réessayer
                # (simplifié - dans un vrai système utiliser des timestamps)
                
                return False
            
            # Créer le verrou
            self.db.table("locks").insert({
                "name": "mining",
                "holder": f"process_{time.time()}"
            }).execute()
            
            return True
            
        except Exception as e:
            logger.warning(f"Lock acquisition failed: {str(e)}")
            # Si erreur (table n'existe pas), continuer quand même
            return True
    
    def _release_mining_lock(self):
        """Libère le verrou de minage"""
        try:
            self.db.table("locks").delete().eq("name", "mining").execute()
        except Exception as e:
            logger.warning(f"Lock release failed: {str(e)}")
    
    def get_mining_info(self) -> Dict:
        """Retourne les infos de minage actuelles"""
        pending = self.db.table("transactions").select("*").eq("status", "pending").execute()
        blocks = self.db.table("blocks").select("*").execute()
        
        last_block = None
        if blocks.data:
            last_block = max(blocks.data, key=lambda b: b['index'])
        
        return {
            "pending_transactions": len(pending.data),
            "total_blocks": len(blocks.data),
            "last_block_index": last_block['index'] if last_block else None,
            "last_block_hash": last_block['hash'] if last_block else None,
            "mining_in_progress": self._is_mining_locked()
        }
    
    def _is_mining_locked(self) -> bool:
        """Vérifie si le minage est en cours"""
        try:
            lock = self.db.table("locks").select("*").eq("name", "mining").execute()
            return len(lock.data) > 0
        except:
            return False


# Instance globale
mining_service = MiningService()
