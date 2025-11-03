"""
Module de cryptographie pour signatures type Bitcoin (ECDSA secp256k1)
"""
import hashlib
import binascii
from ecdsa import SigningKey, VerifyingKey, SECP256k1, BadSignatureError
from typing import Tuple, Optional


class CryptoService:
    """Service de gestion des clés et signatures cryptographiques"""
    
    @staticmethod
    def generate_keypair() -> Tuple[str, str]: 
        # Générer clé privée
        private_key = SigningKey.generate(curve=SECP256k1)
        public_key = private_key.get_verifying_key()
        
        # Convertir en hex
        private_key_hex = private_key.to_string().hex()
        public_key_hex = public_key.to_string().hex()
        
        return private_key_hex, public_key_hex
    
    @staticmethod
    def sign_transaction(private_key_hex: str, transaction_data: dict) -> str: 
        try:
            # Reconstituer la clé privée
            private_key = SigningKey.from_string(
                bytes.fromhex(private_key_hex),
                curve=SECP256k1
            )
            
            # Créer le message à signer (hash des données de transaction)
            message = CryptoService._create_transaction_message(transaction_data)
            message_hash = hashlib.sha256(message.encode()).digest()
            
            # Signer
            signature = private_key.sign(message_hash)
            
            return signature.hex()
        except Exception as e:
            raise ValueError(f"Erreur lors de la signature: {str(e)}")
    
    @staticmethod
    def verify_signature(public_key_hex: str, transaction_data: dict, signature_hex: str) -> bool: 
        try:
            # Reconstituer la clé publique
            public_key = VerifyingKey.from_string(
                bytes.fromhex(public_key_hex),
                curve=SECP256k1
            )
            
            # Recréer le message
            message = CryptoService._create_transaction_message(transaction_data)
            message_hash = hashlib.sha256(message.encode()).digest()
            
            # Vérifier la signature
            signature = bytes.fromhex(signature_hex)
            public_key.verify(signature, message_hash)
            
            return True
        except (BadSignatureError, ValueError, binascii.Error):
            return False
    
    @staticmethod
    def _create_transaction_message(transaction_data: dict) -> str: 
        return (
            f"{transaction_data['from_address']}|"
            f"{transaction_data['to_address']}|"
            f"{transaction_data['amount']}|"
            f"{transaction_data['timestamp']}"
        )
    
    @staticmethod
    def public_key_to_address(public_key_hex: str) -> str: 
        pubkey_bytes = bytes.fromhex(public_key_hex)
        hash1 = hashlib.sha256(pubkey_bytes).digest()
        hash2 = hashlib.sha256(hash1).hexdigest()
        return hash2[:40]  # Prendre les 40 premiers caractères
    
    @staticmethod
    def validate_private_key(private_key_hex: str) -> bool:
        """Vérifie qu'une clé privée est valide"""
        try:
            SigningKey.from_string(
                bytes.fromhex(private_key_hex),
                curve=SECP256k1
            )
            return True
        except:
            return False
    
    @staticmethod
    def get_public_from_private(private_key_hex: str) -> str: 
        try:
            private_key = SigningKey.from_string(
                bytes.fromhex(private_key_hex),
                curve=SECP256k1
            )
            public_key = private_key.get_verifying_key()
            return public_key.to_string().hex()
        except Exception as e:
            raise ValueError(f"Clé privée invalide: {str(e)}")


# Instance globale
crypto_service = CryptoService()
