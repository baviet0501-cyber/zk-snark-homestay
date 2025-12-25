# hotel/payment_utils.py
"""
Utilities for ZK-SNARK payment commitment calculation
Matches the SimpleHash implementation in payment_check.circom
"""

import hashlib


def simple_hash_circuit(value):
    """
    Simple hash function matching the circuit implementation
    In circuit: out = in^2 + in + 1 (mod p)
    For Python, we'll use SHA256 and convert to hex string
    Then convert to integer for comparison
    
    Note: This is a simplified version. In production, you'd want to use
    the exact same arithmetic as the circuit (mod p where p is the prime field).
    """
    if isinstance(value, (int, float)):
        value = str(int(value))
    if isinstance(value, str):
        value = value.encode('utf-8')
    return hashlib.sha256(value).hexdigest()


def simple_hash_circuit_numeric(value):
    """
    Simple hash function matching the circuit implementation
    Circuit: out = in^2 + in + 1 (mod p)
    
    Uses the same field prime as the circuit (bn128 field)
    """
    # Convert to integer
    if isinstance(value, (int, float)):
        val_int = int(value)
    else:
        val_int = int(str(value))
    
    # Field prime for bn128 curve (same as circuit)
    # p = 21888242871839275222246405745257275088548364400416034343698204186575808495617
    p = 21888242871839275222246405745257275088548364400416034343698204186575808495617
    
    # Simulate: out = in^2 + in + 1 (mod p)
    # Use Python's arbitrary precision integers
    val_big = int(val_int)
    result = (val_big * val_big + val_big + 1) % p
    
    return result


def compute_payment_commitment(booking_total, salt):
    """
    Compute payment commitment matching the circuit logic
    
    Circuit logic (updated):
    - combined_input = booking_total * 1000000000 + salt (computed on frontend)
    - commitment = SimpleHash(combined_input)
    - SimpleHash: out = in^2 + in + 1
    
    Args:
        booking_total: Total amount in VND (int or Decimal)
        salt: Salt value (booking_id converted to number)
    
    Returns:
        commitment as integer (matching circuit output)
    """
    # Convert to integers
    total_int = int(float(booking_total))
    
    # Convert salt to number (if string, use hash of string)
    if isinstance(salt, str):
        # Convert string to number: sum of char codes
        salt_int = 0
        for char in salt:
            salt_int = (salt_int * 31 + ord(char)) % (2**31)
    else:
        salt_int = int(salt)
    
    # Combine: booking_total * 1000000000 + salt
    # This matches what frontend computes for combined_input
    combined_input = total_int * 1000000000 + salt_int
    
    # Hash: commitment = combined_input^2 + combined_input + 1
    commitment = simple_hash_circuit_numeric(combined_input)
    
    return str(commitment)


def verify_payment_commitment(booking_total, salt, commitment):
    """
    Verify that commitment matches the computed value
    
    Args:
        booking_total: Total amount in VND
        salt: Salt value
        commitment: Expected commitment hash
    
    Returns:
        bool: True if commitment matches
    """
    computed = compute_payment_commitment(booking_total, salt)
    return computed.lower() == commitment.lower()

