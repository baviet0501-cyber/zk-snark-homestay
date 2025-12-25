// static/scripts/zk_login.js
// ZK-SNARK Login with commitment-based authentication

/**
 * ZK Login with commitment-based proof
 * @param {string} email - User email
 * @param {string} password - User password
 * @returns {Promise<void>}
 */
async function zkLogin(email, password) {
    try {
        console.log('Starting ZK login...');
        console.log('Email:', email);
        
        if (!window.zkAuthUtils) {
            throw new Error('zk_auth_utils.js chưa được load. Vui lòng kiểm tra thứ tự load scripts.');
        }
        
        // 1. Get commitment, role, and Merkle root from server
        console.log('Fetching user commitment, role, and Merkle root from server...');
        const commitmentResponse = await fetch(`/user/api/get-commitment/?email=${encodeURIComponent(email)}`);
        
        if (!commitmentResponse.ok) {
            const errorData = await commitmentResponse.json();
            if (errorData.has_zk === false) {
                throw new Error('User chưa có ZK commitment. Vui lòng đăng nhập bằng phương thức thông thường hoặc đăng ký lại với ZK.');
            }
            throw new Error(errorData.message || 'Không thể lấy commitment');
        }
        
        const commitmentData = await commitmentResponse.json();
        const userCommitment = commitmentData.commitment;
        const role = commitmentData.role || null;
        const merkleRoot = commitmentData.merkle_root || '0';
        
        console.log('User commitment retrieved:', userCommitment);
        console.log('User role:', role);
        console.log('Merkle root:', merkleRoot);
        
        // 2. Convert password to secret
        console.log('Converting password to secret...');
        const secret = await window.zkAuthUtils.passwordToSecret(password);
        console.log('Secret computed');
        
        // 3. Load WASM và ZKEY files (role_auth circuit - fallback to auth if not exists)
        let wasmPath = '/static/zk_circuits/role_auth.wasm';
        let zkeyPath = '/static/zk_circuits/role_auth_0001.zkey';
        
        // Check if role_auth files exist, fallback to auth
        try {
            const wasmCheck = await fetch(wasmPath, { method: 'HEAD' });
            if (!wasmCheck.ok) {
                console.warn('role_auth.wasm not found, falling back to auth.wasm');
                wasmPath = '/static/zk_circuits/auth.wasm';
                zkeyPath = '/static/zk_circuits/auth_0001.zkey';
            }
        } catch (e) {
            console.warn('Error checking role_auth.wasm, falling back to auth.wasm');
            wasmPath = '/static/zk_circuits/auth.wasm';
            zkeyPath = '/static/zk_circuits/auth_0001.zkey';
        }
        
        // Kiểm tra file có tồn tại và đúng format không
        try {
            const wasmResponse = await fetch(wasmPath);
            if (!wasmResponse.ok) {
                throw new Error(`WASM file không tồn tại tại ${wasmPath}. Vui lòng compile circuit và copy file vào static/zk_circuits/`);
            }
            // Kiểm tra content type
            const contentType = wasmResponse.headers.get('content-type');
            if (contentType && !contentType.includes('wasm') && !contentType.includes('application/octet-stream')) {
                // Có thể là HTML error page
                const text = await wasmResponse.text();
                if (text.trim().startsWith('<!') || text.includes('html')) {
                    throw new Error(`File WASM không tồn tại. Server trả về HTML thay vì WASM. Vui lòng:\n1. Compile circuit: cd zk_circuits && circom role_auth.circom --r1cs --wasm --sym\n2. Copy file: cp role_auth_js/role_auth.wasm ../static/zk_circuits/`);
                }
            }
        } catch (error) {
            if (error.message.includes('WASM file không tồn tại') || error.message.includes('Server trả về HTML')) {
                throw error;
            }
            throw new Error(`Không thể tải WASM file: ${error.message}. Vui lòng kiểm tra file đã được compile và copy vào static/zk_circuits/ chưa.`);
        }
        
        // 4. Prepare input for role_auth circuit
        // Note: Circuit expects numbers, but we have strings (role, merkle_root)
        // We'll convert role and merkle_root to numbers using a simple hash
        // For circom 0.5.x compatibility, we'll use BigInt conversion
        
        // Convert role string to number (simple hash)
        let roleNumber = 0;
        if (role) {
            // Simple hash: sum of char codes
            for (let i = 0; i < role.length; i++) {
                roleNumber = (roleNumber * 31 + role.charCodeAt(i)) % 2147483647;
            }
        }
        
        // Convert merkle_root string to number (take first 10 chars as hex)
        let merkleRootNumber = 0;
        if (merkleRoot && merkleRoot !== '0') {
            // Use first 10 characters as hex number
            const hexStr = merkleRoot.substring(0, 10).replace(/[^0-9a-f]/gi, '');
            if (hexStr) {
                merkleRootNumber = BigInt('0x' + hexStr) % BigInt('21888242871839275222246405745257275088548364400416034343698204186575808495617');
            }
        }
        
        const input = {
            secret: secret.toString(),
            commitment: userCommitment,
            role: roleNumber.toString(),
            merkle_root: merkleRootNumber.toString()
        };
        
        console.log('Circuit input:', { 
            commitment: userCommitment, 
            role: role || '0', 
            roleNumber: roleNumber,
            merkle_root: merkleRoot,
            merkleRootNumber: merkleRootNumber.toString()
        });
        
        // 5. Generate proof bằng snarkjs
        let proof, publicSignals;
        try {
            const result = await snarkjs.groth16.fullProve(
                input,
                wasmPath,
                zkeyPath
            );
            proof = result.proof;
            publicSignals = result.publicSignals;
        } catch (error) {
            // Kiểm tra các loại lỗi phổ biến
            const errorMsg = error.message || error.toString();
            
            if (errorMsg.includes('WebAssembly.compile') || errorMsg.includes('magic word')) {
                throw new Error('File WASM không đúng format hoặc không tồn tại. Vui lòng:\n1. Compile circuit: cd zk_circuits && circom password_check.circom --r1cs --wasm --sym\n2. Copy WASM: cp password_check_js/password_check.wasm ../static/zk_circuits/\n3. Copy zkey: cp password_check_0000.zkey ../static/zk_circuits/password_check_0001.zkey');
            }
            
            if (errorMsg.includes('fetch') || errorMsg.includes('Failed to load')) {
                throw new Error('Không thể tải WASM hoặc zkey file. Vui lòng đảm bảo đã compile circuit và copy files vào static/zk_circuits/');
            }
            
            throw error;
        }
        
        console.log('Proof generated:', proof);
        console.log('Public signals:', publicSignals);
        
        // 6. Format proof và public signals using utility function
        const formattedProof = window.zkAuthUtils.formatProof(proof);
        
        function bigIntToString(arr) {
            return arr.map(x => x.toString());
        }
        const formattedPublicSignals = bigIntToString(publicSignals);
        
        console.log('Formatted proof:', formattedProof);
        console.log('Formatted public signals:', formattedPublicSignals);
        
        // 7. Gửi proof, role, và Merkle root đến backend
        const csrfToken = window.zkAuthUtils.getCookie('csrftoken');
        const response = await fetch('/user/sign-in/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                proof: formattedProof,
                publicSignals: formattedPublicSignals,
                email: email,
                role: role  // Gửi role để server verify
            })
        });
        
        // Kiểm tra response status
        if (!response.ok) {
            let errorMessage = `HTTP ${response.status}: `;
            let errorData = null;
            try {
                errorData = await response.json();
                errorMessage += errorData.message || errorData.error || 'Unknown error';
                console.error('Error response:', errorData);
                console.error('Full error details:', JSON.stringify(errorData, null, 2));
            } catch (e) {
                const text = await response.text();
                errorMessage += text || 'Unknown error';
                console.error('Error response (text):', text);
            }
            alert('Lỗi đăng nhập: ' + errorMessage);
            throw new Error(errorMessage);
        }
        
        const result = await response.json();
        
        if (result.success) {
            // Redirect sau khi đăng nhập thành công
            window.location.href = result.redirect || '/';
        } else {
            alert('Đăng nhập thất bại: ' + result.message);
        }
        
    } catch (error) {
        console.error('Error in ZK login:', error);
        alert('Lỗi khi tạo proof: ' + error.message);
        throw error;
    }
}

// Export để sử dụng
window.zkLogin = zkLogin;

