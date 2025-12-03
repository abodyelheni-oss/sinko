from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, RawMaterial, Product, Supplier
from utils import role_required, log_action
from sqlalchemy import or_

inventory_bp = Blueprint('inventory', __name__)

# ==================== RAW MATERIALS ====================

@inventory_bp.route('/raw-materials')
@login_required
def raw_materials():
    """List all raw materials"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    low_stock = request.args.get('low_stock', '')
    
    query = RawMaterial.query
    
    if search:
        query = query.filter(
            or_(
                RawMaterial.name.ilike(f'%{search}%'),
                RawMaterial.barcode.ilike(f'%{search}%')
            )
        )
    
    if category:
        query = query.filter_by(category=category)
    
    if low_stock:
        query = query.filter(RawMaterial.quantity <= RawMaterial.minimum_stock)
    
    materials = query.order_by(RawMaterial.name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    categories = ['oils', 'surfactants', 'fragrances', 'water', 'packaging', 'chemicals', 'other']
    
    return render_template('inventory/raw_materials.html', 
                         materials=materials, 
                         categories=categories,
                         search=search,
                         selected_category=category)


@inventory_bp.route('/raw-materials/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def add_raw_material():
    """Add new raw material"""
    if request.method == 'POST':
        material = RawMaterial(
            name=request.form['name'],
            name_ar=request.form.get('name_ar', ''),
            category=request.form['category'],
            unit=request.form['unit'],
            quantity=float(request.form.get('quantity', 0)),
            minimum_stock=float(request.form.get('minimum_stock', 0)),
            unit_price=float(request.form.get('unit_price', 0)),
            supplier_id=request.form.get('supplier_id') or None,
            barcode=request.form.get('barcode', ''),
            location=request.form.get('location', '')
        )
        
        try:
            db.session.add(material)
            db.session.commit()
            
            log_action('create', 'raw_material', material.id, f'Added raw material: {material.name}')
            flash(f'Raw material "{material.name}" added successfully!', 'success')
            return redirect(url_for('inventory.raw_materials'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding raw material: {str(e)}', 'danger')
    
    suppliers = Supplier.query.filter_by(is_active=True).order_by(Supplier.name).all()
    categories = ['oils', 'surfactants', 'fragrances', 'water', 'packaging', 'chemicals', 'other']
    units = ['kg', 'liters', 'pieces', 'grams', 'ml']
    
    return render_template('inventory/add_raw_material.html', 
                         suppliers=suppliers, 
                         categories=categories,
                         units=units)


@inventory_bp.route('/raw-materials/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def edit_raw_material(id):
    """Edit raw material"""
    material = RawMaterial.query.get_or_404(id)
    
    if request.method == 'POST':
        material.name = request.form['name']
        material.name_ar = request.form.get('name_ar', '')
        material.category = request.form['category']
        material.unit = request.form['unit']
        material.quantity = float(request.form.get('quantity', 0))
        material.minimum_stock = float(request.form.get('minimum_stock', 0))
        material.unit_price = float(request.form.get('unit_price', 0))
        material.supplier_id = request.form.get('supplier_id') or None
        material.barcode = request.form.get('barcode', '')
        material.location = request.form.get('location', '')
        
        try:
            db.session.commit()
            log_action('update', 'raw_material', material.id, f'Updated raw material: {material.name}')
            flash(f'Raw material "{material.name}" updated successfully!', 'success')
            return redirect(url_for('inventory.raw_materials'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating raw material: {str(e)}', 'danger')
    
    suppliers = Supplier.query.filter_by(is_active=True).order_by(Supplier.name).all()
    categories = ['oils', 'surfactants', 'fragrances', 'water', 'packaging', 'chemicals', 'other']
    units = ['kg', 'liters', 'pieces', 'grams', 'ml']
    
    return render_template('inventory/edit_raw_material.html', 
                         material=material, 
                         suppliers=suppliers,
                         categories=categories,
                         units=units)


@inventory_bp.route('/raw-materials/<int:id>/delete', methods=['POST'])
@login_required
@role_required('admin', 'manager')
def delete_raw_material(id):
    """Delete raw material"""
    material = RawMaterial.query.get_or_404(id)
    name = material.name
    
    try:
        db.session.delete(material)
        db.session.commit()
        log_action('delete', 'raw_material', id, f'Deleted raw material: {name}')
        flash(f'Raw material "{name}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting raw material: {str(e)}', 'danger')
    
    return redirect(url_for('inventory.raw_materials'))


# ==================== PRODUCTS ====================

@inventory_bp.route('/products')
@login_required
def products():
    """List all products"""
    page = request.args.get('page', 1, type=int)
    per_page = 20
    search = request.args.get('search', '')
    low_stock = request.args.get('low_stock', '')
    
    query = Product.query
    
    if search:
        query = query.filter(
            or_(
                Product.name.ilike(f'%{search}%'),
                Product.sku.ilike(f'%{search}%'),
                Product.barcode.ilike(f'%{search}%')
            )
        )
    
    if low_stock:
        query = query.filter(Product.quantity <= Product.minimum_stock)
    
    products = query.order_by(Product.name).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('inventory/products.html', 
                         products=products,
                         search=search)


@inventory_bp.route('/products/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def add_product():
    """Add new product"""
    if request.method == 'POST':
        product = Product(
            name=request.form['name'],
            name_ar=request.form.get('name_ar', ''),
            sku=request.form['sku'],
            description=request.form.get('description', ''),
            variant=request.form.get('variant', ''),
            size=request.form.get('size', ''),
            quantity=int(request.form.get('quantity', 0)),
            minimum_stock=int(request.form.get('minimum_stock', 0)),
            unit_price=float(request.form['unit_price']),
            production_cost=float(request.form.get('production_cost', 0)),
            barcode=request.form.get('barcode', '')
        )
        
        try:
            db.session.add(product)
            db.session.commit()
            
            log_action('create', 'product', product.id, f'Added product: {product.name}')
            flash(f'Product "{product.name}" added successfully!', 'success')
            return redirect(url_for('inventory.products'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding product: {str(e)}', 'danger')
    
    return render_template('inventory/add_product.html')


@inventory_bp.route('/products/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def edit_product(id):
    """Edit product"""
    product = Product.query.get_or_404(id)
    
    if request.method == 'POST':
        product.name = request.form['name']
        product.name_ar = request.form.get('name_ar', '')
        product.sku = request.form['sku']
        product.description = request.form.get('description', '')
        product.variant = request.form.get('variant', '')
        product.size = request.form.get('size', '')
        product.quantity = int(request.form.get('quantity', 0))
        product.minimum_stock = int(request.form.get('minimum_stock', 0))
        product.unit_price = float(request.form['unit_price'])
        product.production_cost = float(request.form.get('production_cost', 0))
        product.barcode = request.form.get('barcode', '')
        product.is_active = 'is_active' in request.form
        
        try:
            db.session.commit()
            log_action('update', 'product', product.id, f'Updated product: {product.name}')
            flash(f'Product "{product.name}" updated successfully!', 'success')
            return redirect(url_for('inventory.products'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating product: {str(e)}', 'danger')
    
    return render_template('inventory/edit_product.html', product=product)


@inventory_bp.route('/products/<int:id>/delete', methods=['POST'])
@login_required
@role_required('admin', 'manager')
def delete_product(id):
    """Delete product"""
    product = Product.query.get_or_404(id)
    name = product.name
    
    try:
        db.session.delete(product)
        db.session.commit()
        log_action('delete', 'product', id, f'Deleted product: {name}')
        flash(f'Product "{name}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting product: {str(e)}', 'danger')
    
    return redirect(url_for('inventory.products'))


# ==================== SUPPLIERS ====================

@inventory_bp.route('/suppliers')
@login_required
def suppliers():
    """List all suppliers"""
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return render_template('inventory/suppliers.html', suppliers=suppliers)


@inventory_bp.route('/suppliers/add', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def add_supplier():
    """Add new supplier"""
    if request.method == 'POST':
        supplier = Supplier(
            name=request.form['name'],
            contact_person=request.form.get('contact_person', ''),
            email=request.form.get('email', ''),
            phone=request.form.get('phone', ''),
            address=request.form.get('address', '')
        )
        
        try:
            db.session.add(supplier)
            db.session.commit()
            
            log_action('create', 'supplier', supplier.id, f'Added supplier: {supplier.name}')
            flash(f'Supplier "{supplier.name}" added successfully!', 'success')
            return redirect(url_for('inventory.suppliers'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding supplier: {str(e)}', 'danger')
    
    return render_template('inventory/add_supplier.html')


@inventory_bp.route('/suppliers/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def edit_supplier(id):
    """Edit supplier"""
    supplier = Supplier.query.get_or_404(id)
    
    if request.method == 'POST':
        supplier.name = request.form['name']
        supplier.contact_person = request.form.get('contact_person', '')
        supplier.email = request.form.get('email', '')
        supplier.phone = request.form.get('phone', '')
        supplier.address = request.form.get('address', '')
        supplier.is_active = 'is_active' in request.form
        
        try:
            db.session.commit()
            log_action('update', 'supplier', supplier.id, f'Updated supplier: {supplier.name}')
            flash(f'Supplier "{supplier.name}" updated successfully!', 'success')
            return redirect(url_for('inventory.suppliers'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error updating supplier: {str(e)}', 'danger')
    
    return render_template('inventory/edit_supplier.html', supplier=supplier)
