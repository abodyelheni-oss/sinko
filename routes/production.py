from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, ProductionSchedule, Product, Employee
from utils import role_required, log_action, generate_batch_number
from datetime import datetime, timedelta

production_bp = Blueprint('production', __name__)

@production_bp.route('/')
@login_required
def index():
    """Production schedule calendar view"""
    return render_template('production/index.html')


@production_bp.route('/schedule')
@login_required
def schedule():
    """List production schedules"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status = request.args.get('status', '')
    
    query = ProductionSchedule.query
    
    if status:
        query = query.filter_by(status=status)
    
    schedules = query.order_by(ProductionSchedule.scheduled_date.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['scheduled', 'in_progress', 'quality_check', 'completed', 'cancelled']
    
    return render_template('production/schedule.html', 
                         schedules=schedules,
                         statuses=statuses,
                         selected_status=status)


@production_bp.route('/schedule/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def add_schedule():
    """Add new production schedule"""
    if request.method == 'POST':
        schedule = ProductionSchedule(
            batch_number=generate_batch_number(),
            product_id=request.form['product_id'],
            quantity=int(request.form['quantity']),
            scheduled_date=datetime.strptime(request.form['scheduled_date'], '%Y-%m-%d'),
            priority=request.form.get('priority', 'normal'),
            estimated_duration=int(request.form.get('estimated_duration', 0)),
            machine_id=request.form.get('machine_id', ''),
            assigned_employee_id=request.form.get('assigned_employee_id') or None,
            mixing_time=int(request.form.get('mixing_time', 0)),
            filling_time=int(request.form.get('filling_time', 0)),
            labeling_time=int(request.form.get('labeling_time', 0)),
            estimated_cost=float(request.form.get('estimated_cost', 0)),
            notes=request.form.get('notes', '')
        )
        
        try:
            db.session.add(schedule)
            db.session.commit()
            
            log_action('create', 'production_schedule', schedule.id, 
                      f'Scheduled production batch: {schedule.batch_number}')
            flash(f'Production batch "{schedule.batch_number}" scheduled successfully!', 'success')
            return redirect(url_for('production.schedule'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error scheduling production: {str(e)}', 'danger')
    
    products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
    employees = Employee.query.filter_by(employment_status='active').order_by(Employee.first_name).all()
    
    return render_template('production/add_schedule.html', 
                         products=products,
                         employees=employees)


@production_bp.route('/schedule/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def edit_schedule(id):
    """Edit production schedule"""
    schedule = ProductionSchedule.query.get_or_404(id)
    
    if request.method == 'POST':
        schedule.product_id = request.form['product_id']
        schedule.quantity = int(request.form['quantity'])
        schedule.scheduled_date = datetime.strptime(request.form['scheduled_date'], '%Y-%m-%d')
        schedule.status = request.form.get('status', 'scheduled')
        schedule.priority = request.form.get('priority', 'normal')
        schedule.estimated_duration = int(request.form.get('estimated_duration', 0))
        schedule.machine_id = request.form.get('machine_id', '')
        schedule.assigned_employee_id = request.form.get('assigned_employee_id') or None
        schedule.mixing_time = int(request.form.get('mixing_time', 0))
        schedule.filling_time = int(request.form.get('filling_time', 0))
        schedule.labeling_time = int(request.form.get('labeling_time', 0))
        schedule.estimated_cost = float(request.form.get('estimated_cost', 0))
        schedule.actual_cost = float(request.form.get('actual_cost', 0)) if request.form.get('actual_cost') else None
        schedule.yield_percentage = float(request.form.get('yield_percentage', 0)) if request.form.get('yield_percentage') else None
        schedule.quality_check_passed = 'quality_check_passed' in request.form
        schedule.notes = request.form.get('notes', '')
        
        # Update timestamps based on status
        if schedule.status == 'in_progress' and not schedule.start_time:
            schedule.start_time = datetime.utcnow()
        elif schedule.status == 'completed' and not schedule.end_time:
            schedule.end_time = datetime.utcnow()
            # Update product quantity
            if schedule.yield_percentage and schedule.yield_percentage > 0:
                actual_quantity = int(schedule.quantity * (schedule.yield_percentage / 100))
                product = Product.query.get(schedule.product_id)
                if product:
                    product.quantity += actual_quantity
        
        try:
            db.session.commit()
            log_action('update', 'production_schedule', schedule.id, 
                      f'Updated production batch: {schedule.batch_number}')
            flash(f'Production batch "{schedule.batch_number}" updated successfully!', 'success')
            return redirect(url_for('production.schedule'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating production schedule: {str(e)}', 'danger')
    
    products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
    employees = Employee.query.filter_by(employment_status='active').order_by(Employee.first_name).all()
    
    return render_template('production/edit_schedule.html', 
                         schedule=schedule,
                         products=products,
                         employees=employees)


@production_bp.route('/schedule/<int:id>/delete', methods=['POST'])
@login_required
@role_required('admin', 'manager')
def delete_schedule(id):
    """Delete production schedule"""
    schedule = ProductionSchedule.query.get_or_404(id)
    batch_number = schedule.batch_number
    
    try:
        db.session.delete(schedule)
        db.session.commit()
        log_action('delete', 'production_schedule', id, f'Deleted production batch: {batch_number}')
        flash(f'Production batch "{batch_number}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting production schedule: {str(e)}', 'danger')
    
    return redirect(url_for('production.schedule'))


@production_bp.route('/api/calendar-events')
@login_required
def calendar_events():
    """API endpoint for FullCalendar"""
    start = request.args.get('start')
    end = request.args.get('end')
    
    query = ProductionSchedule.query
    
    if start:
        query = query.filter(ProductionSchedule.scheduled_date >= datetime.fromisoformat(start.replace('Z', '')))
    if end:
        query = query.filter(ProductionSchedule.scheduled_date <= datetime.fromisoformat(end.replace('Z', '')))
    
    schedules = query.all()
    
    events = []
    for schedule in schedules:
        color_map = {
            'scheduled': '#6c757d',
            'in_progress': '#ffc107',
            'quality_check': '#17a2b8',
            'completed': '#28a745',
            'cancelled': '#dc3545'
        }
        
        events.append({
            'id': schedule.id,
            'title': f'{schedule.product.name} ({schedule.quantity} units)',
            'start': schedule.scheduled_date.isoformat(),
            'backgroundColor': color_map.get(schedule.status, '#6c757d'),
            'borderColor': color_map.get(schedule.status, '#6c757d'),
            'extendedProps': {
                'batch_number': schedule.batch_number,
                'status': schedule.status,
                'priority': schedule.priority
            }
        })
    
    return jsonify(events)
