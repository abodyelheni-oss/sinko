from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, User, AuditLog
from utils import role_required, log_action
from sqlalchemy import func

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/')
@login_required
@role_required('admin')
def index():
    """Admin dashboard"""
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    recent_logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(20).all()
    
    # User statistics by role
    user_stats = db.session.query(
        User.role,
        func.count(User.id)
    ).group_by(User.role).all()
    
    return render_template('admin/index.html',
                         total_users=total_users,
                         active_users=active_users,
                         recent_logs=recent_logs,
                         user_stats=user_stats)


@admin_bp.route('/users')
@login_required
@role_required('admin')
def users():
    """Manage users"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    
    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/users.html', users=users)


@admin_bp.route('/users/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_user(id):
    """Edit user"""
    user = User.query.get_or_404(id)
    
    if request.method == 'POST':
        user.username = request.form['username']
        user.email = request.form['email']
        user.role = request.form['role']
        user.is_active = 'is_active' in request.form
        user.language = request.form.get('language', 'en')
        
        # Update password if provided
        new_password = request.form.get('new_password')
        if new_password:
            user.set_password(new_password)
        
        try:
            db.session.commit()
            log_action('update', 'user', user.id, f'Admin updated user: {user.username}')
            flash(f'User "{user.username}" updated successfully!', 'success')
            return redirect(url_for('admin.users'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating user: {str(e)}', 'danger')
    
    roles = ['admin', 'manager', 'employee']
    languages = ['en', 'ar']
    
    return render_template('admin/edit_user.html', 
                         user=user,
                         roles=roles,
                         languages=languages)


@admin_bp.route('/users/<int:id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete_user(id):
    """Delete user"""
    if id == current_user.id:
        flash('You cannot delete your own account.', 'danger')
        return redirect(url_for('admin.users'))
    
    user = User.query.get_or_404(id)
    username = user.username
    
    try:
        db.session.delete(user)
        db.session.commit()
        log_action('delete', 'user', id, f'Admin deleted user: {username}')
        flash(f'User "{username}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting user: {str(e)}', 'danger')
    
    return redirect(url_for('admin.users'))


@admin_bp.route('/audit-logs')
@login_required
@role_required('admin')
def audit_logs():
    """View audit logs"""
    page = request.args.get('page', 1, type=int)
    per_page = 50
    action = request.args.get('action', '')
    entity_type = request.args.get('entity_type', '')
    
    query = AuditLog.query
    
    if action:
        query = query.filter_by(action=action)
    
    if entity_type:
        query = query.filter_by(entity_type=entity_type)
    
    logs = query.order_by(AuditLog.timestamp.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    actions = ['create', 'update', 'delete', 'login', 'logout']
    entity_types = ['user', 'product', 'raw_material', 'order', 'production_schedule', 'employee', 'supplier']
    
    return render_template('admin/audit_logs.html',
                         logs=logs,
                         actions=actions,
                         entity_types=entity_types,
                         selected_action=action,
                         selected_entity_type=entity_type)


@admin_bp.route('/system-info')
@login_required
@role_required('admin')
def system_info():
    """System information and settings"""
    import sys
    import platform
    from models import Product, RawMaterial, Order, ProductionSchedule, Employee
    
    system_data = {
        'python_version': sys.version,
        'platform': platform.platform(),
        'database_records': {
            'Products': Product.query.count(),
            'Raw Materials': RawMaterial.query.count(),
            'Orders': Order.query.count(),
            'Production Schedules': ProductionSchedule.query.count(),
            'Employees': Employee.query.count(),
            'Users': User.query.count()
        }
    }
    
    return render_template('admin/system_info.html', system_data=system_data)
