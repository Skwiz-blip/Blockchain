import time
import hashlib
from database import get_db
import schedule
import logging

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

db = get_db()

# ==================== CONFIGURATION ====================
MINING_DIFFICULTY = 3  # Ajustez selon la puissance du serveur (2-4)
CHECK_INTERVAL = 30  # Vérifier toutes les 30 secondes
AUTO_MINE_ENABLED = True
MINING_REWARD = 50.0


# ==================== HELPER FUNCTIONS ====================
def calculate_block_hash(index: int, timestamp: int, transactions: list, previous_hash: str, nonce: int) -> str:
    """Calculate block hash"""
    block_string = str(index) + str(timestamp) + str(transactions) + previous_hash + str(nonce)
    return hashlib.sha256(block_string.encode()).hexdigest()


# ==================== MINING FUNCTION ====================
def mine_pending_transactions():
    """Mine pending transactions automatically"""
    try:
        # Check for pending transactions
        pending = db.table("transactions").select("*").eq("status", "pending").execute()

        if not pending.data:
            logger.info("No pending transactions to mine")
            return

        logger.info(f"Found {len(pending.data)} pending transactions. Starting mining...")

        # Get last block
        last_block = db.table("blocks").select("*").order("index", desc=True).limit(1).execute()

        if last_block.data:
            index = last_block.data[0]["index"] + 1
            previous_hash = last_block.data[0]["hash"]
        else:
            index = 0
            previous_hash = "0"

        # Prepare transactions (no miner reward in auto-mining)
        transactions_to_mine = list(pending.data)

        # Proof of Work
        timestamp = int(time.time())
        nonce = 0
        start_time = time.time()

        logger.info(f"⛏️  Mining block {index} with difficulty {MINING_DIFFICULTY}...")

        while True:
            block_hash = calculate_block_hash(index, timestamp, transactions_to_mine, previous_hash, nonce)

            if block_hash.startswith('0' * MINING_DIFFICULTY):
                break

            nonce += 1

            # Log progress every 100000 attempts
            if nonce % 100000 == 0:
                logger.info(f"Mining attempt: {nonce}")

            # Timeout after 5 minutes
            if time.time() - start_time > 300:
                logger.error("Mining timeout after 5 minutes")
                return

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

        logger.info(f"✅ Block {index} mined successfully!")
        logger.info(f"   Hash: {block_hash}")
        logger.info(f"   Nonce: {nonce}")
        logger.info(f"   Time: {mining_time:.2f}s")
        logger.info(f"   Transactions: {len(pending.data)}")

    except Exception as e:
        logger.error(f"❌ Mining error: {str(e)}")


# ==================== WORKER LOOP ====================
def run_worker():
    """Run the mining worker"""
    logger.info("=" * 60)
    logger.info("🚀 Surf Chain Mining Worker Started")
    logger.info(f"   Difficulty: {MINING_DIFFICULTY}")
    logger.info(f"   Check Interval: {CHECK_INTERVAL}s")
    logger.info(f"   Auto-mine: {AUTO_MINE_ENABLED}")
    logger.info("=" * 60)

    # Schedule periodic checks
    schedule.every(CHECK_INTERVAL).seconds.do(mine_pending_transactions)

    # First check immediately
    mine_pending_transactions()

    # Main loop
    while True:
        try:
            schedule.run_pending()
            time.sleep(1)
        except KeyboardInterrupt:
            logger.info("\n⚠️  Worker stopped by user")
            break
        except Exception as e:
            logger.error(f"Worker error: {str(e)}")
            time.sleep(5)


if __name__ == "__main__":
    if AUTO_MINE_ENABLED:
        run_worker()
    else:
        logger.info("Auto-mining is disabled in configuration")