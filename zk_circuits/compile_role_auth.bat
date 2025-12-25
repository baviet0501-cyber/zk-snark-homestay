@echo off
REM Compile role_auth.circom circuit for ZK-SNARK role-based authentication

echo Compiling role_auth.circom...

REM Compile circuit
circom role_auth.circom --r1cs --wasm --sym

if %ERRORLEVEL% NEQ 0 (
    echo Compilation failed!
    exit /b 1
)

echo Compilation successful!

REM Setup ceremony (use existing pot14_final.ptau if available, or create new)
if not exist "pot14_final.ptau" (
    echo Creating new powers of tau ceremony...
    snarkjs powersoftau new bn128 14 pot14_0000.ptau -v
    snarkjs powersoftau contribute pot14_0000.ptau pot14_0001.ptau --name="First contribution" -v
    snarkjs powersoftau prepare phase2 pot14_0001.ptau pot14_final.ptau -v
)

REM Generate zkey
echo Generating zkey...
snarkjs groth16 setup role_auth.r1cs pot14_final.ptau role_auth_0000.zkey

if %ERRORLEVEL% NEQ 0 (
    echo Zkey generation failed!
    exit /b 1
)

REM Contribute to zkey (optional, for production use trusted setup ceremony)
echo Contributing to zkey...
snarkjs zkey contribute role_auth_0000.zkey role_auth_0001.zkey --name="First contribution" -v

REM Export verification key
echo Exporting verification key...
snarkjs zkey export verificationkey role_auth_0001.zkey role_auth_verification_key.json

if %ERRORLEVEL% NEQ 0 (
    echo Verification key export failed!
    exit /b 1
)

REM Copy files to static directory
echo Copying files to static/zk_circuits/...
if not exist "..\static\zk_circuits" mkdir "..\static\zk_circuits"
copy /Y role_auth_js\role_auth.wasm ..\static\zk_circuits\role_auth.wasm
copy /Y role_auth_0001.zkey ..\static\zk_circuits\role_auth_0001.zkey
copy /Y role_auth_verification_key.json ..\static\zk_circuits\role_auth_verification_key.json

echo Done! Files copied to static/zk_circuits/

