@echo off
REM Force recompile payment_check.circom and copy all files

echo ========================================
echo FORCE RECOMPILE PAYMENT CIRCUIT
echo ========================================
echo.

REM Step 1: Clean old files
echo [1/6] Cleaning old compilation files...
if exist payment_check.wasm del payment_check.wasm
if exist payment_check.r1cs del payment_check.r1cs
if exist payment_check.sym del payment_check.sym
if exist payment_check_0000.zkey del payment_check_0000.zkey
if exist payment_check_0001.zkey del payment_check_0001.zkey
if exist payment_verification_key.json del payment_verification_key.json
if exist payment_check_js rmdir /s /q payment_check_js
echo Cleaned!
echo.

REM Step 2: Compile circuit
echo [2/6] Compiling circuit...
circom payment_check.circom --r1cs --wasm --sym
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Compilation failed!
    exit /b 1
)
echo Compilation successful!
echo.

REM Step 3: Check where WASM was created
echo [3/6] Locating WASM file...
if exist payment_check_js\payment_check.wasm (
    echo WASM found in payment_check_js\payment_check.wasm
    set WASM_SOURCE=payment_check_js\payment_check.wasm
) else if exist payment_check.wasm (
    echo WASM found in payment_check.wasm (root)
    set WASM_SOURCE=payment_check.wasm
) else (
    echo ERROR: WASM file not found after compilation!
    exit /b 1
)
echo.

REM Step 4: Setup ceremony if needed
echo [4/6] Setting up ceremony...
if not exist "pot14_final.ptau" (
    echo Creating new powers of tau ceremony...
    snarkjs powersoftau new bn128 14 pot14_0000.ptau -v
    snarkjs powersoftau contribute pot14_0000.ptau pot14_0001.ptau --name="First contribution" -v
    snarkjs powersoftau prepare phase2 pot14_0001.ptau pot14_final.ptau -v
) else (
    echo Using existing pot14_final.ptau
)
echo.

REM Step 5: Generate zkey
echo [5/6] Generating zkey...
snarkjs groth16 setup payment_check.r1cs pot14_final.ptau payment_check_0000.zkey
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Zkey generation failed!
    exit /b 1
)

snarkjs zkey contribute payment_check_0000.zkey payment_check_0001.zkey --name="First contribution" -v
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Zkey contribution failed!
    exit /b 1
)

snarkjs zkey export verificationkey payment_check_0001.zkey payment_verification_key.json
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Verification key export failed!
    exit /b 1
)
echo Zkey generation successful!
echo.

REM Step 6: Copy files to static
echo [6/6] Copying files to static/zk_circuits/...
if not exist "..\static\zk_circuits" mkdir "..\static\zk_circuits"

copy /Y %WASM_SOURCE% ..\static\zk_circuits\payment_check.wasm
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to copy WASM!
    exit /b 1
)
echo Copied WASM: %WASM_SOURCE% -> ..\static\zk_circuits\payment_check.wasm

copy /Y payment_check_0001.zkey ..\static\zk_circuits\payment_check_0001.zkey
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to copy zkey!
    exit /b 1
)
echo Copied zkey: payment_check_0001.zkey -> ..\static\zk_circuits\payment_check_0001.zkey

copy /Y payment_verification_key.json ..\static\zk_circuits\payment_verification_key.json
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to copy verification key!
    exit /b 1
)
echo Copied verification key: payment_verification_key.json -> ..\static\zk_circuits\payment_verification_key.json

REM Verify both files exist (backend needs zk_circuits/, frontend needs static/zk_circuits/)
echo.
echo Verifying files exist in both locations...
if not exist "payment_verification_key.json" (
    echo ERROR: payment_verification_key.json missing in zk_circuits/ (backend needs this!)
    exit /b 1
)
if not exist "..\static\zk_circuits\payment_verification_key.json" (
    echo ERROR: payment_verification_key.json missing in static/zk_circuits/ (frontend needs this!)
    exit /b 1
)
echo [OK] Verification key exists in both locations!

echo.
echo ========================================
echo RECOMPILATION COMPLETE!
echo ========================================
echo.
echo Files created/copied:
echo   Backend (zk_circuits/):
echo   - payment_check.wasm (or payment_check_js\payment_check.wasm)
echo   - payment_check_0001.zkey
echo   - payment_verification_key.json [REQUIRED for backend]
echo.
echo   Frontend (static/zk_circuits/):
echo   - payment_check.wasm
echo   - payment_check_0001.zkey
echo   - payment_verification_key.json
echo.
echo IMPORTANT: 
echo   1. Restart Django server
echo   2. Clear browser cache (Ctrl+Shift+Delete)
echo   3. Hard refresh checkout page (Ctrl+F5)
echo.

