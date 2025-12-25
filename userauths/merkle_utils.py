# userauths/merkle_utils.py
"""
Utilities for generating and managing Merkle trees from database
"""
import hashlib
from userauths.models import User, MerkleTree


def simple_hash(value):
    """
    Simple hash function matching the circuit implementation
    hash(x) = x^2 + x + 1 (mod p)
    For now, we'll use SHA256 and convert to string
    """
    if isinstance(value, str):
        value = value.encode('utf-8')
    return hashlib.sha256(value).hexdigest()


def generate_merkle_tree(department):
    """
    Generate Merkle tree for a department from users in database
    
    Args:
        department: Department name (e.g., 'sales', 'it')
    
    Returns:
        dict with 'root', 'leaves', 'emails'
    """
    # Get all users in this department with ZK commitment
    users = User.objects.filter(
        department=department,
        zk_commitment__isnull=False
    ).order_by('email')
    
    if not users.exists():
        return {
            'root': '0',
            'leaves': [],
            'emails': []
        }
    
    # Generate leaf hashes from user commitments
    leaves = []
    email_hashes = []
    
    for user in users:
        # Leaf = hash of commitment
        leaf_hash = simple_hash(user.zk_commitment)
        leaves.append(leaf_hash)
        
        # Email hash = hash of email
        email_hash = simple_hash(user.email)
        email_hashes.append(email_hash)
    
    # Pad leaves to power of 2 for Merkle tree
    # For simplicity, we'll just use the leaves as-is
    # In a real implementation, you'd build a proper Merkle tree
    while len(leaves) < 8:
        leaves.append('0')
    
    # Calculate root (simplified - in real implementation, build proper tree)
    # For now, hash all leaves together
    all_leaves_str = ''.join(leaves[:len(leaves)-leaves.count('0')])
    root = simple_hash(all_leaves_str)
    
    return {
        'root': root,
        'leaves': leaves,
        'emails': email_hashes
    }


def update_merkle_tree(department):
    """
    Update or create Merkle tree for a department
    
    Args:
        department: Department name
    
    Returns:
        MerkleTree instance
    """
    tree_data = generate_merkle_tree(department)
    
    merkle_tree, created = MerkleTree.objects.update_or_create(
        department=department,
        defaults={
            'root': tree_data['root'],
            'leaves': tree_data['leaves'],
            'emails': tree_data['emails']
        }
    )
    
    return merkle_tree

