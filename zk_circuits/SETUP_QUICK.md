# Hướng dẫn Setup Nhanh

## Bước 1: Cài đặt tools
```bash
npm install -g circom snarkjs
```

## Bước 2: Compile circuit
```bash
cd zk_circuits
circom password_check.circom --r1cs --wasm --sym
```

## Bước 3: Tạo trusted setup (test mode - nhanh)
```bash
# Tạo powers of tau
snarkjs powersoftau new bn128 14 pot14_0000.ptau -v

# Prepare phase 2
snarkjs powersoftau prepare phase2 pot14_0000.ptau pot14_final.ptau -v
```

## Bước 4: Generate keys
```bash
# Setup zkey
snarkjs groth16 setup password_check.r1cs pot14_final.ptau password_check_0000.zkey

# Export verification key
snarkjs zkey export verificationkey password_check_0000.zkey verification_key.json
```

## Bước 5: Copy files
```bash
# Copy WASM
cp password_check_js/password_check.wasm ../static/zk_circuits/

# Copy zkey (đổi tên nếu cần)
cp password_check_0000.zkey ../static/zk_circuits/password_check_0001.zkey
```

## Bước 6: Test
Mở trình duyệt, vào trang đăng nhập, tick vào checkbox "Sử dụng Zero-Knowledge Proof" và thử đăng nhập.

## Lưu ý
- File `verification_key.json` và `*.zkey` KHÔNG được commit vào git
- Đã có `.gitignore` để bảo vệ các file này

