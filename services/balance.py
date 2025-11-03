"""
Module de calcul des soldes depuis la blockchain (comme Bitcoin)
Pas de table de soldes - tout est calculé depuis les transactions confirmées
"""
from typing import Dict, List, Optional
from database import get_db


class BalanceService:
    """Service de calcul des soldes à partir de la blockchain"""
    
    def __init__(self):
        self.db = get_db()
    
    def get_balance(self, address: str) -> float:
        """
        Calcule le solde d'une adresse en parcourant tous les blocs confirmés
        
        Args:
            address: Clé publique (adresse) de l'utilisateur
            
        Returns:
            Solde disponible
        """
        balance = 0.0
        
        # Récupérer tous les blocs
        blocks_result = self.db.table("blocks").select("*").order("index").execute()
        
        if not blocks_result.data:
            return 0.0
        
        # Parcourir chaque bloc
        for block in blocks_result.data:
            transactions = block.get('transactions', [])
            
            for tx in transactions:
                # Seulement les transactions confirmées comptent
                if tx.get('status') != 'confirmed':
                    continue
                
                # Réception de fonds
                if tx.get('to_address') == address:
                    balance += float(tx.get('amount', 0))
                
                # Envoi de fonds
                if tx.get('from_address') == address:
                    balance -= float(tx.get('amount', 0))
        
        return balance
    
    def get_pending_amount(self, address: str) -> float:
        """
        Calcule le montant en attente (transactions pending) pour une adresse
        
        Args:
            address: Adresse de l'utilisateur
            
        Returns:
            Montant total en attente
        """
        pending = 0.0
        
        # Récupérer transactions pending
        pending_txs = self.db.table("transactions").select("*").eq("status", "pending").execute()
        
        for tx in pending_txs.data:
            if tx.get('from_address') == address:
                pending += float(tx.get('amount', 0))
        
        return pending
    
    def get_available_balance(self, address: str) -> float:
        """
        Calcule le solde disponible (confirmé - pending)
        
        Args:
            address: Adresse de l'utilisateur
            
        Returns:
            Solde disponible pour nouvelles transactions
        """
        confirmed = self.get_balance(address)
        pending = self.get_pending_amount(address)
        
        return confirmed - pending
    
    def get_all_balances(self) -> Dict[str, dict]:
        """
        Calcule les soldes de toutes les adresses connues
        
        Returns:
            Dict {address: {confirmed, pending, available}}
        """
        balances = {}
        
        # Récupérer tous les blocs
        blocks_result = self.db.table("blocks").select("*").order("index").execute()
        
        # Calculer soldes confirmés
        for block in blocks_result.data:
            for tx in block.get('transactions', []):
                if tx.get('status') != 'confirmed':
                    continue
                
                from_addr = tx.get('from_address')
                to_addr = tx.get('to_address')
                amount = float(tx.get('amount', 0))
                
                # Initialiser si nécessaire
                if from_addr not in balances:
                    balances[from_addr] = {'confirmed': 0.0, 'pending': 0.0, 'available': 0.0}
                if to_addr not in balances:
                    balances[to_addr] = {'confirmed': 0.0, 'pending': 0.0, 'available': 0.0}
                
                # Mettre à jour soldes
                balances[from_addr]['confirmed'] -= amount
                balances[to_addr]['confirmed'] += amount
        
        # Ajouter les montants pending
        pending_txs = self.db.table("transactions").select("*").eq("status", "pending").execute()
        
        for tx in pending_txs.data:
            from_addr = tx.get('from_address')
            if from_addr not in balances:
                balances[from_addr] = {'confirmed': 0.0, 'pending': 0.0, 'available': 0.0}
            
            balances[from_addr]['pending'] += float(tx.get('amount', 0))
        
        # Calculer disponible
        for addr in balances:
            balances[addr]['available'] = balances[addr]['confirmed'] - balances[addr]['pending']
        
        return balances
    
    def get_utxos(self, address: str) -> List[dict]:
        """
        Récupère les UTXO (Unspent Transaction Outputs) pour une adresse
        Simplifié ici - dans Bitcoin réel c'est plus complexe
        
        Args:
            address: Adresse de l'utilisateur
            
        Returns:
            Liste des transactions non dépensées
        """
        utxos = []
        
        blocks_result = self.db.table("blocks").select("*").order("index").execute()
        
        for block in blocks_result.data:
            for tx in block.get('transactions', []):
                if tx.get('status') == 'confirmed' and tx.get('to_address') == address:
                    # Vérifier si déjà dépensé
                    # (simplifié - dans Bitcoin réel on track les inputs/outputs)
                    utxos.append({
                        'tx_id': tx.get('id'),
                        'amount': tx.get('amount'),
                        'block_index': block['index'],
                        'confirmations': len(blocks_result.data) - block['index']
                    })
        
        return utxos


# Instance globale
balance_service = BalanceService()
