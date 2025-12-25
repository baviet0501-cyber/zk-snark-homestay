@echo off
REM Script to check if payment ZK circuit files are properly set up

echo ========================================
echo ZK Payment Circuit Setup Checker
echo ========================================
echo.

set ERRORS=0

REM Check circuit source
if exist "payment_check.circom" (
    echo [OK] Circuit source: payment_check.circom
) else (
    echo [ERROR] Circuit source NOT found: payment_check.circom
    set /a ERRORS+=1
)

REM Check compiled files
if exist "payment_check.r1cs" (
    echo [OK] R1CS file: payment_check.r1cs
) else (
    echo [WARN] R1CS file NOT found: payment_check.r1cs (need to compile)
)

if exist "payment_check_js\payment_check.wasm" (
    echo [OK] WASM file: payment_check_js\payment_check.wasm
) else if exist "payment_check.wasm" (
    echo [OK] WASM file: payment_check.wasm
) else (
    echo [WARN] WASM file NOT found (need to compile)
)

REM Check zkey
if exist "payment_check_0001.zkey" (
    echo [OK] ZKEY file: payment_check_0001.zkey
) else if exist "payment_check_0000.zkey" (
    echo [WARN] ZKEY file: payment_check_0000.zkey (should contribute to 0001)
) else (
    echo [WARN] ZKEY file NOT found (need to generate)
)

REM Check verification key
if exist "payment_verification_key.json" (
    echo [OK] Verification key: payment_verification_key.json
    REM Check nPublic in verification key (skip if PowerShell fails)
    powershell -NoProfile -Command "try { $vkey = Get-Content 'payment_verification_key.json' -Raw | ConvertFrom-Json; Write-Host '      nPublic:' $vkey.nPublic } catch { Write-Host '      (Could not read nPublic)' }" 2>nul
) else (
    echo [ERROR] Verification key NOT found: payment_verification_key.json
    set /a ERRORS+=1
)

REM Check static files
echo.
echo Checking static files...
if exist "..\static\zk_circuits\payment_check.wasm" (
    echo [OK] Static WASM: ..\static\zk_circuits\payment_check.wasm
) else (
    echo [ERROR] Static WASM NOT found: ..\static\zk_circuits\payment_check.wasm
    set /a ERRORS+=1
)

if exist "..\static\zk_circuits\payment_check_0001.zkey" (
    echo [OK] Static ZKEY: ..\static\zk_circuits\payment_check_0001.zkey
) else (
    echo [ERROR] Static ZKEY NOT found: ..\static\zk_circuits\payment_check_0001.zkey
    set /a ERRORS+=1
)

REM Check verification key in zk_circuits (for backend)
if exist "payment_verification_key.json" (
    echo [OK] Backend verification key: payment_verification_key.json
) else (
    echo [ERROR] Backend verification key NOT found: payment_verification_key.json
    echo [INFO] Backend expects: zk_circuits\payment_verification_key.json
    set /a ERRORS+=1
)

echo.
echo ========================================
if %ERRORS% EQU 0 (
    echo Setup check PASSED! All required files are present.
) else (
    echo Setup check FAILED! Found %ERRORS% error(s^).
    echo.
    echo To fix, run: compile_payment_commitment.bat
)
echo ========================================

