#!/usr/bin/env python3
"""
Script de test pour Surf Chain API
"""
import requests
import json
import time

# Configuration
API_URL = "http://localhost:8000"


# API_URL = "https://blockchain-h56f.onrender.com"

def test_api():
    print("=" * 60)
    print("🧪 Testing Surf Chain API")
    print("=" * 60)

    # Test 1: Check API status
    print("\n1️⃣  Testing API connection...")
    try:
        response = requests.get(f"{API_URL}/")
        print(f"✅ API Status: {response.json()}")
    except Exception as e:
        print(f"❌ API Connection failed: {e}")
        return

    # Test 2: Get blockchain stats
    print("\n2️⃣  Getting blockchain stats...")
    try:
        response = requests.get(f"{API_URL}/blockchain/stats")
        stats = response.json()
        print(f"✅ Stats:")
        print(f"   Total Blocks: {stats['total_blocks']}")
        print(f"   Total Users: {stats['total_users']}")
        print(f"   Pending TX: {stats['pending_transactions']}")
        print(f"   Confirmed TX: {stats['confirmed_transactions']}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 3: Register a user
    print("\n3️⃣  Registering a test user...")
    test_public_key = "test_public_key_" + str(int(time.time()))
    try:
        response = requests.post(
            f"{API_URL}/users/register",
            json={
                "username": "TestUser",
                "public_key": test_public_key
            }
        )
        result = response.json()
        print(f"✅ User registered:")
        print(f"   Public Key: {result['user']['public_key']}")
        print(f"   Initial Balance: {result.get('initial_balance', 0)}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 4: Check balance
    print("\n4️⃣  Checking user balance...")
    try:
        response = requests.get(f"{API_URL}/balance/{test_public_key}")
        balance = response.json()
        print(f"✅ Balance:")
        print(f"   Confirmed: {balance['confirmed']}")
        print(f"   Pending: {balance['pending']}")
        print(f"   Available: {balance['available']}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 5: Get all users
    print("\n5️⃣  Getting all users...")
    try:
        response = requests.get(f"{API_URL}/users")
        users = response.json()
        print(f"✅ Total users: {len(users)}")
        for user in users[:3]:
            print(f"   - {user.get('username', 'Anonymous')}: {user['public_key'][:20]}...")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 6: Submit a transaction
    print("\n6️⃣  Submitting a test transaction...")
    try:
        # Create a dummy transaction
        tx_data = {
            "from_address": test_public_key,
            "to_address": "recipient_public_key",
            "amount": 5.0,
            "timestamp": int(time.time()),
            "signature": "dummy_signature_for_testing"
        }

        response = requests.post(
            f"{API_URL}/transactions/submit",
            json=tx_data
        )

        if response.status_code == 200:
            result = response.json()
            print(f"✅ Transaction submitted:")
            print(f"   ID: {result['transaction']['id']}")
            print(f"   Status: {result['status']}")
        else:
            print(f"⚠️  Transaction failed (expected if insufficient balance): {response.json()}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 7: Get pending transactions
    print("\n7️⃣  Getting pending transactions...")
    try:
        response = requests.get(f"{API_URL}/transactions/pending")
        pending = response.json()
        print(f"✅ Pending transactions: {len(pending)}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 8: Validate blockchain
    print("\n8️⃣  Validating blockchain...")
    try:
        response = requests.post(f"{API_URL}/blockchain/validate")
        result = response.json()
        if result['is_valid']:
            print(f"✅ Blockchain is valid: {result['message']}")
        else:
            print(f"❌ Blockchain is invalid: {result['message']}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    # Test 9: Get blockchain
    print("\n9️⃣  Getting blockchain...")
    try:
        response = requests.get(f"{API_URL}/blockchain")
        blocks = response.json()
        print(f"✅ Total blocks: {len(blocks)}")
        if blocks:
            latest = blocks[-1]
            print(f"   Latest block:")
            print(f"   - Index: {latest['index']}")
            print(f"   - Hash: {latest['hash'][:20]}...")
            print(f"   - Transactions: {len(latest['transactions'])}")
    except Exception as e:
        print(f"❌ Failed: {e}")

    print("\n" + "=" * 60)
    print("✅ All tests completed!")
    print("=" * 60)


if __name__ == "__main__":
    test_api()