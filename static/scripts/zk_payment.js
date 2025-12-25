// static/scripts/zk_payment.js

// Hàm convert BigInt array sang string cho snarkjs
function bigIntToString(arr) {
    return arr.map(x => x.toString());
}

/**
 * Convert booking_id string to number (salt)
 * @param {string} bookingId - Booking ID string
 * @returns {number} Salt as number
 */
function bookingIdToSalt(bookingId) {
    let salt = 0;
    for (let i = 0; i < bookingId.length; i++) {
        salt = (salt * 31 + bookingId.charCodeAt(i)) % (2**31);
    }
    return salt;
}

/**
 * Simple hash function matching circuit implementation
 * hash(x) = x^2 + x + 1 (mod p)
 */
function simpleHash(input) {
    const x = BigInt(input);
    const p = BigInt('21888242871839275222246405745257275088548364400416034343698204186575808495617');
    const x_squared = (x * x) % p;
    const result = (x_squared + x + BigInt(1)) % p;
    return result;
}

/**
 * Compute payment commitment matching circuit logic
 * @param {number} bookingTotal - Total amount in VND
 * @param {number} salt - Salt value (booking_id as number)
 * @returns {string} Commitment as string
 */
function computePaymentCommitment(bookingTotal, salt) {
    // Combine: booking_total * 1000000000 + salt
    const combined = BigInt(bookingTotal) * BigInt(1000000000) + BigInt(salt);
    
    // Hash: commitment = combined^2 + combined + 1
    const commitment = simpleHash(combined);
    
    return commitment.toString();
}

/**
 * Tạo ZK proof cho thanh toán với Commitment Scheme (ẩn giá tiền)
 * @param {Object} params - Parameters object
 * @param {string} params.bookingId - Booking ID
 * @param {number} params.totalVND - Total amount in VND (sẽ bị ẩn trong proof)
 * @param {string} params.csrfToken - CSRF token
 * @returns {Promise<string>} PayPal orderID
 */
async function zkPaymentCreateOrder({ bookingId, totalVND, csrfToken }) {
    try {
        console.log('Starting ZK payment proof generation with Commitment Scheme...');
        console.log('Booking ID:', bookingId);
        console.log('Total VND:', totalVND, '(sẽ bị ẩn trong proof)');
        
        // 1. Convert booking_id to salt
        const salt = bookingIdToSalt(bookingId);
        console.log('Salt (from booking_id):', salt);
        
        // 2. Compute commitment (public - sẽ gửi lên server)
        const commitment = computePaymentCommitment(totalVND, salt);
        console.log('Computed commitment:', commitment);
        
        // 3. Load WASM và ZKEY files
        // Add cache-busting timestamp to force browser to reload updated files
        const cacheBuster = '?v=' + Date.now();
        const wasmPath = '/static/zk_circuits/payment_check.wasm' + cacheBuster;
        const zkeyPath = '/static/zk_circuits/payment_check_0001.zkey' + cacheBuster;
        
        // Kiểm tra file có tồn tại và đúng format không
        try {
            const wasmResponse = await fetch(wasmPath, { method: 'HEAD' });
            if (!wasmResponse.ok) {
                throw new Error(`WASM file không tồn tại tại ${wasmPath}. Vui lòng compile circuit và copy file vào static/zk_circuits/`);
            }
            const contentType = wasmResponse.headers.get('content-type');
            if (contentType && !contentType.includes('wasm') && !contentType.includes('application/octet-stream')) {
                const text = await wasmResponse.text();
                if (text.trim().startsWith('<!') || text.includes('html')) {
                    throw new Error(`File WASM không đúng format hoặc không tồn tại. Server trả về HTML thay vì WASM. Vui lòng:\n1. Compile circuit: cd zk_circuits && circom payment_check.circom --r1cs --wasm --sym\n2. Copy WASM: cp payment_check_js/payment_check.wasm ../static/zk_circuits/\n3. Copy zkey: cp payment_check_0000.zkey ../static/zk_circuits/payment_check_0001.zkey`);
                }
            }
        } catch (error) {
            if (error.message.includes('WASM file không tồn tại') || error.message.includes('Server trả về HTML') || error.message.includes('File WASM không đúng format')) {
                throw error;
            }
            throw new Error(`Không thể tải WASM file: ${error.message}. Vui lòng kiểm tra file đã được compile và copy vào static/zk_circuits/ chưa.`);
        }
        
        // 4. Tạo input cho circuit
        // Combine booking_total and salt into one private input to match circuit
        // Circuit expects: combined_input = booking_total * 1000000000 + salt
        const combinedInput = BigInt(totalVND) * BigInt(1000000000) + BigInt(salt);
        
        const input = {
            combined_input: combinedInput.toString(),
            commitment: commitment
        };
        
        console.log('Circuit input (full):', input);
        console.log('Circuit input keys:', Object.keys(input));
        console.log('combined_input value:', combinedInput.toString());
        console.log('commitment value:', commitment);
        
        // 3. Generate proof bằng snarkjs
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
            const errorMsg = error.message || error.toString();
            
            if (errorMsg.includes('WebAssembly.compile') || errorMsg.includes('magic word')) {
                throw new Error('File WASM không đúng format hoặc không tồn tại. Vui lòng:\n1. Compile circuit: cd zk_circuits && circom payment_check.circom --r1cs --wasm --sym\n2. Copy WASM: cp payment_check_js/payment_check.wasm ../static/zk_circuits/\n3. Copy zkey: cp payment_check_0000.zkey ../static/zk_circuits/payment_check_0001.zkey');
            }
            
            if (errorMsg.includes('fetch') || errorMsg.includes('Failed to load')) {
                throw new Error('Không thể tải WASM hoặc zkey file. Vui lòng đảm bảo đã compile circuit và copy files vào static/zk_circuits/');
            }
            
            throw error;
        }
        
        console.log('Proof generated:', proof);
        console.log('Public signals (raw):', publicSignals);
        console.log('Public signals[0] (commitment from circuit):', publicSignals[0]);
        console.log('Public signals[0] as string:', publicSignals[0].toString());
        console.log('Expected commitment (computed before proof):', commitment);
        console.log('Match check:', {
            'publicSignals[0] === commitment': publicSignals[0] === commitment,
            'publicSignals[0].toString() === commitment': publicSignals[0].toString() === commitment,
            'BigInt(commitment) === publicSignals[0]': BigInt(commitment) === publicSignals[0]
        });
        
        // Verify commitment from circuit matches our computed commitment
        const circuitCommitment = publicSignals[0].toString();
        if (circuitCommitment !== commitment) {
            console.warn('⚠️ WARNING: Commitment from circuit does not match computed commitment!');
            console.warn('Circuit commitment:', circuitCommitment);
            console.warn('Computed commitment:', commitment);
            // Use circuit commitment (it's the one that matters for verification)
            // commitment = circuitCommitment;
        }
        
        // 4. Format proof và public signals
        // snarkjs groth16 format: 
        // - pi_a và pi_c là [x, y] (2 phần tử)
        // - pi_b là [[x1, x2], [y1, y2]] (2 arrays, mỗi array có 2 phần tử)
        let formattedProof;
        if (proof.pi_a && proof.pi_a.length >= 2) {
            formattedProof = {
                pi_a: bigIntToString(proof.pi_a.slice(0, 2)),
                pi_b: proof.pi_b.slice(0, 2).map(arr => {
                    if (Array.isArray(arr) && arr.length >= 2) {
                        return bigIntToString(arr.slice(0, 2));
                    }
                    return bigIntToString(arr);
                }),
                pi_c: bigIntToString(proof.pi_c.slice(0, 2))
            };
        } else {
            formattedProof = {
                pi_a: bigIntToString(proof.pi_a),
                pi_b: proof.pi_b.map(arr => bigIntToString(arr)),
                pi_c: bigIntToString(proof.pi_c)
            };
        }
        // Only send the first public signal (commitment)
        // Circuit has nPublic=1, but snarkjs might return extra signals
        // We only need publicSignals[0] which is the commitment
        const commitmentSignal = publicSignals[0];
        const formattedPublicSignals = [commitmentSignal.toString()];
        
        console.log('Formatted proof:', formattedProof);
        console.log('Formatted public signals (only commitment):', formattedPublicSignals);
        console.log('Total public signals from circuit:', publicSignals.length);
        if (publicSignals.length > 1) {
            console.warn('⚠️ WARNING: Circuit returned', publicSignals.length, 'public signals, but only using first one (commitment)');
        }
        
        // 5. Gửi proof và commitment đến backend (KHÔNG gửi totalVND - đã bị ẩn)
        const response = await fetch(`/payment/paypal-zk/${bookingId}/create/`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                proof: formattedProof,
                publicSignals: formattedPublicSignals
                // KHÔNG gửi final_total - giá tiền đã bị ẩn trong commitment
            })
        });
        
        // Kiểm tra response status
        if (!response.ok) {
            let errorMessage = `HTTP ${response.status}: `;
            try {
                const errorData = await response.json();
                errorMessage += errorData.error || errorData.message || 'Unknown error';
                console.error('Error response:', errorData);
            } catch (e) {
                const text = await response.text();
                errorMessage += text || 'Unknown error';
                console.error('Error response (text):', text);
            }
            throw new Error(errorMessage);
        }
        
        const result = await response.json();
        
        if (result.ok && result.orderID) {
            console.log('PayPal order created successfully:', result.orderID);
            return result.orderID;
        } else {
            throw new Error(result.error || 'Không thể tạo PayPal order');
        }
        
    } catch (error) {
        console.error('Error in ZK payment:', error);
        throw error;
    }
}

// Export để sử dụng
window.zkPaymentCreateOrder = zkPaymentCreateOrder;

