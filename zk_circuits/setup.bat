@echo off
REM Script tự động setup ZK circuit cho Windows

echo 🚀 Bắt đầu setup ZK circuit...

REM Kiểm tra circom và snarkjs
where circom >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ circom chưa được cài đặt. Chạy: npm install -g circom
    exit /b 1
)

where snarkjs >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ snarkjs chưa được cài đặt. Chạy: npm install -g snarkjs
    exit /b 1
)

echo ✅ Tools đã sẵn sàng

REM Compile circuit
echo 📦 Đang compile circuit...
circom password_check.circom --r1cs --wasm --sym

if not exist "password_check_js" (
    echo ❌ Compile thất bại!
    exit /b 1
)

echo ✅ Circuit đã được compile

REM Tạo trusted setup
echo 🔐 Đang tạo trusted setup...
if not exist "pot14_final.ptau" (
    snarkjs powersoftau new bn128 14 pot14_0000.ptau -v
    snarkjs powersoftau prepare phase2 pot14_0000.ptau pot14_final.ptau -v
    echo ✅ Powers of tau đã được tạo
) else (
    echo ✅ Powers of tau đã tồn tại, bỏ qua...
)

REM Generate keys
echo 🔑 Đang generate keys...
if not exist "password_check_0000.zkey" (
    snarkjs groth16 setup password_check.r1cs pot14_final.ptau password_check_0000.zkey
    echo ✅ Zkey đã được tạo
) else (
    echo ✅ Zkey đã tồn tại, bỏ qua...
)

if not exist "verification_key.json" (
    snarkjs zkey export verificationkey password_check_0000.zkey verification_key.json
    echo ✅ Verification key đã được tạo
) else (
    echo ✅ Verification key đã tồn tại, bỏ qua...
)

REM Copy files vào static folder
echo 📋 Đang copy files vào static folder...

REM Tạo thư mục nếu chưa có
if not exist "..\static\zk_circuits" mkdir "..\static\zk_circuits"

REM Copy WASM
if exist "password_check_js\password_check.wasm" (
    copy "password_check_js\password_check.wasm" "..\static\zk_circuits\"
    echo ✅ Đã copy WASM file
) else (
    echo ⚠️  Không tìm thấy password_check_js\password_check.wasm
)

REM Copy zkey
if exist "password_check_0000.zkey" (
    copy "password_check_0000.zkey" "..\static\zk_circuits\password_check_0001.zkey"
    echo ✅ Đã copy zkey file
)

echo.
echo ✅ Setup hoàn tất!
echo.
echo 📝 Các file đã được tạo:
echo    - static\zk_circuits\password_check.wasm
echo    - static\zk_circuits\password_check_0001.zkey
echo    - zk_circuits\verification_key.json
echo.
echo 🔄 Bây giờ restart Django server và test lại!

pause

