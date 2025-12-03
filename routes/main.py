from curses import flash
from urllib import request
from flask import Blueprint, redirect, render_template, jsonify # type: ignore
from flask_login import login_required, current_user
from flask_login.utils import url_for # type: ignore
from models import db, Product, RawMaterial, Order, ProductionSchedule, Employee, Attendance # type: ignore
from sqlalchemy import func, and_ # type: ignore
from datetime import datetime, timedelta

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """Landing page"""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')


@main_bp.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard with metrics"""
    # Calculate today's date range
    today = datetime.now().date()
    
    # Production metrics
    today_production = ProductionSchedule.query.filter(
        func.date(ProductionSchedule.scheduled_date) == today
    ).count()
    
    in_progress_production = ProductionSchedule.query.filter_by(
        status='in_progress'
    ).count()
    
    completed_today = ProductionSchedule.query.filter(
        and_(
            func.date(ProductionSchedule.end_time) == today,
            ProductionSchedule.status == 'completed'
        )
    ).count()
    
    # Inventory metrics
    total_products = Product.query.count()
    low_stock_products = Product.query.filter(
        Product.quantity <= Product.minimum_stock
    ).count()
    
    total_raw_materials = RawMaterial.query.count()
    low_stock_materials = RawMaterial.query.filter(
        RawMaterial.quantity <= RawMaterial.minimum_stock
    ).count()
    
    # Order metrics
    pending_orders = Order.query.filter_by(status='pending').count()
    today_orders = Order.query.filter(
        func.date(Order.order_date) == today
    ).count()
    
    # Financial metrics
    total_revenue = db.session.query(func.sum(Order.total)).filter(
        Order.payment_status == 'paid'
    ).scalar() or 0
    
    pending_revenue = db.session.query(func.sum(Order.balance_due)).filter(
        Order.status.in_(['pending', 'confirmed', 'in_production'])
    ).scalar() or 0
    
    # Employee metrics
    total_employees = Employee.query.filter_by(employment_status='active').count()
    present_today = Attendance.query.filter(
        and_(
            Attendance.date == today,
            Attendance.status == 'present'
        )
    ).count()
    
    # Recent orders (last 5)
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    
    # Low stock alerts
    low_stock_alerts = Product.query.filter(
        Product.quantity <= Product.minimum_stock
    ).limit(5).all()
    
    # Upcoming production
    upcoming_production = ProductionSchedule.query.filter(
        ProductionSchedule.status.in_(['scheduled', 'in_progress'])
    ).order_by(ProductionSchedule.scheduled_date).limit(5).all()
    
    # Production trend data (last 7 days)
    seven_days_ago = today - timedelta(days=6)
    production_trend = []
    for i in range(7):
        date = seven_days_ago + timedelta(days=i)
        count = ProductionSchedule.query.filter(
            and_(
                func.date(ProductionSchedule.scheduled_date) == date,
                ProductionSchedule.status == 'completed'
            )
        ).count()
        production_trend.append({
            'date': date.strftime('%Y-%m-%d'),
            'count': count
        })
    
    # Order trend data (last 7 days)
    order_trend = []
    for i in range(7):
        date = seven_days_ago + timedelta(days=i)
        total = db.session.query(func.sum(Order.total)).filter(
            func.date(Order.order_date) == date
        ).scalar() or 0
        order_trend.append({
            'date': date.strftime('%Y-%m-%d'),
            'total': float(total)
        })
    
    return render_template('dashboard.html',
                         today_production=today_production,
                         in_progress_production=in_progress_production,
                         completed_today=completed_today,
                         total_products=total_products,
                         low_stock_products=low_stock_products,
                         total_raw_materials=total_raw_materials,
                         low_stock_materials=low_stock_materials,
                         pending_orders=pending_orders,
                         today_orders=today_orders,
                         total_revenue=total_revenue,
                         pending_revenue=pending_revenue,
                         total_employees=total_employees,
                         present_today=present_today,
                         recent_orders=recent_orders,
                         low_stock_alerts=low_stock_alerts,
                         upcoming_production=upcoming_production,
                         production_trend=production_trend,
                         order_trend=order_trend)


@main_bp.route('/about')
def about():
    """About page - factory information"""
    return render_template('about.html')


@main_bp.route('/contact', methods=['GET', 'POST'])
def contact():
    """Contact form for suppliers and customers"""
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')
        
        # In production, send email or store in database
        flash('Thank you for contacting us. We will get back to you soon!', 'success')
        return redirect(url_for('main.contact')) # type: ignore
    
    return render_template('contact.html')


@main_bp.route('/api/dashboard-stats')
@login_required
def dashboard_stats():
    """API endpoint for dashboard statistics (for dynamic updates)"""
    today = datetime.now().date()
    
    stats = {
        'production': {
            'today': ProductionSchedule.query.filter(
                func.date(ProductionSchedule.scheduled_date) == today
            ).count(),
            'in_progress': ProductionSchedule.query.filter_by(status='in_progress').count(),
            'completed': ProductionSchedule.query.filter_by(status='completed').count()
        },
        'inventory': {
            'products': Product.query.count(),
            'low_stock_products': Product.query.filter(
                Product.quantity <= Product.minimum_stock
            ).count(),
            'materials': RawMaterial.query.count(),
            'low_stock_materials': RawMaterial.query.filter(
                RawMaterial.quantity <= RawMaterial.minimum_stock
            ).count()
        },
        'orders': {
            'pending': Order.query.filter_by(status='pending').count(),
            'today': Order.query.filter(func.date(Order.order_date) == today).count(),
            'total': Order.query.count()
        }
    }
    
    return jsonify(stats)
