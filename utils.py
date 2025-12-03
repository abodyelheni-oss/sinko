from functools import wraps
from flask import redirect, url_for, flash, request
from flask_login import current_user
from models import AuditLog, db
from datetime import datetime

def role_required(*roles):
    """Decorator to check user role"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Please log in to access this page.', 'warning')
                return redirect(url_for('auth.login'))
            
            if current_user.role not in roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('main.dashboard'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def log_action(action, entity_type=None, entity_id=None, description=None):
    """Log user actions for audit trail"""
    try:
        log = AuditLog(
            user_id=current_user.id if current_user.is_authenticated else None,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            description=description,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        print(f"Error logging action: {str(e)}")
        db.session.rollback()


def generate_order_number():
    """Generate unique order number"""
    from models import Order
    now = datetime.now()
    prefix = f"ORD{now.strftime('%Y%m%d')}"
    
    last_order = Order.query.filter(
        Order.order_number.like(f"{prefix}%")
    ).order_by(Order.id.desc()).first()
    
    if last_order:
        last_num = int(last_order.order_number[-4:])
        new_num = last_num + 1
    else:
        new_num = 1
    
    return f"{prefix}{new_num:04d}"


def generate_batch_number():
    """Generate unique batch number"""
    from models import ProductionSchedule
    now = datetime.now()
    prefix = f"BATCH{now.strftime('%Y%m%d')}"
    
    last_batch = ProductionSchedule.query.filter(
        ProductionSchedule.batch_number.like(f"{prefix}%")
    ).order_by(ProductionSchedule.id.desc()).first()
    
    if last_batch:
        last_num = int(last_batch.batch_number[-4:])
        new_num = last_num + 1
    else:
        new_num = 1
    
    return f"{prefix}{new_num:04d}"


def generate_employee_id():
    """Generate unique employee ID"""
    from models import Employee
    now = datetime.now()
    prefix = f"EMP{now.strftime('%Y')}"
    
    last_employee = Employee.query.filter(
        Employee.employee_id.like(f"{prefix}%")
    ).order_by(Employee.id.desc()).first()
    
    if last_employee:
        last_num = int(last_employee.employee_id[-4:])
        new_num = last_num + 1
    else:
        new_num = 1
    
    return f"{prefix}{new_num:04d}"


def calculate_order_totals(items_data):
    """Calculate order totals from items"""
    subtotal = sum(item['subtotal'] for item in items_data)
    return {
        'subtotal': round(subtotal, 2),
        'tax': 0.0,  # Implement tax calculation as needed
        'discount': 0.0,
        'shipping_cost': 0.0,
        'total': round(subtotal, 2)
    }
