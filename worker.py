import time
from database import get_db
import schedule
import logging
from services.mining import mining_service

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

db = get_db()

# ==================== CONFIGURATION ====================
MINING_DIFFICULTY = 3
CHECK_INTERVAL = 30  # Vérifier toutes les 30 secondes
AUTO_MINE_ENABLED = True


# ==================== MINING FUNCTION ====================
def mine_pending_transactions():
    """Mine automatiquement les transactions en attente"""
    try:
        # Vérifier s'il y a des transactions en attente
        pending = db.table("transactions").select("*").eq("status", "pending").execute()

        if not pending.data:
            logger.info("No pending transactions to mine")
            return

        logger.info(f"Found {len(pending.data)} pending transactions. Starting mining...")

        # Utiliser le service de minage unifié
        result = mining_service.mine_pending_transactions(
            difficulty=MINING_DIFFICULTY,
            timeout=300  # 5 minutes
        )

        if result["success"]:
            logger.info(f"✅ Block mined successfully!")
            logger.info(f"   Hash: {result['block']['hash']}")
            logger.info(f"   Nonce: {result['nonce']}")
            logger.info(f"   Time: {result['mining_time']:.2f}s")
            logger.info(f"   Transactions: {result['transactions_count']}")
        else:
            logger.warning(f"⚠️  Mining failed: {result['message']}")

    except Exception as e:
        logger.error(f"❌ Mining error: {str(e)}")


# ==================== WORKER LOOP ====================
def run_worker():
    """Lance le worker de minage"""
    logger.info("🚀 Blockchain Mining Worker Started")
    logger.info(f"   Difficulty: {MINING_DIFFICULTY}")
    logger.info(f"   Check Interval: {CHECK_INTERVAL}s")
    logger.info(f"   Auto-mine: {AUTO_MINE_ENABLED}")
    logger.info("=" * 50)

    # Planifier la vérification périodique
    schedule.every(CHECK_INTERVAL).seconds.do(mine_pending_transactions)

    # Première vérification immédiate
    mine_pending_transactions()

    # Boucle principale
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