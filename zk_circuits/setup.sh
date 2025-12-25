#!/bin/bash
# Script tự động setup ZK circuit

echo "🚀 Bắt đầu setup ZK circuit..."

# Kiểm tra circom và snarkjs
if ! command -v circom &> /dev/null; then
    echo "❌ circom chưa được cài đặt. Chạy: npm install -g circom"
    exit 1
fi

if ! command -v snarkjs &> /dev/null; then
    echo "❌ snarkjs chưa được cài đặt. Chạy: npm install -g snarkjs"
    exit 1
fi

echo "✅ Tools đã sẵn sàng"

# Compile circuit
echo "📦 Đang compile circuit..."
circom password_check.circom --r1cs --wasm --sym

if [ ! -f "password_check.wasm" ] && [ ! -d "password_check_js" ]; then
    echo "❌ Compile thất bại!"
    exit 1
fi

echo "✅ Circuit đã được compile"

# Tạo trusted setup
echo "🔐 Đang tạo trusted setup..."
if [ ! -f "pot14_final.ptau" ]; then
    snarkjs powersoftau new bn128 14 pot14_0000.ptau -v
    snarkjs powersoftau prepare phase2 pot14_0000.ptau pot14_final.ptau -v
    echo "✅ Powers of tau đã được tạo"
else
    echo "✅ Powers of tau đã tồn tại, bỏ qua..."
fi

# Generate keys
echo "🔑 Đang generate keys..."
if [ ! -f "password_check_0000.zkey" ]; then
    snarkjs groth16 setup password_check.r1cs pot14_final.ptau password_check_0000.zkey
    echo "✅ Zkey đã được tạo"
else
    echo "✅ Zkey đã tồn tại, bỏ qua..."
fi

if [ ! -f "verification_key.json" ]; then
    snarkjs zkey export verificationkey password_check_0000.zkey verification_key.json
    echo "✅ Verification key đã được tạo"
else
    echo "✅ Verification key đã tồn tại, bỏ qua..."
fi

# Copy files vào static folder
echo "📋 Đang copy files vào static folder..."

# Tạo thư mục nếu chưa có
mkdir -p ../static/zk_circuits

# Copy WASM
if [ -d "password_check_js" ]; then
    cp password_check_js/password_check.wasm ../static/zk_circuits/
    echo "✅ Đã copy WASM file"
else
    echo "⚠️  Không tìm thấy password_check_js/, có thể cần compile lại"
fi

# Copy zkey
if [ -f "password_check_0000.zkey" ]; then
    cp password_check_0000.zkey ../static/zk_circuits/password_check_0001.zkey
    echo "✅ Đã copy zkey file"
fi

echo ""
echo "✅ Setup hoàn tất!"
echo ""
echo "📝 Các file đã được tạo:"
echo "   - static/zk_circuits/password_check.wasm"
echo "   - static/zk_circuits/password_check_0001.zkey"
echo "   - zk_circuits/verification_key.json"
echo ""
echo "🔄 Bây giờ restart Django server và test lại!"

