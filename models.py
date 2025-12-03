from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(UserMixin, db.Model):
    """User authentication and authorization"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='employee')  # admin, manager, employee
    is_active = db.Column(db.Boolean, default=True)
    language = db.Column(db.String(2), default='en')  # en, ar
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    employee = db.relationship('Employee', backref='user_account', uselist=False, cascade='all, delete-orphan')
    audit_logs = db.relationship('AuditLog', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def has_role(self, *roles):
        return self.role in roles
    
    def __repr__(self):
        return f'<User {self.username}>'


class Supplier(db.Model):
    """Suppliers for raw materials"""
    __tablename__ = 'suppliers'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    contact_person = db.Column(db.String(100))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    raw_materials = db.relationship('RawMaterial', backref='supplier', lazy='dynamic')
    
    def __repr__(self):
        return f'<Supplier {self.name}>'


class RawMaterial(db.Model):
    """Raw materials inventory"""
    __tablename__ = 'raw_materials'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    name_ar = db.Column(db.String(200))  # Arabic name
    category = db.Column(db.String(50), nullable=False)  # oils, surfactants, fragrances, water, packaging
    unit = db.Column(db.String(20), nullable=False)  # kg, liters, pieces
    quantity = db.Column(db.Float, default=0.0)
    minimum_stock = db.Column(db.Float, default=0.0)
    unit_price = db.Column(db.Float, default=0.0)
    supplier_id = db.Column(db.Integer, db.ForeignKey('suppliers.id'))
    barcode = db.Column(db.String(100), unique=True)
    location = db.Column(db.String(100))  # Storage location
    last_restock_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @property
    def is_low_stock(self):
        return self.quantity <= self.minimum_stock
    
    @property
    def stock_value(self):
        return self.quantity * self.unit_price
    
    def __repr__(self):
        return f'<RawMaterial {self.name}>'


class Product(db.Model):
    """Finished liquid soap products"""
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, index=True)
    name_ar = db.Column(db.String(200))
    sku = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.Text)
    variant = db.Column(db.String(100))  # Lavender, Lemon, Antibacterial, etc.
    size = db.Column(db.String(50))  # 250ml, 500ml, 1L, 5L
    quantity = db.Column(db.Integer, default=0)
    minimum_stock = db.Column(db.Integer, default=0)
    unit_price = db.Column(db.Float, nullable=False)
    production_cost = db.Column(db.Float, default=0.0)
    barcode = db.Column(db.String(100), unique=True)
    image_url = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    order_items = db.relationship('OrderItem', backref='product', lazy='dynamic')
    
    @property
    def is_low_stock(self):
        return self.quantity <= self.minimum_stock
    
    @property
    def stock_value(self):
        return self.quantity * self.unit_price
    
    @property
    def profit_margin(self):
        if self.production_cost > 0:
            return ((self.unit_price - self.production_cost) / self.unit_price) * 100
        return 0
    
    def __repr__(self):
        return f'<Product {self.name} - {self.sku}>'


class ProductionSchedule(db.Model):
    """Production batch scheduling"""
    __tablename__ = 'production_schedules'
    
    id = db.Column(db.Integer, primary_key=True)
    batch_number = db.Column(db.String(50), unique=True, nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='scheduled')  # scheduled, in_progress, quality_check, completed, cancelled
    priority = db.Column(db.String(20), default='normal')  # low, normal, high, urgent
    
    # Scheduling
    scheduled_date = db.Column(db.DateTime, nullable=False, index=True)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    estimated_duration = db.Column(db.Integer)  # minutes
    
    # Production details
    machine_id = db.Column(db.String(50))
    assigned_employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'))
    mixing_time = db.Column(db.Integer)  # minutes
    filling_time = db.Column(db.Integer)
    labeling_time = db.Column(db.Integer)
    quality_check_passed = db.Column(db.Boolean)
    
    # Cost tracking
    estimated_cost = db.Column(db.Float, default=0.0)
    actual_cost = db.Column(db.Float)
    yield_percentage = db.Column(db.Float)  # actual vs expected output
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    product = db.relationship('Product', backref='production_batches')
    assigned_employee = db.relationship('Employee', backref='assigned_productions')
    
    def __repr__(self):
        return f'<ProductionSchedule {self.batch_number}>'


class Order(db.Model):
    """Customer orders"""
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    customer_name = db.Column(db.String(200), nullable=False)
    customer_email = db.Column(db.String(120))
    customer_phone = db.Column(db.String(20))
    customer_address = db.Column(db.Text)
    
    # Order details
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, in_production, shipped, delivered, cancelled
    payment_status = db.Column(db.String(20), default='unpaid')  # unpaid, partial, paid
    payment_method = db.Column(db.String(50))  # cash, bank_transfer, credit_card
    
    # Financial
    subtotal = db.Column(db.Float, default=0.0)
    tax = db.Column(db.Float, default=0.0)
    discount = db.Column(db.Float, default=0.0)
    shipping_cost = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, default=0.0)
    paid_amount = db.Column(db.Float, default=0.0)
    
    # Dates
    order_date = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    delivery_date = db.Column(db.DateTime)
    shipped_date = db.Column(db.DateTime)
    
    notes = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    items = db.relationship('OrderItem', backref='order', lazy='dynamic', cascade='all, delete-orphan')
    creator = db.relationship('User', backref='created_orders')
    
    @property
    def balance_due(self):
        return self.total - self.paid_amount
    
    def __repr__(self):
        return f'<Order {self.order_number}>'


class OrderItem(db.Model):
    """Order line items"""
    __tablename__ = 'order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)
    discount = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, nullable=False)
    
    def __repr__(self):
        return f'<OrderItem {self.id}>'


class Employee(db.Model):
    """Employee information"""
    __tablename__ = 'employees'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True)
    employee_id = db.Column(db.String(50), unique=True, nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    first_name_ar = db.Column(db.String(100))
    last_name_ar = db.Column(db.String(100))
    
    # Contact
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.Text)
    
    # Employment
    department = db.Column(db.String(50))  # production, quality_control, logistics, administration
    position = db.Column(db.String(100))
    hire_date = db.Column(db.Date, nullable=False)
    employment_status = db.Column(db.String(20), default='active')  # active, on_leave, terminated
    
    # Payroll
    hourly_rate = db.Column(db.Float, default=0.0)
    salary = db.Column(db.Float, default=0.0)
    performance_rating = db.Column(db.Float)  # 1-5 scale
    
    # Documents
    id_number = db.Column(db.String(50))
    emergency_contact = db.Column(db.String(200))
    emergency_phone = db.Column(db.String(20))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    attendance_records = db.relationship('Attendance', backref='employee', lazy='dynamic', cascade='all, delete-orphan')
    
    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'
    
    @property
    def full_name_ar(self):
        if self.first_name_ar and self.last_name_ar:
            return f'{self.first_name_ar} {self.last_name_ar}'
        return self.full_name
    
    def __repr__(self):
        return f'<Employee {self.employee_id} - {self.full_name}>'


class Attendance(db.Model):
    """Employee attendance tracking"""
    __tablename__ = 'attendance'
    
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employees.id'), nullable=False)
    date = db.Column(db.Date, nullable=False, index=True)
    clock_in = db.Column(db.DateTime)
    clock_out = db.Column(db.DateTime)
    break_duration = db.Column(db.Integer, default=0)  # minutes
    status = db.Column(db.String(20), default='present')  # present, absent, late, half_day, leave
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    @property
    def total_hours(self):
        if self.clock_in and self.clock_out:
            delta = self.clock_out - self.clock_in
            total_minutes = (delta.total_seconds() / 60) - self.break_duration
            return round(total_minutes / 60, 2)
        return 0
    
    def __repr__(self):
        return f'<Attendance {self.employee_id} - {self.date}>'


class AuditLog(db.Model):
    """System audit trail"""
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(50), nullable=False)  # create, update, delete, login, logout
    entity_type = db.Column(db.String(50))  # user, product, order, etc.
    entity_id = db.Column(db.Integer)
    description = db.Column(db.Text)
    ip_address = db.Column(db.String(50))
    user_agent = db.Column(db.String(255))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def __repr__(self):
        return f'<AuditLog {self.action} - {self.timestamp}>'


class Report(db.Model):
    """Generated reports"""
    __tablename__ = 'reports'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    report_type = db.Column(db.String(50), nullable=False)  # production, inventory, sales, financial, employee
    period = db.Column(db.String(50))  # daily, weekly, monthly, custom
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    file_path = db.Column(db.String(255))
    file_format = db.Column(db.String(10))  # pdf, excel
    generated_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    generator = db.relationship('User', backref='generated_reports')
    
    def __repr__(self):
        return f'<Report {self.title}>'
