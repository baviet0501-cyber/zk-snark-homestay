#!/usr/bin/env python
"""
Script để tạo sample data cho Merkle Tree Viewer
Chạy: python create_merkle_sample.py
"""
import os
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'hms_prj.settings')
django.setup()

from userauths.models import User, Profile, MerkleTree
from userauths.merkle_utils import update_merkle_tree

# Tạo sample users với departments
sample_users = [
    {'email': 'alice@sales.company.com', 'username': 'alice', 'full_name': 'Alice Sales', 'department': 'sales'},
    {'email': 'bob@sales.company.com', 'username': 'bob', 'full_name': 'Bob Sales', 'department': 'sales'},
    {'email': 'carol@sales.company.com', 'username': 'carol', 'full_name': 'Carol Sales', 'department': 'sales'},
    {'email': 'khanq@it.company.com', 'username': 'khanq', 'full_name': 'Khanq IT', 'department': 'it'},
    {'email': 'admin@it.company.com', 'username': 'admin_it', 'full_name': 'Admin IT', 'department': 'it'},
]

print("Creating sample users...")
for user_data in sample_users:
    email = user_data['email']
    if not User.objects.filter(email=email).exists():
        user = User.objects.create(
            email=email,
            username=user_data['username'],
            full_name=user_data['full_name'],
            department=user_data['department'],
            zk_commitment='sample_commitment_' + email.replace('@', '_').replace('.', '_'),  # Sample commitment
            zk_secret_hash='sample_hash_' + email.replace('@', '_').replace('.', '_')  # Sample hash
        )
        user.set_unusable_password()
        user.save()
        print(f"  ✓ Created user: {email}")
    else:
        # Update existing user
        user = User.objects.get(email=email)
        user.department = user_data['department']
        if not user.zk_commitment:
            user.zk_commitment = 'sample_commitment_' + email.replace('@', '_').replace('.', '_')
        if not user.zk_secret_hash:
            user.zk_secret_hash = 'sample_hash_' + email.replace('@', '_').replace('.', '_')
        user.save()
        print(f"  ✓ Updated user: {email}")

# Tạo Merkle trees cho các departments
print("\nCreating Merkle trees...")
departments = ['sales', 'it']
for dept in departments:
    try:
        update_merkle_tree(dept)
        print(f"  ✓ Created/Updated Merkle tree for: {dept}")
    except Exception as e:
        print(f"  ✗ Error creating Merkle tree for {dept}: {e}")

print("\n✅ Sample data created!")
print("\nBây giờ bạn có thể:")
print("1. Truy cập: http://127.0.0.1:8000/user/merkle/")
print("2. Chọn 'employees_sales.json' hoặc 'employees_it.json'")
print("3. Xem data từ database!")

