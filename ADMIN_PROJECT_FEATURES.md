# Admin Project Management Features

## Overview
The admin dashboard now includes comprehensive project management capabilities, allowing administrators to view, manage, and oversee all user projects in the system.

## New Features Added

### 🔧 Backend Functions (auth.py)
- `get_user_projects_admin(admin_user_id, target_user_id)` - Get all projects for a specific user
- `get_project_by_id_admin(admin_user_id, project_id)` - Get detailed project information  
- `get_all_projects_admin(admin_user_id, page, per_page)` - Get all projects with pagination
- `delete_project_admin(admin_user_id, project_id)` - Delete any project (admin only)

### 🌐 Web Routes (web_app.py)
- `/admin/users/<user_id>/projects` - View projects for a specific user
- `/admin/projects` - View all projects in the system (paginated)
- `/admin/projects/<project_id>` - View detailed project information
- `/admin/projects/<project_id>/delete` - Delete a project (POST)
- `/admin/projects/<project_id>/export` - Export a project

### 🎨 Templates Created
- `admin_user_projects.html` - Display projects for a specific user
- `admin_all_projects.html` - Display all projects with pagination
- `admin_project_details.html` - Show detailed project information

### 📊 Enhanced Admin Dashboard
- Added "Project Management" tab to main admin dashboard
- Project statistics cards (total, completed, in-progress)
- Quick actions and navigation buttons
- "Projects" button added to user management table

## Key Features

### 🔐 Security & Access Control
- All functions require admin authentication
- Role-based access control prevents unauthorized access
- Activity logging for all admin actions
- IP address tracking for security auditing

### 📋 Project Overview
- **Total Projects**: View count of all projects in system
- **Completed Projects**: See how many projects are fully processed
- **Progress Tracking**: Visual progress indicators for each project
- **User Association**: Link projects to their owners

### 🔍 Project Details
- **Full Project Information**: Name, owner, dates, status, language
- **Processing Progress**: Visual indicators for each pipeline stage
- **Generated Assets**: View UML data, PlantUML code, generated code
- **Original Images**: Display uploaded diagrams
- **SOLID Analysis**: Show code quality analysis results

### ⚡ Admin Actions
- **View Projects**: Browse all projects or filter by user
- **Export Projects**: Download complete project packages
- **Delete Projects**: Remove projects and associated files
- **User Navigation**: Jump between user management and their projects

### 📊 Enhanced Statistics
Updated `get_system_stats()` to include:
- `total_projects` - Total number of projects
- `completed_projects` - Number of fully processed projects

## Usage Examples

### Access All Projects
```python
projects, total = get_all_projects_admin(admin_user_id, page=1, per_page=20)
```

### View User's Projects
```python
user_projects = get_user_projects_admin(admin_user_id, target_user_id)
```

### Get Project Details
```python
project = get_project_by_id_admin(admin_user_id, project_id)
```

### Delete Project
```python
success, message = delete_project_admin(admin_user_id, project_id)
```

## Web Interface Navigation

### From Admin Dashboard
1. Click "Admin" button in navigation (red button with shield icon)
2. Navigate to "Project Management" tab
3. Use "View All Projects" button or browse from user management

### Direct URLs
- Main admin dashboard: `http://localhost:5000/admin`
- All projects: `http://localhost:5000/admin/projects`
- User projects: `http://localhost:5000/admin/users/<id>/projects`
- Project details: `http://localhost:5000/admin/projects/<id>`

## Technical Implementation

### Database Integration
- Leverages existing `projects` table structure
- Joins with `users` table for owner information
- Maintains data integrity and relationships

### Progress Calculation
Projects show completion percentage based on pipeline stages:
- Text Detection (16.67%)
- Shapes Detection (16.67%)
- UML Extraction (16.67%)
- PlantUML Generation (16.67%)
- Code Generation (16.67%)
- SOLID Analysis (16.67%)

### Export Functionality
Admin exports include:
- Original uploaded image
- UML data (JSON format)
- PlantUML code (.puml file)
- Generated source code
- Admin export report (Markdown)
- Compressed as ZIP file

### Pagination Support
- 20 projects per page by default
- Navigation controls (First, Previous, Next, Last)
- Page numbers with context

## Security Considerations

### Access Control
- Admin-only functions with user verification
- Prevents privilege escalation
- Session-based authentication required

### Activity Logging
- All admin actions are logged
- Includes user IDs, timestamps, and action details
- Audit trail for accountability

### Data Protection
- File cleanup on project deletion
- Graceful error handling
- Input validation and sanitization

## Testing

Run the test script to verify functionality:
```bash
python test_admin_projects.py
```

This will test:
- Admin authentication and access control
- Project retrieval and pagination
- Project details access
- Delete functionality
- Non-admin access denial

## Benefits for Administrators

1. **Complete Oversight**: View all user projects in one place
2. **User Support**: Help users with their projects
3. **System Monitoring**: Track system usage and project completion rates
4. **Data Management**: Export or remove projects as needed
5. **Quality Assurance**: Review generated code and analysis results
6. **Performance Insights**: Monitor processing success rates

The admin project management system provides administrators with comprehensive tools to oversee the entire CodeMorph platform, ensuring smooth operation and enabling proactive user support. 