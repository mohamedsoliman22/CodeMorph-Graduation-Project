#!/usr/bin/env python3
"""
Test script for Admin Project Management Features
Tests the new admin functionality for viewing and managing user projects
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from auth import (
    init_db, get_user_by_id, get_all_projects_admin, 
    get_user_projects_admin, get_project_by_id_admin,
    delete_project_admin, create_project, create_user
)

def test_admin_project_features():
    print("🔧 Testing Admin Project Management Features")
    print("=" * 50)
    
    # Initialize database
    print("1. Initializing database...")
    init_db()
    
    # Test with the existing admin user (should exist from previous setup)
    admin_user = None
    
    # Try to find an existing admin user
    import sqlite3
    from auth import DATABASE
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT id FROM users WHERE is_admin = 1 LIMIT 1')
    admin_result = cursor.fetchone()
    
    if admin_result:
        admin_user_id = admin_result[0]
        admin_user = get_user_by_id(admin_user_id)
        print(f"✅ Found admin user: {admin_user.username} (ID: {admin_user_id})")
    else:
        print("❌ No admin user found. Please run create_admin.py first.")
        return False
    
    # Create a test user if none exists
    cursor.execute('SELECT id FROM users WHERE is_admin = 0 LIMIT 1')
    test_user_result = cursor.fetchone()
    
    if not test_user_result:
        print("2. Creating test user...")
        success, user_id = create_user("test_user", "test@example.com", "password123")
        if success:
            print(f"✅ Created test user with ID: {user_id}")
        else:
            print(f"❌ Failed to create test user: {user_id}")
            return False
    else:
        user_id = test_user_result[0]
        print(f"✅ Found existing test user with ID: {user_id}")
    
    # Create test projects for the user
    print("3. Creating test projects...")
    test_projects = [
        ("UML Class Diagram", "class_diagram.png", "/path/to/class_diagram.png"),
        ("Sequence Diagram", "sequence_diagram.png", "/path/to/sequence_diagram.png"),
        ("Component Diagram", "component_diagram.png", "/path/to/component_diagram.png")
    ]
    
    created_projects = []
    for project_name, image_filename, image_path in test_projects:
        project_id = create_project(user_id, project_name, image_filename, image_path)
        if project_id:
            created_projects.append(project_id)
            print(f"   ✅ Created project: {project_name} (ID: {project_id})")
        else:
            print(f"   ❌ Failed to create project: {project_name}")
    
    conn.close()
    
    print(f"\n4. Testing admin access to all projects...")
    
    # Test get_all_projects_admin
    all_projects, total = get_all_projects_admin(admin_user_id, page=1, per_page=10)
    print(f"   ✅ Retrieved {len(all_projects)} projects out of {total} total")
    
    for project in all_projects[:3]:  # Show first 3
        print(f"      - {project['project_name']} by {project['username']} (Progress: {project['progress_percentage']}%)")
    
    # Test get_user_projects_admin
    print(f"\n5. Testing admin access to specific user's projects...")
    user_projects = get_user_projects_admin(admin_user_id, user_id)
    print(f"   ✅ Retrieved {len(user_projects)} projects for user ID {user_id}")
    
    for project in user_projects:
        print(f"      - {project['project_name']} (Status: {project['status']})")
    
    # Test get_project_by_id_admin
    if created_projects:
        print(f"\n6. Testing admin access to specific project details...")
        project_details = get_project_by_id_admin(admin_user_id, created_projects[0])
        if project_details:
            print(f"   ✅ Retrieved project details: {project_details['project_name']}")
            print(f"      Owner: {project_details['username']}")
            print(f"      Created: {project_details['created_at']}")
            print(f"      Language: {project_details.get('code_language', 'Not set')}")
        else:
            print(f"   ❌ Failed to retrieve project details")
    
    # Test access control (non-admin user)
    print(f"\n7. Testing access control (non-admin should fail)...")
    non_admin_projects, non_admin_total = get_all_projects_admin(user_id, page=1, per_page=10)
    if len(non_admin_projects) == 0 and non_admin_total == 0:
        print("   ✅ Non-admin user correctly denied access")
    else:
        print("   ❌ Non-admin user incorrectly granted access")
    
    # Test delete functionality (optional - comment out to preserve test data)
    print(f"\n8. Testing admin delete project functionality...")
    if created_projects and len(created_projects) > 1:
        test_project_id = created_projects[-1]  # Delete the last created project
        success, message = delete_project_admin(admin_user_id, test_project_id)
        if success:
            print(f"   ✅ Successfully deleted project: {message}")
        else:
            print(f"   ❌ Failed to delete project: {message}")
    else:
        print("   ⚠️ Skipping delete test - no projects available")
    
    print(f"\n9. Summary of Admin Routes Available:")
    print("   📊 /admin - Main dashboard with project overview")
    print("   📁 /admin/projects - View all projects in system")
    print("   👤 /admin/users/<id>/projects - View specific user's projects")
    print("   🔍 /admin/projects/<id> - View detailed project information")
    print("   💾 /admin/projects/<id>/export - Export any project")
    print("   🗑️ /admin/projects/<id>/delete - Delete any project")
    
    print(f"\n✅ Admin Project Management System Testing Complete!")
    print("🌐 Access the admin dashboard at: http://localhost:5000/admin")
    print("🔐 Login with your admin credentials to test the web interface")
    
    return True

if __name__ == "__main__":
    try:
        test_admin_project_features()
    except Exception as e:
        print(f"❌ Test failed with error: {str(e)}")
        import traceback
        traceback.print_exc() 