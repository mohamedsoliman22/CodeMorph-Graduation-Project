#!/usr/bin/env python3
"""
Admin User Creation Script
Creates the first admin user for the UML Diagram Processor system.
Run this script once to set up initial admin access.
"""

import sys
import getpass
from auth import create_admin_user, init_db

def main():
    print("=" * 60)
    print("🔐 UML Diagram Processor - Admin User Setup")
    print("=" * 60)
    print()
    
    # Initialize database
    print("📊 Initializing database...")
    init_db()
    print("✅ Database initialized successfully!")
    print()
    
    print("👤 Creating your first admin user...")
    print("⚠️  This user will have full administrative privileges!")
    print()
    
    # Get admin user details
    while True:
        username = input("Enter admin username: ").strip()
        if len(username) >= 3:
            break
        print("❌ Username must be at least 3 characters long!")
    
    while True:
        email = input("Enter admin email: ").strip()
        if "@" in email and "." in email:
            break
        print("❌ Please enter a valid email address!")
    
    while True:
        password = getpass.getpass("Enter admin password: ")
        if len(password) >= 6:
            confirm_password = getpass.getpass("Confirm admin password: ")
            if password == confirm_password:
                break
            else:
                print("❌ Passwords do not match! Please try again.")
        else:
            print("❌ Password must be at least 6 characters long!")
    
    print()
    print("🔄 Creating admin user...")
    
    # Create admin user
    success, result = create_admin_user(username, email, password)
    
    if success:
        print("✅ Admin user created successfully!")
        print()
        print("🎉 Setup Complete!")
        print(f"👤 Admin Username: {username}")
        print(f"📧 Admin Email: {email}")
        print()
        print("🚀 You can now:")
        print("   1. Start the application: python web_app.py")
        print("   2. Login with your admin credentials")
        print("   3. Access the admin dashboard at: http://localhost:5000/admin")
        print()
        print("🔒 Security Features Enabled:")
        print("   ✓ Role-based access control")
        print("   ✓ IP address tracking")
        print("   ✓ Activity logging")
        print("   ✓ Admin-only dashboard access")
        print()
        print("⚠️  Important Security Notes:")
        print("   • Keep your admin credentials secure")
        print("   • All admin actions are logged")
        print("   • Only admins can access /admin routes")
        print("   • Regular users cannot see admin features")
        
    else:
        print(f"❌ Error creating admin user: {result}")
        print("💡 This might happen if:")
        print("   • Username or email already exists")
        print("   • Database connection failed")
        print("   • Invalid input provided")
        sys.exit(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Setup cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1) 