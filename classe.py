import hashlib
import time

class Block:
    def __init__(self, index, timestamp, data, previous_hash):
        self.index = index
        self.timestamp = timestamp
        self.data = data
        self.previous_hash = previous_hash
        self.nonce = 0
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        block_string = str(self.index) + str(self.timestamp) + str(self.data) + str(self.previous_hash) + str(
            self.nonce)
        return hashlib.sha256(block_string.encode()).hexdigest()


def hash_starts_with_zeros(hash_str, difficulty):
    return hash_str.startswith('0' * difficulty)

class Blockchain:
    def __init__(self):
        self.chain = [self.create_genesis_block()]

    def create_genesis_block(self):
        return Block(0, time.time(), "Genesis Block", "0")

    def get_latest_block(self):
        return self.chain[-1]

    def mine_block(self, data, difficulty):
        previous_block = self.get_latest_block()
        new_block = Block(len(self.chain), time.time(), data, previous_block.hash)

        while not hash_starts_with_zeros(new_block.hash, difficulty):
            new_block.nonce += 1
            new_block.hash = new_block.calculate_hash()

        self.chain.append(new_block)
        print(f"Bloc {new_block.index} miné : {new_block.hash} (nonce : {new_block.nonce})")

if __name__ == "__main__":
    difficulty = 3
    my_blockchain = Blockchain()

    # Ajout de blocs avec preuve de travail
    print("\n Minage des blocs...\n")
    my_blockchain.mine_block("Transaction A → B", difficulty)
    my_blockchain.mine_block("Transaction B → C", difficulty)
    my_blockchain.mine_block("Transaction C → D", difficulty)

    print("AFFICHAGE DE LA BLOCKCHAIN")

    for block in my_blockchain.chain:
        print("\n🔹 Bloc", block.index)
        print("   Timestamp :", time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(block.timestamp)))
        print("   Data      :", block.data)
        print("   Prev Hash :", block.previous_hash)
        print("   Hash      :", block.hash)
        print("   Nonce     :", block.nonce)
    print(f" Blockchain créée avec succès ! Total de blocs : {len(my_blockchain.chain)}")
