// static/scripts/zk_auth_utils.js
// Utility functions for ZK authentication

/**
 * Compute simple hash matching the circuit implementation
 * hash(x) = x^2 + x + 1 (mod p)
 * @param {BigInt} input - Input value
 * @returns {BigInt} Hash value
 */
function simpleHash(input) {
    const x = BigInt(input);
    // For circom field size (bn128): p = 21888242871839275222246405745257275088548364400416034343698204186575808495617
    const p = BigInt('21888242871839275222246405745257275088548364400416034343698204186575808495617');
    
    // hash = x^2 + x + 1 (mod p)
    const x_squared = (x * x) % p;
    const result = (x_squared + x + BigInt(1)) % p;
    
    return result;
}

/**
 * Convert password string to BigInt for circuit input
 * @param {string} password - Password string
 * @returns {Promise<BigInt>} Secret value
 */
async function passwordToSecret(password) {
    // Hash password with SHA-256 first to get uniform distribution
    const encoder = new TextEncoder();
    const data = encoder.encode(password);
    const hashBuffer = await crypto.subtle.digest('SHA-256', data);
    const hashArray = Array.from(new Uint8Array(hashBuffer));
    const hashHex = hashArray.map(b => b.toString(16).padStart(2, '0')).join('');
    
    // Convert hex to BigInt (take first 32 chars to avoid overflow)
    const secret = BigInt('0x' + hashHex.substring(0, 32));
    
    return secret;
}

/**
 * Compute ZK commitment from password
 * @param {string} password - Password string
 * @returns {Promise<string>} Commitment value as string
 */
async function computeCommitment(password) {
    const secret = await passwordToSecret(password);
    const commitment = simpleHash(secret);
    return commitment.toString();
}

/**
 * Helper function to get CSRF token
 * @param {string} name - Cookie name
 * @returns {string} Cookie value
 */
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

/**
 * Format proof for backend
 * @param {Object} proof - Raw proof from snarkjs
 * @returns {Object} Formatted proof
 */
function formatProof(proof) {
    function bigIntToString(arr) {
        return arr.map(x => x.toString());
    }
    
    if (proof.pi_a && proof.pi_a.length >= 2) {
        return {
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
        return {
            pi_a: bigIntToString(proof.pi_a),
            pi_b: proof.pi_b.map(arr => bigIntToString(arr)),
            pi_c: bigIntToString(proof.pi_c)
        };
    }
}

// Export functions
window.zkAuthUtils = {
    simpleHash,
    passwordToSecret,
    computeCommitment,
    getCookie,
    formatProof
};

