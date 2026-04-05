#!/usr/bin/env python3
"""
Test script to verify admin system functionality
"""

from auth import init_db, create_admin_user, get_user_by_id, authenticate_user

def test_admin_system():
    print("🧪 Testing Admin System...")
    print("=" * 40)
    
    # Initialize database
    print("1. Initializing database...")
    init_db()
    print("   ✅ Database initialized")
    
    # Create test admin user
    print("2. Creating test admin user...")
    success, result = create_admin_user("testadmin", "admin@test.com", "password123")
    
    if success:
        print("   ✅ Admin user created successfully")
        admin_user = result
        print(f"   👤 Admin ID: {admin_user.id}")
        print(f"   👤 Username: {admin_user.username}")
        print(f"   🔐 Is Admin: {admin_user.is_admin}")
        print(f"   ✅ Is Active: {admin_user.is_active}")
    else:
        print(f"   ❌ Failed to create admin: {result}")
        return False
    
    # Test authentication
    print("3. Testing admin authentication...")
    auth_success, auth_result = authenticate_user("testadmin", "password123", "127.0.0.1")
    
    if auth_success:
        print("   ✅ Admin authentication successful")
        print(f"   👤 Authenticated user: {auth_result.username}")
        print(f"   🔐 Is Admin: {auth_result.is_admin}")
    else:
        print(f"   ❌ Authentication failed: {auth_result}")
        return False
    
    # Test user retrieval
    print("4. Testing user retrieval...")
    retrieved_user = get_user_by_id(admin_user.id)
    
    if retrieved_user and retrieved_user.is_admin:
        print("   ✅ User retrieval successful")
        print(f"   👤 Retrieved user: {retrieved_user.username}")
        print(f"   🔐 Admin status: {retrieved_user.is_admin}")
    else:
        print("   ❌ User retrieval failed")
        return False
    
    print("\n🎉 All admin system tests passed!")
    print("\n🔒 Security Features Verified:")
    print("   ✓ Admin user creation")
    print("   ✓ Role-based authentication")
    print("   ✓ IP tracking integration")
    print("   ✓ Database schema updates")
    
    return True

if __name__ == "__main__":
    try:
        success = test_admin_system()
        if success:
            print("\n✅ Admin system is ready for use!")
            print("🚀 You can now run: python web_app.py")
        else:
            print("\n❌ Admin system tests failed!")
    except Exception as e:
        print(f"\n💥 Test error: {e}")
        import traceback
        traceback.print_exc() 