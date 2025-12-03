from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user
from models import db, Order, OrderItem, Product
from utils import role_required, log_action, generate_order_number
from datetime import datetime
from io import BytesIO
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT

orders_bp = Blueprint('orders', __name__)

@orders_bp.route('/')
@login_required
def index():
    """List all orders"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    status = request.args.get('status', '')
    search = request.args.get('search', '')
    
    query = Order.query
    
    if status:
        query = query.filter_by(status=status)
    
    if search:
        query = query.filter(
            (Order.order_number.ilike(f'%{search}%')) |
            (Order.customer_name.ilike(f'%{search}%'))
        )
    
    orders = query.order_by(Order.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    statuses = ['pending', 'confirmed', 'in_production', 'shipped', 'delivered', 'cancelled']
    
    return render_template('orders/index.html', 
                         orders=orders,
                         statuses=statuses,
                         selected_status=status,
                         search=search)


@orders_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def add_order():
    """Add new order"""
    if request.method == 'POST':
        order = Order(
            order_number=generate_order_number(),
            customer_name=request.form['customer_name'],
            customer_email=request.form.get('customer_email', ''),
            customer_phone=request.form.get('customer_phone', ''),
            customer_address=request.form.get('customer_address', ''),
            payment_method=request.form.get('payment_method', ''),
            delivery_date=datetime.strptime(request.form['delivery_date'], '%Y-%m-%d') if request.form.get('delivery_date') else None,
            notes=request.form.get('notes', ''),
            created_by=current_user.id
        )
        
        # Process order items
        product_ids = request.form.getlist('product_id[]')
        quantities = request.form.getlist('quantity[]')
        
        if not product_ids or not quantities:
            flash('Please add at least one product to the order.', 'danger')
            products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
            return render_template('orders/add_order.html', products=products)
        
        order_total = 0
        items = []
        
        for product_id, quantity in zip(product_ids, quantities):
            if product_id and quantity:
                product = Product.query.get(int(product_id))
                if product:
                    qty = int(quantity)
                    subtotal = product.unit_price * qty
                    
                    item = OrderItem(
                        product_id=product.id,
                        quantity=qty,
                        unit_price=product.unit_price,
                        subtotal=subtotal,
                        total=subtotal
                    )
                    items.append(item)
                    order_total += subtotal
        
        if not items:
            flash('Please add valid products to the order.', 'danger')
            products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
            return render_template('orders/add_order.html', products=products)
        
        order.subtotal = order_total
        order.total = order_total
        order.items = items
        
        try:
            db.session.add(order)
            db.session.commit()
            
            log_action('create', 'order', order.id, f'Created order: {order.order_number}')
            flash(f'Order "{order.order_number}" created successfully!', 'success')
            return redirect(url_for('orders.view_order', id=order.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error creating order: {str(e)}', 'danger')
    
    products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
    return render_template('orders/add_order.html', products=products)


@orders_bp.route('/<int:id>')
@login_required
def view_order(id):
    """View order details"""
    order = Order.query.get_or_404(id)
    return render_template('orders/view_order.html', order=order)


@orders_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def edit_order(id):
    """Edit order"""
    order = Order.query.get_or_404(id)
    
    if request.method == 'POST':
        order.customer_name = request.form['customer_name']
        order.customer_email = request.form.get('customer_email', '')
        order.customer_phone = request.form.get('customer_phone', '')
        order.customer_address = request.form.get('customer_address', '')
        order.status = request.form.get('status', 'pending')
        order.payment_status = request.form.get('payment_status', 'unpaid')
        order.payment_method = request.form.get('payment_method', '')
        order.delivery_date = datetime.strptime(request.form['delivery_date'], '%Y-%m-%d') if request.form.get('delivery_date') else None
        order.notes = request.form.get('notes', '')
        
        # Update paid amount
        if request.form.get('paid_amount'):
            order.paid_amount = float(request.form['paid_amount'])
            if order.paid_amount >= order.total:
                order.payment_status = 'paid'
            elif order.paid_amount > 0:
                order.payment_status = 'partial'
        
        # Update shipped date if status is shipped
        if order.status == 'shipped' and not order.shipped_date:
            order.shipped_date = datetime.utcnow()
        
        try:
            db.session.commit()
            log_action('update', 'order', order.id, f'Updated order: {order.order_number}')
            flash(f'Order "{order.order_number}" updated successfully!', 'success')
            return redirect(url_for('orders.view_order', id=order.id))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating order: {str(e)}', 'danger')
    
    return render_template('orders/edit_order.html', order=order)


@orders_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete_order(id):
    """Delete order"""
    order = Order.query.get_or_404(id)
    order_number = order.order_number
    
    try:
        db.session.delete(order)
        db.session.commit()
        log_action('delete', 'order', id, f'Deleted order: {order_number}')
        flash(f'Order "{order_number}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting order: {str(e)}', 'danger')
    
    return redirect(url_for('orders.index'))


@orders_bp.route('/<int:id>/invoice')
@login_required
def generate_invoice(id):
    """Generate PDF invoice"""
    order = Order.query.get_or_404(id)
    
    # Create PDF in memory
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
    
    # Container for PDF elements
    elements = []
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        textColor=colors.HexColor('#1e3a8a'),
        spaceAfter=30,
        alignment=TA_CENTER
    )
    
    # Title
    elements.append(Paragraph('LIQUID SOAP FACTORY', title_style))
    elements.append(Paragraph('INVOICE', styles['Heading2']))
    elements.append(Spacer(1, 12))
    
    # Order details
    order_info = [
        ['Invoice Number:', order.order_number],
        ['Date:', order.order_date.strftime('%Y-%m-%d')],
        ['Status:', order.status.upper()],
        ['Payment Status:', order.payment_status.upper()]
    ]
    
    order_table = Table(order_info, colWidths=[2*inch, 3*inch])
    order_table.setStyle(TableStyle([
        ('FONT', (0, 0), (-1, -1), 'Helvetica', 10),
        ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(order_table)
    elements.append(Spacer(1, 24))
    
    # Customer details
    elements.append(Paragraph('Bill To:', styles['Heading3']))
    elements.append(Paragraph(order.customer_name, styles['Normal']))
    if order.customer_address:
        elements.append(Paragraph(order.customer_address, styles['Normal']))
    if order.customer_email:
        elements.append(Paragraph(f'Email: {order.customer_email}', styles['Normal']))
    if order.customer_phone:
        elements.append(Paragraph(f'Phone: {order.customer_phone}', styles['Normal']))
    elements.append(Spacer(1, 24))
    
    # Items table
    items_data = [['Product', 'Quantity', 'Unit Price', 'Total']]
    for item in order.items:
        items_data.append([
            item.product.name,
            str(item.quantity),
            f'${item.unit_price:.2f}',
            f'${item.total:.2f}'
        ])
    
    items_table = Table(items_data, colWidths=[3*inch, 1*inch, 1.5*inch, 1.5*inch])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e3a8a')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f3f4f6')])
    ]))
    elements.append(items_table)
    elements.append(Spacer(1, 24))
    
    # Totals
    totals_data = [
        ['Subtotal:', f'${order.subtotal:.2f}'],
        ['Tax:', f'${order.tax:.2f}'],
        ['Shipping:', f'${order.shipping_cost:.2f}'],
        ['Total:', f'${order.total:.2f}'],
        ['Paid:', f'${order.paid_amount:.2f}'],
        ['Balance Due:', f'${order.balance_due:.2f}']
    ]
    
    totals_table = Table(totals_data, colWidths=[4.5*inch, 2*inch])
    totals_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONT', (0, 0), (0, -1), 'Helvetica', 10),
        ('FONT', (1, 0), (1, -1), 'Helvetica-Bold', 10),
        ('FONT', (0, -1), (-1, -1), 'Helvetica-Bold', 12),
        ('LINEABOVE', (0, -1), (-1, -1), 2, colors.black),
        ('PADDING', (0, 0), (-1, -1), 6),
    ]))
    elements.append(totals_table)
    
    # Build PDF
    doc.build(elements)
    buffer.seek(0)
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f'invoice_{order.order_number}.pdf',
        mimetype='application/pdf'
    )
