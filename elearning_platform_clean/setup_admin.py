#!/usr/bin/env python
"""
Setup script to create default admin account for development
Run this after migrations: python setup_admin.py
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()

def create_default_admin():
    """Create default admin account"""
    
    # Check if admin already exists
    if User.objects.filter(username='admin').exists():
        print("✓ Admin account 'admin' already exists")
        return
    
    # Create admin user
    admin = User.objects.create_superuser(
        email='admin@example.com',
        username='admin',
        password='admin'
    )
    admin.first_name = 'Admin'
    admin.last_name = 'User'
    admin.role = 'admin'
    admin.is_staff = True
    admin.is_superuser = True
    admin.save()
    
    print("✓ Default admin account created successfully!")
    print("  Username: admin")
    print("  Password: admin")
    print("  Email: admin@example.com")
    print("\n⚠️  NOTE: Change this password in production!")
    print("  Access admin at: http://localhost:8000/admin/login/")

if __name__ == '__main__':
    create_default_admin()
