// static/scripts/zk_register.js
// ZK-SNARK Registration with commitment-based authentication

/**
 * Register user with ZK commitment
 * @param {Object} params - Registration parameters
 * @returns {Promise<void>}
 */
async function zkRegister({ fullName, username, email, phone, password, department }) {
    try {
        console.log('Starting ZK registration...');
        console.log('Email:', email);
        console.log('Department:', department);
        
        if (!window.zkAuthUtils) {
            throw new Error('zk_auth_utils.js chưa được load. Vui lòng kiểm tra thứ tự load scripts.');
        }
        
        // 1. Compute commitment from password
        console.log('Computing commitment from password...');
        const commitment = await window.zkAuthUtils.computeCommitment(password);
        console.log('Commitment computed:', commitment);
        
        // 2. Use department from parameter (selected by user in form)
        // Fallback: Extract department from email if not provided
        if (!department && email && email.includes('@')) {
            const emailParts = email.split('@');
            if (emailParts.length > 1) {
                const domainParts = emailParts[1].split('.');
                if (domainParts.length > 0) {
                    department = domainParts[0]; // Get first part before first dot
                }
            }
        }
        
        console.log('Final department:', department);
        
        // 3. Compute secret hash (hash of password for Merkle tree)
        const secretHash = await window.zkAuthUtils.computeCommitment(password);
        
        // 4. Send registration data to backend
        const csrfToken = window.zkAuthUtils.getCookie('csrftoken');
        
        const response = await fetch('/user/sign-up/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken
            },
            body: JSON.stringify({
                full_name: fullName,
                username: username,
                email: email,
                phone: phone,
                zk_commitment: commitment,
                department: department,
                zk_secret_hash: secretHash
            })
        });
        
        // Check response
        if (!response.ok) {
            let errorMessage = `HTTP ${response.status}: `;
            try {
                const errorData = await response.json();
                errorMessage += errorData.message || errorData.error || 'Unknown error';
                console.error('Error response:', errorData);
            } catch (e) {
                const text = await response.text();
                errorMessage += text || 'Unknown error';
                console.error('Error response (text):', text);
            }
            throw new Error(errorMessage);
        }
        
        const result = await response.json();
        
        if (result.success) {
            console.log('Registration successful!');
            alert('Đăng ký thành công! Bạn đã được tự động đăng nhập.');
            // Redirect
            window.location.href = result.redirect || '/';
        } else {
            throw new Error(result.message || 'Đăng ký thất bại');
        }
        
    } catch (error) {
        console.error('Error in ZK registration:', error);
        alert('Lỗi đăng ký ZK: ' + error.message);
        throw error;
    }
}

// Export
window.zkRegister = zkRegister;

