from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Employee, Attendance, User
from utils import role_required, log_action, generate_employee_id
from datetime import datetime, date

employees_bp = Blueprint('employees', __name__)

@employees_bp.route('/')
@login_required
@role_required('admin', 'manager')
def index():
    """List all employees"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status = request.args.get('status', '')
    department = request.args.get('department', '')
    
    query = Employee.query
    
    if status:
        query = query.filter_by(employment_status=status)
    
    if department:
        query = query.filter_by(department=department)
    
    employees = query.order_by(Employee.first_name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    departments = ['production', 'quality_control', 'logistics', 'administration']
    statuses = ['active', 'on_leave', 'terminated']
    
    return render_template('employees/index.html', 
                         employees=employees,
                         departments=departments,
                         statuses=statuses,
                         selected_department=department,
                         selected_status=status)


@employees_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def add_employee():
    """Add new employee"""
    if request.method == 'POST':
        employee = Employee(
            employee_id=generate_employee_id(),
            first_name=request.form['first_name'],
            last_name=request.form['last_name'],
            first_name_ar=request.form.get('first_name_ar', ''),
            last_name_ar=request.form.get('last_name_ar', ''),
            phone=request.form.get('phone', ''),
            email=request.form.get('email', ''),
            address=request.form.get('address', ''),
            department=request.form['department'],
            position=request.form['position'],
            hire_date=datetime.strptime(request.form['hire_date'], '%Y-%m-%d').date(),
            hourly_rate=float(request.form.get('hourly_rate', 0)),
            salary=float(request.form.get('salary', 0)),
            id_number=request.form.get('id_number', ''),
            emergency_contact=request.form.get('emergency_contact', ''),
            emergency_phone=request.form.get('emergency_phone', '')
        )
        
        # Create user account if requested
        if 'create_user_account' in request.form:
            username = request.form.get('username')
            user_email = request.form.get('user_email')
            user_password = request.form.get('user_password')
            user_role = request.form.get('user_role', 'employee')
            
            if username and user_email and user_password:
                user = User(
                    username=username,
                    email=user_email,
                    role=user_role,
                    language='en'
                )
                user.set_password(user_password)
                
                try:
                    db.session.add(user)
                    db.session.flush()
                    employee.user_id = user.id
                except Exception as e:
                    db.session.rollback()
                    flash(f'Error creating user account: {str(e)}', 'danger')
                    return redirect(url_for('employees.add_employee'))
        
        try:
            db.session.add(employee)
            db.session.commit()
            
            log_action('create', 'employee', employee.id, f'Added employee: {employee.full_name}')
            flash(f'Employee "{employee.full_name}" added successfully!', 'success')
            return redirect(url_for('employees.index'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding employee: {str(e)}', 'danger')
    
    departments = ['production', 'quality_control', 'logistics', 'administration']
    roles = ['employee', 'manager', 'admin']
    
    return render_template('employees/add_employee.html', 
                         departments=departments,
                         roles=roles)


@employees_bp.route('/<int:id>')
@login_required
@role_required('admin', 'manager')
def view_employee(id):
    """View employee details"""
    employee = Employee.query.get_or_404(id)
    
    # Get recent attendance
    recent_attendance = Attendance.query.filter_by(
        employee_id=employee.id
    ).order_by(Attendance.date.desc()).limit(10).all()
    
    return render_template('employees/view_employee.html', 
                         employee=employee,
                         recent_attendance=recent_attendance)


@employees_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def edit_employee(id):
    """Edit employee"""
    employee = Employee.query.get_or_404(id)
    
    if request.method == 'POST':
        employee.first_name = request.form['first_name']
        employee.last_name = request.form['last_name']
        employee.first_name_ar = request.form.get('first_name_ar', '')
        employee.last_name_ar = request.form.get('last_name_ar', '')
        employee.phone = request.form.get('phone', '')
        employee.email = request.form.get('email', '')
        employee.address = request.form.get('address', '')
        employee.department = request.form['department']
        employee.position = request.form['position']
        employee.employment_status = request.form.get('employment_status', 'active')
        employee.hourly_rate = float(request.form.get('hourly_rate', 0))
        employee.salary = float(request.form.get('salary', 0))
        employee.performance_rating = float(request.form.get('performance_rating', 0)) if request.form.get('performance_rating') else None
        employee.id_number = request.form.get('id_number', '')
        employee.emergency_contact = request.form.get('emergency_contact', '')
        employee.emergency_phone = request.form.get('emergency_phone', '')
        
        try:
            db.session.commit()
            log_action('update', 'employee', employee.id, f'Updated employee: {employee.full_name}')
            flash(f'Employee "{employee.full_name}" updated successfully!', 'success')
            return redirect(url_for('employees.view_employee', id=employee.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating employee: {str(e)}', 'danger')
    
    departments = ['production', 'quality_control', 'logistics', 'administration']
    statuses = ['active', 'on_leave', 'terminated']
    
    return render_template('employees/edit_employee.html', 
                         employee=employee,
                         departments=departments,
                         statuses=statuses)


@employees_bp.route('/attendance')
@login_required
def attendance():
    """Attendance tracking"""
    today = date.today()
    page = request.args.get('page', 1, type=int)
    per_page = 20
    selected_date = request.args.get('date', today.isoformat())
    
    try:
        filter_date = datetime.strptime(selected_date, '%Y-%m-%d').date()
    except:
        filter_date = today
    
    attendance_records = Attendance.query.filter_by(date=filter_date).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('employees/attendance.html', 
                         attendance_records=attendance_records,
                         selected_date=selected_date,
                         today=today)


@employees_bp.route('/attendance/clock-in', methods=['POST'])
@login_required
def clock_in():
    """Clock in for work"""
    if not current_user.employee:
        flash('No employee record found for your account.', 'danger')
        return redirect(url_for('main.dashboard'))
    
    today = date.today()
    existing = Attendance.query.filter_by(
        employee_id=current_user.employee.id,
        date=today
    ).first()
    
    if existing and existing.clock_in:
        flash('You have already clocked in today.', 'warning')
        return redirect(url_for('employees.attendance'))
    
    if existing:
        existing.clock_in = datetime.now()
        existing.status = 'present'
    else:
        attendance = Attendance(
            employee_id=current_user.employee.id,
            date=today,
            clock_in=datetime.now(),
            status='present'
        )
        db.session.add(attendance)
    
    try:
        db.session.commit()
        flash('Clocked in successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error clocking in: {str(e)}', 'danger')
    
    return redirect(url_for('employees.attendance'))


@employees_bp.route('/attendance/clock-out', methods=['POST'])
@login_required
def clock_out():
    """Clock out from work"""
    if not current_user.employee:
        flash('No employee record found for your account.', 'danger')
        return redirect(url_for('main.dashboard'))
    
    today = date.today()
    attendance = Attendance.query.filter_by(
        employee_id=current_user.employee.id,
        date=today
    ).first()
    
    if not attendance or not attendance.clock_in:
        flash('You must clock in first.', 'warning')
        return redirect(url_for('employees.attendance'))
    
    if attendance.clock_out:
        flash('You have already clocked out today.', 'warning')
        return redirect(url_for('employees.attendance'))
    
    attendance.clock_out = datetime.now()
    
    try:
        db.session.commit()
        flash(f'Clocked out successfully! Total hours: {attendance.total_hours}', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error clocking out: {str(e)}', 'danger')
    
    return redirect(url_for('employees.attendance'))
