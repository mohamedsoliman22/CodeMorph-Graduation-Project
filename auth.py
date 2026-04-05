import sqlite3
import hashlib
import os
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin

# Database file
DATABASE = 'users.db'

class User(UserMixin):
    def __init__(self, id, username, email, is_admin=False, is_active=True):
        self.id = id
        self.username = username
        self.email = email
        self.is_admin = is_admin
        self._is_active = is_active  # Use private attribute to avoid Flask-Login conflict
    
    def is_admin_user(self):
        return self.is_admin
    
    def is_account_active(self):
        return self._is_active
    
    @property
    def is_active(self):
        """Override Flask-Login's is_active property"""
        return self._is_active

def init_db():
    """Initialize the user database"""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP,
            diagrams_processed INTEGER DEFAULT 0,
            total_detections INTEGER DEFAULT 0,
            is_admin BOOLEAN DEFAULT 0,
            is_active BOOLEAN DEFAULT 1,
            last_ip_address TEXT
        )
    ''')
    
    # Add new columns to existing users table if they don't exist
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN last_login TIMESTAMP')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN diagrams_processed INTEGER DEFAULT 0')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN total_detections INTEGER DEFAULT 0')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Add admin and security columns
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN is_admin BOOLEAN DEFAULT 0')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 1')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute('ALTER TABLE users ADD COLUMN last_ip_address TEXT')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Create user activity table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_activity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            activity_type TEXT NOT NULL,
            activity_details TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Create projects table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            project_name TEXT NOT NULL,
            image_filename TEXT NOT NULL,
            image_path TEXT NOT NULL,
            status TEXT DEFAULT 'uploaded',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_modified TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            text_detection_completed BOOLEAN DEFAULT 0,
            shapes_detection_completed BOOLEAN DEFAULT 0,
            uml_extraction_completed BOOLEAN DEFAULT 0,
            plantuml_generated BOOLEAN DEFAULT 0,
            code_generated BOOLEAN DEFAULT 0,
            uml_data TEXT,
            plantuml_code TEXT,
            generated_code TEXT,
            code_language TEXT,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
    ''')
    
    # Add SOLID analysis columns to projects table if they don't exist
    try:
        cursor.execute('ALTER TABLE projects ADD COLUMN solid_analysis_completed BOOLEAN DEFAULT 0')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute('ALTER TABLE projects ADD COLUMN solid_analysis_data TEXT')
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    # Update existing users to have default values for new columns
    cursor.execute('''
        UPDATE users 
        SET diagrams_processed = 0, total_detections = 0 
        WHERE diagrams_processed IS NULL OR total_detections IS NULL
    ''')
    
    conn.commit()
    conn.close()

def create_user(username, email, password):
    """Create a new user"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Check if user already exists
        cursor.execute('SELECT * FROM users WHERE username = ? OR email = ?', (username, email))
        if cursor.fetchone():
            conn.close()
            return False, "Username or email already exists"
        
        # Hash password and create user
        password_hash = generate_password_hash(password)
        cursor.execute(
            'INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)',
            (username, email, password_hash)
        )
        
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        
        return True, User(user_id, username, email)
    except Exception as e:
        return False, str(e)

def authenticate_user(username, password, ip_address=None):
    """Authenticate a user with security tracking"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, username, email, password_hash, is_admin, is_active FROM users WHERE username = ?', (username,))
        user_data = cursor.fetchone()
        
        if user_data and check_password_hash(user_data[3], password):
            # Check if account is active
            if not user_data[5]:  # is_active
                conn.close()
                return False, "Account has been deactivated"
            
            # Update last IP address if provided
            if ip_address:
                cursor.execute('UPDATE users SET last_ip_address = ? WHERE id = ?', (ip_address, user_data[0]))
                conn.commit()
            
            conn.close()
            return True, User(user_data[0], user_data[1], user_data[2], bool(user_data[4]), bool(user_data[5]))
        else:
            conn.close()
            return False, "Invalid username or password"
    except Exception as e:
        return False, str(e)

def get_user_by_id(user_id):
    """Get user by ID for Flask-Login"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('SELECT id, username, email, is_admin, is_active FROM users WHERE id = ?', (user_id,))
        user_data = cursor.fetchone()
        conn.close()
        
        if user_data:
            return User(user_data[0], user_data[1], user_data[2], bool(user_data[3]), bool(user_data[4]))
        return None
    except Exception as e:
        return None

def update_last_login(user_id):
    """Update user's last login timestamp"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?', (user_id,))
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def log_user_activity(user_id, activity_type, activity_details=None):
    """Log user activity"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute(
            'INSERT INTO user_activity (user_id, activity_type, activity_details) VALUES (?, ?, ?)',
            (user_id, activity_type, activity_details)
        )
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def increment_user_stats(user_id, diagrams_processed=0, total_detections=0):
    """Increment user statistics"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE users 
            SET diagrams_processed = diagrams_processed + ?, 
                total_detections = total_detections + ? 
            WHERE id = ?
        ''', (diagrams_processed, total_detections, user_id))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        return False

def get_user_profile_data(user_id):
    """Get comprehensive user profile data"""
    try:
        import logging
        logging.info(f"Getting profile data for user ID: {user_id}")
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Get user basic info and stats
        cursor.execute('''
            SELECT username, email, created_at, last_login, 
                   diagrams_processed, total_detections 
            FROM users WHERE id = ?
        ''', (user_id,))
        user_data = cursor.fetchone()
        
        if not user_data:
            logging.error(f"No user data found for ID: {user_id}")
            return None
        
        logging.info(f"Found user data: {user_data}")
        
        # Get recent activity (last 10 activities)
        cursor.execute('''
            SELECT activity_type, activity_details, timestamp 
            FROM user_activity 
            WHERE user_id = ? 
            ORDER BY timestamp DESC 
            LIMIT 10
        ''', (user_id,))
        recent_activity = cursor.fetchall()
        
        # Get activity summary for this month
        cursor.execute('''
            SELECT COUNT(*) 
            FROM user_activity 
            WHERE user_id = ? 
            AND datetime(timestamp) >= datetime('now', 'start of month')
        ''', (user_id,))
        monthly_activity = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            'username': user_data[0],
            'email': user_data[1],
            'created_at': user_data[2],
            'last_login': user_data[3],
            'diagrams_processed': user_data[4],
            'total_detections': user_data[5],
            'recent_activity': recent_activity,
            'monthly_activity': monthly_activity
        }
    except Exception as e:
        return None

def change_user_password(user_id, old_password, new_password):
    """Change user password"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Get current password hash
        cursor.execute('SELECT password_hash FROM users WHERE id = ?', (user_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return False, "User not found"
        
        current_hash = result[0]
        
        # Verify old password
        if not check_password_hash(current_hash, old_password):
            conn.close()
            return False, "Current password is incorrect"
        
        # Update password
        new_hash = generate_password_hash(new_password)
        cursor.execute('UPDATE users SET password_hash = ? WHERE id = ?', (new_hash, user_id))
        
        conn.commit()
        conn.close()
        return True, "Password changed successfully"
    except Exception as e:
        return False, str(e)

# Project Management Functions

def create_project(user_id, project_name, image_filename, image_path):
    """Create a new project for a user"""
    try:
        import logging
        logging.info(f"Creating project for user {user_id}: {project_name}")
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO projects (user_id, project_name, image_filename, image_path, status)
            VALUES (?, ?, ?, ?, 'uploaded')
        ''', (user_id, project_name, image_filename, image_path))
        
        project_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        logging.info(f"Project created successfully with ID: {project_id}")
        return True, project_id
    except Exception as e:
        import logging
        logging.error(f"Error creating project: {str(e)}")
        return False, str(e)

def get_user_projects(user_id, limit=20):
    """Get all projects for a user"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, project_name, image_filename, status, created_at, last_modified,
                   text_detection_completed, shapes_detection_completed, 
                   uml_extraction_completed, plantuml_generated, code_generated,
                   code_language, solid_analysis_completed
            FROM projects 
            WHERE user_id = ? 
            ORDER BY last_modified DESC 
            LIMIT ?
        ''', (user_id, limit))
        
        projects = []
        for row in cursor.fetchall():
            project = {
                'id': row[0],
                'project_name': row[1],
                'image_filename': row[2],
                'status': row[3],
                'created_at': row[4],
                'last_modified': row[5],
                'text_detection_completed': bool(row[6]),
                'shapes_detection_completed': bool(row[7]),
                'uml_extraction_completed': bool(row[8]),
                'plantuml_generated': bool(row[9]),
                'code_generated': bool(row[10]),
                'code_language': row[11],
                'solid_analysis_completed': bool(row[12]),
                'progress_percentage': calculate_project_progress(row[6], row[7], row[8], row[9], row[10], row[12])
            }
            projects.append(project)
        
        conn.close()
        return projects
    except Exception as e:
        import logging
        logging.error(f"Error getting user projects: {str(e)}")
        return []

def get_project_by_id(project_id, user_id):
    """Get a specific project by ID (with user verification)"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM projects 
            WHERE id = ? AND user_id = ?
        ''', (project_id, user_id))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'user_id': row[1],
                'project_name': row[2],
                'image_filename': row[3],
                'image_path': row[4],
                'status': row[5],
                'created_at': row[6],
                'last_modified': row[7],
                'text_detection_completed': bool(row[8]),
                'shapes_detection_completed': bool(row[9]),
                'uml_extraction_completed': bool(row[10]),
                'plantuml_generated': bool(row[11]),
                'code_generated': bool(row[12]),
                'uml_data': row[13],
                'plantuml_code': row[14],
                'generated_code': row[15],
                'code_language': row[16],
                'solid_analysis_completed': bool(row[17]) if len(row) > 17 else False,
                'solid_analysis_data': row[18] if len(row) > 18 else None
            }
        return None
    except Exception as e:
        import logging
        logging.error(f"Error getting project by ID: {str(e)}")
        return None

def update_project_progress(project_id, **kwargs):
    """Update project progress and data"""
    try:
        import logging
        logging.info(f"Updating project {project_id} with: {kwargs}")
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Build dynamic update query
        update_fields = []
        values = []
        
        valid_fields = [
            'status', 'text_detection_completed', 'shapes_detection_completed',
            'uml_extraction_completed', 'plantuml_generated', 'code_generated',
            'uml_data', 'plantuml_code', 'generated_code', 'code_language',
            'solid_analysis_completed', 'solid_analysis_data'
        ]
        
        for field, value in kwargs.items():
            if field in valid_fields:
                update_fields.append(f"{field} = ?")
                values.append(value)
        
        if update_fields:
            update_fields.append("last_modified = CURRENT_TIMESTAMP")
            query = f"UPDATE projects SET {', '.join(update_fields)} WHERE id = ?"
            values.append(project_id)
            
            cursor.execute(query, values)
            conn.commit()
        
        conn.close()
        return True
    except Exception as e:
        import logging
        logging.error(f"Error updating project progress: {str(e)}")
        return False

def calculate_project_progress(text_det, shapes_det, uml_ext, plantuml_gen, code_gen, solid_analysis=False):
    """Calculate project completion percentage"""
    steps = [text_det, shapes_det, uml_ext, plantuml_gen, code_gen, solid_analysis]
    completed_steps = sum(1 for step in steps if step)
    return int((completed_steps / len(steps)) * 100)

def delete_project(project_id, user_id):
    """Delete a project (with user verification)"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # First verify the project belongs to the user
        cursor.execute('SELECT image_path FROM projects WHERE id = ? AND user_id = ?', (project_id, user_id))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return False, "Project not found or access denied"
        
        image_path = result[0]
        
        # Delete the project record
        cursor.execute('DELETE FROM projects WHERE id = ? AND user_id = ?', (project_id, user_id))
        conn.commit()
        conn.close()
        
        # Try to delete the image file
        try:
            if os.path.exists(image_path):
                os.remove(image_path)
        except Exception as file_error:
            import logging
            logging.warning(f"Could not delete image file {image_path}: {file_error}")
        
        return True, "Project deleted successfully"
    except Exception as e:
        return False, str(e)

# Admin Functions

def create_admin_user(username, email, password):
    """Create an admin user"""
    try:
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Check if user already exists
        cursor.execute('SELECT * FROM users WHERE username = ? OR email = ?', (username, email))
        if cursor.fetchone():
            conn.close()
            return False, "Username or email already exists"
        
        # Hash password and create admin user
        password_hash = generate_password_hash(password)
        cursor.execute(
            'INSERT INTO users (username, email, password_hash, is_admin) VALUES (?, ?, ?, 1)',
            (username, email, password_hash)
        )
        
        conn.commit()
        user_id = cursor.lastrowid
        conn.close()
        
        return True, User(user_id, username, email, True, True)
    except Exception as e:
        return False, str(e)

def get_all_users(admin_user_id, page=1, per_page=20):
    """Get all users (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return [], 0
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        offset = (page - 1) * per_page
        cursor.execute('''
            SELECT id, username, email, created_at, last_login, 
                   diagrams_processed, total_detections, is_admin, is_active, last_ip_address
            FROM users 
            ORDER BY created_at DESC 
            LIMIT ? OFFSET ?
        ''', (per_page, offset))
        
        users = []
        for row in cursor.fetchall():
            users.append({
                'id': row[0],
                'username': row[1],
                'email': row[2],
                'created_at': row[3],
                'last_login': row[4],
                'diagrams_processed': row[5],
                'total_detections': row[6],
                'is_admin': bool(row[7]),
                'is_active': bool(row[8]),
                'last_ip_address': row[9]
            })
        
        # Get total count
        cursor.execute('SELECT COUNT(*) FROM users')
        total = cursor.fetchone()[0]
        
        conn.close()
        return users, total
    except Exception as e:
        return [], 0

def get_system_stats(admin_user_id):
    """Get system statistics (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return {}
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        stats = {}
        
        # User statistics
        cursor.execute('SELECT COUNT(*) FROM users')
        stats['total_users'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM users WHERE is_active = 1')
        stats['active_users'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM users WHERE is_admin = 1')
        stats['admin_users'] = cursor.fetchone()[0]
        
        # Project statistics
        cursor.execute('SELECT COUNT(*) FROM projects')
        stats['total_projects'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM projects WHERE uml_extraction_completed = 1')
        stats['completed_projects'] = cursor.fetchone()[0]
        
        # Activity statistics
        cursor.execute('SELECT COUNT(*) FROM user_activity')
        stats['total_activities'] = cursor.fetchone()[0]
        
        cursor.execute('SELECT COUNT(*) FROM user_activity WHERE DATE(timestamp) = DATE("now")')
        stats['today_activities'] = cursor.fetchone()[0]
        
        # Most active users
        cursor.execute('''
            SELECT u.username, u.diagrams_processed, u.total_detections
            FROM users u
            WHERE u.is_active = 1
            ORDER BY u.total_detections DESC
            LIMIT 5
        ''')
        stats['top_users'] = [{'username': row[0], 'diagrams': row[1], 'detections': row[2]} 
                             for row in cursor.fetchall()]
        
        # Recent activity
        cursor.execute('''
            SELECT ua.activity_type, ua.activity_details, ua.timestamp, u.username
            FROM user_activity ua
            JOIN users u ON ua.user_id = u.id
            ORDER BY ua.timestamp DESC
            LIMIT 10
        ''')
        stats['recent_activities'] = [{'type': row[0], 'details': row[1], 'timestamp': row[2], 'username': row[3]} 
                                     for row in cursor.fetchall()]
        
        conn.close()
        return stats
    except Exception as e:
        return {}

def toggle_user_status(admin_user_id, target_user_id, action):
    """Toggle user active status or admin rights (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return False, "Access denied"
        
        # Prevent admin from deactivating themselves
        if admin_user_id == target_user_id and action == 'deactivate':
            return False, "Cannot deactivate your own account"
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        if action == 'activate':
            cursor.execute('UPDATE users SET is_active = 1 WHERE id = ?', (target_user_id,))
            message = "User activated successfully"
        elif action == 'deactivate':
            cursor.execute('UPDATE users SET is_active = 0 WHERE id = ?', (target_user_id,))
            message = "User deactivated successfully"
        elif action == 'promote':
            cursor.execute('UPDATE users SET is_admin = 1 WHERE id = ?', (target_user_id,))
            message = "User promoted to admin successfully"
        elif action == 'demote':
            # Prevent admin from demoting themselves
            if admin_user_id == target_user_id:
                return False, "Cannot demote your own admin rights"
            cursor.execute('UPDATE users SET is_admin = 0 WHERE id = ?', (target_user_id,))
            message = "Admin rights removed successfully"
        else:
            return False, "Invalid action"
        
        conn.commit()
        conn.close()
        
        # Log the action
        log_user_activity(admin_user_id, 'admin_action', f'Performed {action} on user ID {target_user_id}')
        
        return True, message
    except Exception as e:
        return False, str(e)

def delete_user_account(admin_user_id, target_user_id):
    """Delete a user account and all associated data (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return False, "Access denied"
        
        # Prevent admin from deleting themselves
        if admin_user_id == target_user_id:
            return False, "Cannot delete your own account"
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Delete user's projects and associated files
        cursor.execute('SELECT image_path FROM projects WHERE user_id = ?', (target_user_id,))
        image_paths = cursor.fetchall()
        
        for path_tuple in image_paths:
            image_path = path_tuple[0]
            try:
                if os.path.exists(image_path):
                    os.remove(image_path)
            except Exception:
                pass  # Continue even if file deletion fails
        
        # Delete database records
        cursor.execute('DELETE FROM projects WHERE user_id = ?', (target_user_id,))
        cursor.execute('DELETE FROM user_activity WHERE user_id = ?', (target_user_id,))
        cursor.execute('DELETE FROM users WHERE id = ?', (target_user_id,))
        
        conn.commit()
        conn.close()
        
        # Log the action
        log_user_activity(admin_user_id, 'admin_action', f'Deleted user account ID {target_user_id}')
        
        return True, "User account deleted successfully"
    except Exception as e:
        return False, str(e)

def get_user_projects_admin(admin_user_id, target_user_id):
    """Get all projects for a specific user (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return []
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, project_name, image_filename, status, created_at, last_modified,
                   text_detection_completed, shapes_detection_completed, 
                   uml_extraction_completed, plantuml_generated, code_generated,
                   code_language, solid_analysis_completed, image_path
            FROM projects 
            WHERE user_id = ? 
            ORDER BY last_modified DESC
        ''', (target_user_id,))
        
        projects = []
        for row in cursor.fetchall():
            project = {
                'id': row[0],
                'project_name': row[1],
                'image_filename': row[2],
                'status': row[3],
                'created_at': row[4],
                'last_modified': row[5],
                'text_detection_completed': bool(row[6]),
                'shapes_detection_completed': bool(row[7]),
                'uml_extraction_completed': bool(row[8]),
                'plantuml_generated': bool(row[9]),
                'code_generated': bool(row[10]),
                'code_language': row[11],
                'solid_analysis_completed': bool(row[12]),
                'image_path': row[13],
                'progress_percentage': calculate_project_progress(row[6], row[7], row[8], row[9], row[10], row[12])
            }
            projects.append(project)
        
        conn.close()
        return projects
    except Exception as e:
        import logging
        logging.error(f"Error getting user projects for admin: {str(e)}")
        return []

def get_project_by_id_admin(admin_user_id, project_id):
    """Get a specific project by ID (admin access)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return None
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT p.*, u.username 
            FROM projects p
            JOIN users u ON p.user_id = u.id
            WHERE p.id = ?
        ''', (project_id,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'user_id': row[1],
                'username': row[-1],  # From JOIN
                'project_name': row[2],
                'image_filename': row[3],
                'image_path': row[4],
                'status': row[5],
                'created_at': row[6],
                'last_modified': row[7],
                'text_detection_completed': bool(row[8]),
                'shapes_detection_completed': bool(row[9]),
                'uml_extraction_completed': bool(row[10]),
                'plantuml_generated': bool(row[11]),
                'code_generated': bool(row[12]),
                'uml_data': row[13],
                'plantuml_code': row[14],
                'generated_code': row[15],
                'code_language': row[16],
                'solid_analysis_completed': bool(row[17]) if len(row) > 17 else False,
                'solid_analysis_data': row[18] if len(row) > 18 else None
            }
        return None
    except Exception as e:
        import logging
        logging.error(f"Error getting project by ID for admin: {str(e)}")
        return None

def get_all_projects_admin(admin_user_id, page=1, per_page=50):
    """Get all projects in the system (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return [], 0
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        offset = (page - 1) * per_page
        cursor.execute('''
            SELECT p.id, p.project_name, p.image_filename, p.status, p.created_at, 
                   p.last_modified, p.text_detection_completed, p.shapes_detection_completed,
                   p.uml_extraction_completed, p.plantuml_generated, p.code_generated,
                   p.code_language, p.solid_analysis_completed, u.username, p.user_id
            FROM projects p
            JOIN users u ON p.user_id = u.id
            ORDER BY p.last_modified DESC 
            LIMIT ? OFFSET ?
        ''', (per_page, offset))
        
        projects = []
        for row in cursor.fetchall():
            project = {
                'id': row[0],
                'project_name': row[1],
                'image_filename': row[2],
                'status': row[3],
                'created_at': row[4],
                'last_modified': row[5],
                'text_detection_completed': bool(row[6]),
                'shapes_detection_completed': bool(row[7]),
                'uml_extraction_completed': bool(row[8]),
                'plantuml_generated': bool(row[9]),
                'code_generated': bool(row[10]),
                'code_language': row[11],
                'solid_analysis_completed': bool(row[12]),
                'username': row[13],
                'user_id': row[14],
                'progress_percentage': calculate_project_progress(row[6], row[7], row[8], row[9], row[10], row[12])
            }
            projects.append(project)
        
        # Get total count
        cursor.execute('SELECT COUNT(*) FROM projects')
        total = cursor.fetchone()[0]
        
        conn.close()
        return projects, total
    except Exception as e:
        import logging
        logging.error(f"Error getting all projects for admin: {str(e)}")
        return [], 0

def delete_project_admin(admin_user_id, project_id):
    """Delete any project (admin only)"""
    try:
        # Verify admin access
        admin_user = get_user_by_id(admin_user_id)
        if not admin_user or not admin_user.is_admin:
            return False, "Access denied"
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        
        # Get project info first
        cursor.execute('SELECT image_path, project_name, user_id FROM projects WHERE id = ?', (project_id,))
        result = cursor.fetchone()
        
        if not result:
            conn.close()
            return False, "Project not found"
        
        image_path, project_name, user_id = result
        
        # Delete the project record
        cursor.execute('DELETE FROM projects WHERE id = ?', (project_id,))
        conn.commit()
        conn.close()
        
        # Try to delete the image file
        try:
            if os.path.exists(image_path):
                os.remove(image_path)
        except Exception as file_error:
            import logging
            logging.warning(f"Could not delete image file {image_path}: {file_error}")
        
        # Log the action
        log_user_activity(admin_user_id, 'admin_action', f'Deleted project "{project_name}" (ID: {project_id}) for user ID {user_id}')
        
        return True, "Project deleted successfully"
    except Exception as e:
        return False, str(e)