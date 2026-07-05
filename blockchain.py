from web3 import Web3
import json
import os
from datetime import datetime

web3 = Web3(Web3.HTTPProvider("http://127.0.0.1:7545"))

contract_address = Web3.to_checksum_address(
    "0x6FFE10F436ea5937a237b7b78e9C8d20876f56Da"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
json_path = os.path.join(BASE_DIR, "IoTDataIntegrity.json")

with open(json_path, "r") as file:
    contract_json = json.load(file)

contract = web3.eth.contract(
    address=contract_address,
    abi=contract_json["abi"]
)


def check_blockchain_connection():
    if not web3.is_connected():
        raise Exception("Blockchain not connected. Please open Ganache on port 7545.")

    print("[BLOCKCHAIN] Connected to Ganache")
    print("[BLOCKCHAIN] Contract:", contract_address)


def store_iot_hash(batch_id, data_hash):
    check_blockchain_connection()

    account = web3.eth.accounts[0]

    tx_hash = contract.functions.storeIoTRecord(
        batch_id,
        data_hash
    ).transact({
        "from": account
    })

    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

    print("====================================")
    print("[BLOCKCHAIN] IoT Hash Stored")
    print("Batch ID :", batch_id)
    print("Hash     :", data_hash)
    print("TX Hash  :", receipt.transactionHash.hex())
    print("Time     :", datetime.now())
    print("====================================")

    return receipt




def add_batch_to_blockchain(blockchain_data):
    check_blockchain_connection()

    account = web3.eth.accounts[0]

    tx_hash = contract.functions.storeBlockchainRecord(
        blockchain_data["batch_id"],
        blockchain_data["previous_hash"],
        blockchain_data["current_hash"],
        blockchain_data["role"],
        blockchain_data["supply_chain_stage"],
        blockchain_data["product_status"],
        blockchain_data["gps_coordinates"],
        blockchain_data["temperature"],
        blockchain_data["humidity"],
        blockchain_data["cold_chain_status"]
    ).transact({
        "from": account
    })

    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

    print("====================================")
    print("[BLOCKCHAIN] Full Record Stored")
    print("Batch ID :", blockchain_data["batch_id"])
    print("Hash     :", blockchain_data["current_hash"])
    print("TX Hash  :", receipt.transactionHash.hex())
    print("====================================")

    return receipt

def create_blockchain_record(
    batch_id,
    previous_hash,
    transaction_type,
    actor_id,
    supply_chain_stage,
    product_status,
    gps_coordinates=None,
    temperature=None,
    humidity=None,
    cold_chain_status=None,
    inspection_result=None,
    trust_score=None,
    qr_verification_event=None,
    timestamp=None
):

    temperature = str(temperature) if temperature is not None else "N/A"
    humidity = str(humidity) if humidity is not None else "N/A"
    cold_chain_status = cold_chain_status if cold_chain_status else "N/A"

    hash_data = {
        "batch_id": batch_id,
        "previous_hash": previous_hash,
        "role": supply_chain_stage,
        "supply_chain_stage": supply_chain_stage,
        "product_status": product_status,
        "gps_coordinates": gps_coordinates,
        "temperature": temperature,
        "humidity": humidity,
        "cold_chain_status": cold_chain_status
    }

    record_string = json.dumps(hash_data, sort_keys=True, default=str)
    current_hash = Web3.keccak(text=record_string).hex()

    blockchain_data = {
        "batch_id": batch_id,
        "previous_hash": previous_hash,
        "current_hash": current_hash,
        "role": supply_chain_stage,
        "supply_chain_stage": supply_chain_stage,
        "product_status": product_status,
        "gps_coordinates": gps_coordinates,
        "temperature": temperature,
        "humidity": humidity,
        "cold_chain_status": cold_chain_status
    }

    return blockchain_data, current_hash

def update_batch_to_blockchain(batch_id, new_hash, new_status):
    check_blockchain_connection()

    account = web3.eth.accounts[0]

    tx_hash = contract.functions.storeIoTRecord(
        batch_id,
        new_hash
    ).transact({
        "from": account
    })

    receipt = web3.eth.wait_for_transaction_receipt(tx_hash)

    print("====================================")
    print("[BLOCKCHAIN] Fish Batch Updated")
    print("Batch ID   :", batch_id)
    print("New Status :", new_status)
    print("New Hash   :", new_hash)
    print("TX Hash    :", receipt.transactionHash.hex())
    print("Time       :", datetime.now())
    print("====================================")

    return receipt


def get_total_blockchain_records():
    check_blockchain_connection()
    return contract.functions.getTotalRecords().call()


def get_blockchain_record(index):
    check_blockchain_connection()
    return contract.functions.getRecord(index).call()