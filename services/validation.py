"""
Module de validation de transactions et blockchain (comme Bitcoin)
"""
import hashlib
import time
from typing import List, Dict, Optional, Tuple
from services.crypto import crypto_service


class ValidationService:
    """Service de validation de transactions et de la blockchain"""
    
    @staticmethod
    def validate_transaction(transaction: dict, check_balance: bool = True, blockchain: List[dict] = None) -> Tuple[bool, str]:
        """
        Valide une transaction (vérification publique comme Bitcoin)
        
        Args:
            transaction: Dict avec from_address, to_address, amount, timestamp, signature
            check_balance: Si True, vérifie que l'expéditeur a les fonds
            blockchain: Liste des blocs pour calculer le solde
            
        Returns:
            Tuple[is_valid, error_message]
        """
        # Vérifications basiques
        if not transaction.get('from_address'):
            return False, "from_address manquant"
        
        if not transaction.get('to_address'):
            return False, "to_address manquant"
        
        if transaction['from_address'] == transaction['to_address']:
            return False, "Impossible d'envoyer à soi-même"
        
        # Vérifier montant
        try:
            amount = float(transaction['amount'])
            if amount <= 0:
                return False, "Le montant doit être positif"
        except (ValueError, TypeError):
            return False, "Montant invalide"
        
        # Vérifier timestamp
        if not transaction.get('timestamp'):
            return False, "Timestamp manquant"
        
        # Vérifier signature
        if not transaction.get('signature'):
            return False, "Signature manquante"
        
        transaction_data = {
            'from_address': transaction['from_address'],
            'to_address': transaction['to_address'],
            'amount': transaction['amount'],
            'timestamp': transaction['timestamp']
        }
        
        is_valid_signature = crypto_service.verify_signature(
            transaction['from_address'],
            transaction_data,
            transaction['signature']
        )
        
        if not is_valid_signature:
            return False, "Signature invalide"
        
        # Vérifier le solde si demandé
        if check_balance and blockchain is not None:
            balance = ValidationService.calculate_balance(
                transaction['from_address'],
                blockchain
            )
            
            if balance < amount:
                return False, f"Solde insuffisant ({balance} disponible, {amount} requis)"
        
        return True, "Transaction valide"
    
    @staticmethod
    def calculate_balance(address: str, blockchain: List[dict]) -> float:
        """
        Calcule le solde d'une adresse en parcourant toute la blockchain
        (comme Bitcoin - pas de table de soldes)
        
        Args:
            address: Adresse (clé publique) de l'utilisateur
            blockchain: Liste complète des blocs
            
        Returns:
            Solde calculé
        """
        balance = 0.0
        
        for block in blockchain:
            # Parcourir les transactions de chaque bloc
            transactions = block.get('transactions', [])
            
            for tx in transactions:
                # Ignorer les transactions non confirmées
                if tx.get('status') != 'confirmed':
                    continue
                
                # Si l'adresse reçoit des fonds
                if tx.get('to_address') == address:
                    balance += float(tx.get('amount', 0))
                
                # Si l'adresse envoie des fonds
                if tx.get('from_address') == address:
                    balance -= float(tx.get('amount', 0))
        
        return balance
    
    @staticmethod
    def validate_block(block: dict, previous_block: Optional[dict] = None, difficulty: int = 3) -> Tuple[bool, str]:
        """
        Valide un bloc complet
        
        Args:
            block: Bloc à valider
            previous_block: Bloc précédent (pour vérifier le chaînage)
            difficulty: Difficulté PoW attendue
            
        Returns:
            Tuple[is_valid, error_message]
        """
        # Vérifier les champs obligatoires
        required_fields = ['index', 'timestamp', 'transactions', 'previous_hash', 'nonce', 'hash']
        for field in required_fields:
            if field not in block:
                return False, f"Champ {field} manquant"
        
        # Vérifier le chaînage avec le bloc précédent
        if previous_block:
            if block['previous_hash'] != previous_block['hash']:
                return False, "previous_hash ne correspond pas au hash du bloc précédent"
            
            if block['index'] != previous_block['index'] + 1:
                return False, "Index de bloc invalide"
        else:
            # Genesis block
            if block['index'] != 0:
                return False, "Le premier bloc doit avoir l'index 0"
            if block['previous_hash'] != "0":
                return False, "Le genesis block doit avoir previous_hash='0'"
        
        # Recalculer le hash et vérifier
        calculated_hash = ValidationService._calculate_block_hash(block)
        if calculated_hash != block['hash']:
            return False, "Hash du bloc invalide"
        
        # Vérifier la preuve de travail
        if not block['hash'].startswith('0' * difficulty):
            return False, f"Preuve de travail invalide (difficulté {difficulty} requise)"
        
        # Vérifier toutes les transactions du bloc
        for tx in block.get('transactions', []):
            is_valid, error = ValidationService.validate_transaction(tx, check_balance=False)
            if not is_valid:
                return False, f"Transaction invalide dans le bloc: {error}"
        
        return True, "Bloc valide"
    
    @staticmethod
    def validate_blockchain(blockchain: List[dict], difficulty: int = 3) -> Tuple[bool, str]:
        """
        Valide toute la blockchain (vérification complète comme Bitcoin)
        
        Args:
            blockchain: Liste complète des blocs
            difficulty: Difficulté PoW
            
        Returns:
            Tuple[is_valid, error_message]
        """
        if not blockchain:
            return False, "Blockchain vide"
        
        # Vérifier chaque bloc
        previous_block = None
        for i, block in enumerate(blockchain):
            is_valid, error = ValidationService.validate_block(block, previous_block, difficulty)
            if not is_valid:
                return False, f"Bloc {i} invalide: {error}"
            
            previous_block = block
        
        # Vérifier qu'il n'y a pas de double dépense
        spent_outputs = set()
        for block in blockchain:
            for tx in block.get('transactions', []):
                # Créer un identifiant unique pour cette sortie
                output_id = f"{tx.get('from_address')}:{tx.get('timestamp')}"
                if output_id in spent_outputs:
                    return False, f"Double dépense détectée: {output_id}"
                spent_outputs.add(output_id)
        
        return True, "Blockchain valide"
    
    @staticmethod
    def _calculate_block_hash(block: dict) -> str:
        """
        Recalcule le hash d'un bloc pour vérification
        """
        block_string = (
            str(block['index']) +
            str(block['timestamp']) +
            str(block['transactions']) +
            str(block['previous_hash']) +
            str(block['nonce'])
        )
        return hashlib.sha256(block_string.encode()).hexdigest()
    
    @staticmethod
    def get_transaction_by_hash(tx_hash: str, blockchain: List[dict]) -> Optional[dict]:
        """
        Recherche une transaction par son hash dans la blockchain
        """
        for block in blockchain:
            for tx in block.get('transactions', []):
                tx_data = f"{tx['from_address']}{tx['to_address']}{tx['amount']}{tx['timestamp']}"
                if hashlib.sha256(tx_data.encode()).hexdigest() == tx_hash:
                    return tx
        return None


# Instance globale
validation_service = ValidationService()
