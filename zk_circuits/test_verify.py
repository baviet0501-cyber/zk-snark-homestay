#!/usr/bin/env python3
"""
Test script để verify proof thủ công
"""
import json
import subprocess
from pathlib import Path

# Test với một proof đơn giản
# Tạo input test
input_data = {
    "passwordHash": "12345678901234567890123456789012",
    "expectedHash": "12345678901234567890123456789012"
}

print("Testing proof generation and verification...")
print(f"Input: {input_data}")

# Đường dẫn files
BASE_DIR = Path(__file__).parent
wasm_path = BASE_DIR / "password_check.wasm"
zkey_path = BASE_DIR / "password_check_0000.zkey"
vkey_path = BASE_DIR / "verification_key.json"

# Tạo input file
input_file = BASE_DIR / "test_input.json"
with open(input_file, 'w') as f:
    json.dump(input_data, f)

print(f"\n1. Generating witness...")
try:
    # Với circom 0.5, cần dùng cách khác để generate witness
    # Hoặc có thể skip bước này và test verify trực tiếp
    print("   Note: Circom 0.5 may need different witness generation")
except Exception as e:
    print(f"   Error: {e}")

print(f"\n2. Testing verification key exists: {vkey_path.exists()}")
print(f"3. Testing zkey exists: {zkey_path.exists()}")
print(f"4. Testing WASM exists: {wasm_path.exists()}")

# Cleanup
if input_file.exists():
    input_file.unlink()

print("\nTo test manually:")
print("1. Generate proof in browser console")
print("2. Save proof and public signals to files")
print("3. Run: snarkjs groth16 verify verification_key.json public.json proof.json")

