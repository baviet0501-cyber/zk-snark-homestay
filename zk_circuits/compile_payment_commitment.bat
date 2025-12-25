@echo off
REM Compile payment_check.circom với Commitment Scheme mới

echo Compiling payment_check.circom with Commitment Scheme...

REM Compile circuit
circom payment_check.circom --r1cs --wasm --sym

if %ERRORLEVEL% NEQ 0 (
    echo Compilation failed!
    exit /b 1
)

echo Compilation successful!

REM Setup ceremony (use existing pot14_final.ptau if available)
if not exist "pot14_final.ptau" (
    echo Creating new powers of tau ceremony...
    snarkjs powersoftau new bn128 14 pot14_0000.ptau -v
    snarkjs powersoftau contribute pot14_0000.ptau pot14_0001.ptau --name="First contribution" -v
    snarkjs powersoftau prepare phase2 pot14_0001.ptau pot14_final.ptau -v
)

REM Generate zkey
echo Generating zkey...
snarkjs groth16 setup payment_check.r1cs pot14_final.ptau payment_check_0000.zkey

if %ERRORLEVEL% NEQ 0 (
    echo Zkey generation failed!
    exit /b 1
)

REM Contribute to zkey
echo Contributing to zkey...
snarkjs zkey contribute payment_check_0000.zkey payment_check_0001.zkey --name="First contribution" -v

REM Export verification key
echo Exporting verification key...
snarkjs zkey export verificationkey payment_check_0001.zkey payment_verification_key.json

if %ERRORLEVEL% NEQ 0 (
    echo Verification key export failed!
    exit /b 1
)

REM Copy files to static directory
echo Copying files to static/zk_circuits/...
if not exist "..\static\zk_circuits" mkdir "..\static\zk_circuits"

REM Check if WASM is in payment_check_js subdirectory or current directory
if exist "payment_check_js\payment_check.wasm" (
    copy /Y payment_check_js\payment_check.wasm ..\static\zk_circuits\payment_check.wasm
) else if exist "payment_check.wasm" (
    copy /Y payment_check.wasm ..\static\zk_circuits\payment_check.wasm
) else (
    echo ERROR: payment_check.wasm not found!
    exit /b 1
)

copy /Y payment_check_0001.zkey ..\static\zk_circuits\payment_check_0001.zkey

REM Verification key should stay in zk_circuits/ for backend (hotel/views.py expects it there)
REM Also copy to static for reference, but backend uses zk_circuits/payment_verification_key.json
copy /Y payment_verification_key.json ..\static\zk_circuits\payment_verification_key.json

echo Done! Files copied to static/zk_circuits/
echo.
echo IMPORTANT NOTES:
echo - Verification key is in: zk_circuits\payment_verification_key.json (for backend)
echo - Verification key also copied to: static\zk_circuits\payment_verification_key.json (for reference)
echo - Backend expects: zk_circuits\payment_verification_key.json
echo.
echo IMPORTANT: Restart Django server after compiling!

