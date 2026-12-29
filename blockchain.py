"""
blockchain.py
-------------
Talks to the HoneyLedger smart contract deployed on the Ethereum Sepolia testnet.

Only a SHA-256 fingerprint is stored on-chain. Full event data remains off-chain.
A successful return means the transaction was mined and its receipt has status 1.
"""

import os
import json
import hashlib
import logging
import threading

from web3 import Web3

logger = logging.getLogger(__name__)

INFURA_URL = os.environ.get("INFURA_SEPOLIA_URL")
PRIVATE_KEY = os.environ.get("HONEYCHAIN_PRIVATE_KEY")
CONTRACT_ADDRESS = os.environ.get("HONEYLEDGER_CONTRACT_ADDRESS")

SEPOLIA_CHAIN_ID = 11155111
RECEIPT_TIMEOUT = int(os.environ.get("HONEYCHAIN_RECEIPT_TIMEOUT", "180"))
GAS_LIMIT_MULTIPLIER = 1.30
MIN_GAS_PRICE_WEI = Web3.to_wei(2, "gwei")

CONTRACT_ABI = json.loads("""
[
    {"inputs":[{"internalType":"string","name":"_recordType","type":"string"},{"internalType":"string","name":"_dataHash","type":"string"}],"name":"addRecord","outputs":[],"stateMutability":"nonpayable","type":"function"},
    {"anonymous":false,"inputs":[{"indexed":true,"internalType":"uint256","name":"id","type":"uint256"},{"indexed":false,"internalType":"string","name":"recordType","type":"string"},{"indexed":false,"internalType":"string","name":"dataHash","type":"string"},{"indexed":false,"internalType":"uint256","name":"timestamp","type":"uint256"},{"indexed":false,"internalType":"address","name":"addedBy","type":"address"}],"name":"RecordAdded","type":"event"},
    {"inputs":[{"internalType":"uint256","name":"_id","type":"uint256"}],"name":"getRecord","outputs":[{"internalType":"string","name":"","type":"string"},{"internalType":"string","name":"","type":"string"},{"internalType":"uint256","name":"","type":"uint256"},{"internalType":"address","name":"","type":"address"}],"stateMutability":"view","type":"function"},
    {"inputs":[],"name":"getTotalRecords","outputs":[{"internalType":"uint256","name":"","type":"uint256"}],"stateMutability":"view","type":"function"},
    {"inputs":[{"internalType":"uint256","name":"","type":"uint256"}],"name":"records","outputs":[{"internalType":"string","name":"recordType","type":"string"},{"internalType":"string","name":"dataHash","type":"string"},{"internalType":"uint256","name":"timestamp","type":"uint256"},{"internalType":"address","name":"addedBy","type":"address"}],"stateMutability":"view","type":"function"}
]
""")

_w3 = None
_contract = None
_account = None


def _init():
    """Lazily initialize Web3 so local development works without chain secrets."""
    global _w3, _contract, _account
    if _w3 is not None:
        return
    if not (INFURA_URL and PRIVATE_KEY and CONTRACT_ADDRESS):
        raise RuntimeError(
            "Blockchain not configured. Set INFURA_SEPOLIA_URL, "
            "HONEYCHAIN_PRIVATE_KEY and HONEYLEDGER_CONTRACT_ADDRESS in your environment."
        )

    _w3 = Web3(Web3.HTTPProvider(INFURA_URL, request_kwargs={"timeout": 30}))
    if not _w3.is_connected():
        raise RuntimeError("Could not connect to the Sepolia RPC endpoint.")
    if _w3.eth.chain_id != SEPOLIA_CHAIN_ID:
        raise RuntimeError("Configured RPC endpoint is not Ethereum Sepolia.")

    address = Web3.to_checksum_address(CONTRACT_ADDRESS)
    if not _w3.eth.get_code(address):
        raise RuntimeError("No deployed contract code found at HONEYLEDGER_CONTRACT_ADDRESS.")

    _account = _w3.eth.account.from_key(PRIVATE_KEY)
    _contract = _w3.eth.contract(address=address, abi=CONTRACT_ABI)


def _looks_like_private_key(key: str) -> bool:
    if not key:
        return False
    cleaned = key.strip()
    if cleaned.startswith(("0x", "0X")):
        cleaned = cleaned[2:]
    if len(cleaned) != 64:
        return False
    try:
        int(cleaned, 16)
        return True
    except ValueError:
        return False


def config_problem() -> str | None:
    if not INFURA_URL:
        return "INFURA_SEPOLIA_URL is not set"
    if not CONTRACT_ADDRESS:
        return "HONEYLEDGER_CONTRACT_ADDRESS is not set"
    if not PRIVATE_KEY:
        return "HONEYCHAIN_PRIVATE_KEY is not set"
    if not _looks_like_private_key(PRIVATE_KEY):
        cleaned = PRIVATE_KEY.strip()
        if cleaned.startswith(("0x", "0X")):
            cleaned = cleaned[2:]
        if len(cleaned) == 40:
            return ("HONEYCHAIN_PRIVATE_KEY looks like a wallet ADDRESS, not a "
                    "private key. Use a dedicated burner wallet.")
        return "HONEYCHAIN_PRIVATE_KEY is not a valid 32-byte private key"
    return None


def is_configured() -> bool:
    return config_problem() is None


def hash_payload(data: dict) -> str:
    """Return a deterministic SHA-256 hash of a JSON-compatible event."""
    encoded = json.dumps(
        data, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


_send_lock = threading.Lock()


def add_record(record_type: str, data: dict) -> dict:
    """
    Anchor an event and wait for a successful mined receipt.

    Raises on estimation, submission, timeout, or reverted transactions. Callers
    can then keep their off-chain workflow alive and record that anchoring failed.
    """
    _init()
    if not isinstance(record_type, str) or not record_type.strip():
        raise ValueError("record_type must be a non-empty string")
    if not isinstance(data, dict):
        raise TypeError("data must be a dictionary")

    data_hash = hash_payload(data)
    function = _contract.functions.addRecord(record_type, data_hash)
    estimate = function.estimate_gas({"from": _account.address})
    gas_limit = int(estimate * GAS_LIMIT_MULTIPLIER)

    # The RPC may report an unusually low testnet gas price. Keep a modest
    # floor so transactions are not submitted with effectively zero priority.
    gas_price = max(_w3.eth.gas_price, MIN_GAS_PRICE_WEI)
    # Reading the nonce and submitting must not interleave between threads.
    # Another process can still take it, so a nonce clash is retried once.
    with _send_lock:
        for attempt in (1, 2):
            tx = function.build_transaction({
                "from": _account.address,
                "nonce": _w3.eth.get_transaction_count(_account.address, "pending"),
                "gas": gas_limit,
                "gasPrice": gas_price,
                "chainId": SEPOLIA_CHAIN_ID,
            })
            signed = _w3.eth.account.sign_transaction(tx, private_key=PRIVATE_KEY)
            try:
                tx_hash = _w3.eth.send_raw_transaction(signed.raw_transaction)
                break
            except Exception as exc:
                if attempt == 2 or "nonce" not in str(exc).lower():
                    raise
    tx_hash_hex = tx_hash.hex()
    logger.info("Submitted blockchain record: type=%s tx=%s", record_type, tx_hash_hex)

    receipt = _w3.eth.wait_for_transaction_receipt(
        tx_hash, timeout=RECEIPT_TIMEOUT
    )
    if receipt.status != 1:
        raise RuntimeError(
            f"Blockchain transaction {tx_hash_hex} was mined but reverted "
            f"(status={receipt.status}, gas_used={receipt.gasUsed})."
        )

    logger.info(
        "Blockchain record confirmed: type=%s tx=%s block=%s",
        record_type, tx_hash_hex, receipt.blockNumber,
    )
    return {
        "tx_hash": tx_hash_hex,
        "data_hash": data_hash,
        "etherscan_url": f"https://sepolia.etherscan.io/tx/{tx_hash_hex}",
        "confirmed": True,
        "block_number": receipt.blockNumber,
        "gas_used": receipt.gasUsed,
    }


def get_total_records() -> int:
    _init()
    return _contract.functions.getTotalRecords().call()


def get_record(record_id: int):
    _init()
    record_type, data_hash, timestamp, added_by = (
        _contract.functions.getRecord(record_id).call()
    )
    return {
        "id": record_id,
        "type": record_type,
        "data_hash": data_hash,
        "timestamp": timestamp,
        "added_by": added_by,
    }
