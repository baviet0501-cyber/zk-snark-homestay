#!/bin/bash
# Setup script for payment_check ZK circuit (Linux/Mac)

echo "========================================"
echo "ZK Payment Circuit Setup Script"
echo "========================================"
echo ""

echo "[1/5] Compiling circuit..."
circom payment_check.circom --r1cs --wasm --sym
if [ $? -ne 0 ]; then
    echo "ERROR: Circuit compilation failed!"
    exit 1
fi
echo "[OK] Circuit compiled successfully!"
echo ""

echo "[2/5] Generating zkey..."
npx snarkjs groth16 setup payment_check.r1cs pot14_final.ptau payment_check_0000.zkey
if [ $? -ne 0 ]; then
    echo "ERROR: Zkey generation failed!"
    exit 1
fi
echo "[OK] Zkey generated successfully!"
echo ""

echo "[3/5] Exporting verification key..."
npx snarkjs zkey export verificationkey payment_check_0000.zkey payment_verification_key.json
if [ $? -ne 0 ]; then
    echo "ERROR: Verification key export failed!"
    exit 1
fi
echo "[OK] Verification key exported successfully!"
echo ""

echo "[4/5] Copying WASM to static..."
cp payment_check.wasm ../static/zk_circuits/payment_check.wasm
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to copy WASM file!"
    exit 1
fi
echo "[OK] WASM copied successfully!"
echo ""

echo "[5/5] Copying zkey to static..."
cp payment_check_0000.zkey ../static/zk_circuits/payment_check_0001.zkey
if [ $? -ne 0 ]; then
    echo "ERROR: Failed to copy zkey file!"
    exit 1
fi
echo "[OK] Zkey copied successfully!"
echo ""

echo "========================================"
echo "Setup completed successfully!"
echo "========================================"
echo ""
echo "Files created:"
echo "  - zk_circuits/payment_check.r1cs"
echo "  - zk_circuits/payment_check.wasm"
echo "  - zk_circuits/payment_check.sym"
echo "  - zk_circuits/payment_check_0000.zkey"
echo "  - zk_circuits/payment_verification_key.json"
echo "  - static/zk_circuits/payment_check.wasm"
echo "  - static/zk_circuits/payment_check_0001.zkey"
echo ""
echo "You can now use ZK Payment in your application!"
echo "See ZK_PAYMENT_INTEGRATION.md for usage instructions."

