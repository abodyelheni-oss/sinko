from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file
from flask_login import login_required
from models import db, Report, Product, RawMaterial, Order, ProductionSchedule, Employee, Attendance
from utils import role_required, log_action
from datetime import datetime, timedelta
from sqlalchemy import func, and_
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from io import BytesIO

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/')
@login_required
@role_required('admin', 'manager')
def index():
    """Reports dashboard"""
    reports = Report.query.order_by(Report.generated_at.desc()).limit(20).all()
    return render_template('reports/index.html', reports=reports)


@reports_bp.route('/generate', methods=['GET', 'POST'])
@login_required
@role_required('admin', 'manager')
def generate_report():
    """Generate custom report"""
    if request.method == 'POST':
        report_type = request.form['report_type']
        start_date = datetime.strptime(request.form['start_date'], '%Y-%m-%d').date()
        end_date = datetime.strptime(request.form['end_date'], '%Y-%m-%d').date()
        file_format = request.form.get('file_format', 'excel')
        
        # Generate report based on type
        if report_type == 'inventory':
            return generate_inventory_report(start_date, end_date, file_format)
        elif report_type == 'production':
            return generate_production_report(start_date, end_date, file_format)
        elif report_type == 'sales':
            return generate_sales_report(start_date, end_date, file_format)
        elif report_type == 'employee':
            return generate_employee_report(start_date, end_date, file_format)
        else:
            flash('Invalid report type.', 'danger')
    
    return render_template('reports/generate_report.html')


def generate_inventory_report(start_date, end_date, file_format='excel'):
    """Generate inventory report"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Inventory Report'
    
    # Header styling
    header_fill = PatternFill(start_color='1e3a8a', end_color='1e3a8a', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    
    # Products section
    ws['A1'] = 'FINISHED PRODUCTS INVENTORY REPORT'
    ws['A1'].font = Font(size=14, bold=True)
    ws.merge_cells('A1:F1')
    
    ws['A2'] = f'Period: {start_date} to {end_date}'
    ws.merge_cells('A2:F2')
    
    # Products table
    products_headers = ['SKU', 'Product Name', 'Quantity', 'Unit Price', 'Stock Value', 'Status']
    ws.append([])
    ws.append(products_headers)
    
    header_row = ws.max_row
    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
    
    products = Product.query.order_by(Product.name).all()
    total_value = 0
    
    for product in products:
        status = 'Low Stock' if product.is_low_stock else 'OK'
        stock_value = product.stock_value
        total_value += stock_value
        
        ws.append([
            product.sku,
            product.name,
            product.quantity,
            f'${product.unit_price:.2f}',
            f'${stock_value:.2f}',
            status
        ])
    
    ws.append([])
    ws.append(['', '', '', 'TOTAL VALUE:', f'${total_value:.2f}', ''])
    
    # Raw Materials section
    ws.append([])
    ws.append(['RAW MATERIALS INVENTORY'])
    ws[ws.max_row][0].font = Font(size=12, bold=True)
    
    materials_headers = ['Name', 'Category', 'Quantity', 'Unit', 'Unit Price', 'Stock Value', 'Status']
    ws.append(materials_headers)
    
    header_row = ws.max_row
    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
    
    materials = RawMaterial.query.order_by(RawMaterial.name).all()
    materials_total_value = 0
    
    for material in materials:
        status = 'Low Stock' if material.is_low_stock else 'OK'
        stock_value = material.stock_value
        materials_total_value += stock_value
        
        ws.append([
            material.name,
            material.category,
            material.quantity,
            material.unit,
            f'${material.unit_price:.2f}',
            f'${stock_value:.2f}',
            status
        ])
    
    ws.append([])
    ws.append(['', '', '', '', 'TOTAL VALUE:', f'${materials_total_value:.2f}', ''])
    
    # Column widths
    ws.column_dimensions['A'].width = 15
    ws.column_dimensions['B'].width = 30
    ws.column_dimensions['C'].width = 12
    ws.column_dimensions['D'].width = 15
    ws.column_dimensions['E'].width = 15
    ws.column_dimensions['F'].width = 12
    
    # Save to memory
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    filename = f'inventory_report_{start_date}_{end_date}.xlsx'
    
    # Save report record
    report = Report(
        title=f'Inventory Report ({start_date} to {end_date})',
        report_type='inventory',
        period='custom',
        start_date=start_date,
        end_date=end_date,
        file_format=file_format,
        generated_by=current_user.id
    )
    db.session.add(report)
    db.session.commit()
    
    log_action('generate', 'report', report.id, f'Generated inventory report')
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


def generate_production_report(start_date, end_date, file_format='excel'):
    """Generate production report"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Production Report'
    
    # Header styling
    header_fill = PatternFill(start_color='1e3a8a', end_color='1e3a8a', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    
    ws['A1'] = 'PRODUCTION REPORT'
    ws['A1'].font = Font(size=14, bold=True)
    ws.merge_cells('A1:H1')
    
    ws['A2'] = f'Period: {start_date} to {end_date}'
    ws.merge_cells('A2:H2')
    
    # Table headers
    headers = ['Batch Number', 'Product', 'Quantity', 'Status', 'Scheduled Date', 'Completion Date', 'Estimated Cost', 'Actual Cost']
    ws.append([])
    ws.append(headers)
    
    header_row = ws.max_row
    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
    
    # Query production schedules
    schedules = ProductionSchedule.query.filter(
        and_(
            ProductionSchedule.scheduled_date >= datetime.combine(start_date, datetime.min.time()),
            ProductionSchedule.scheduled_date <= datetime.combine(end_date, datetime.max.time())
        )
    ).order_by(ProductionSchedule.scheduled_date).all()
    
    total_estimated = 0
    total_actual = 0
    completed_count = 0
    
    for schedule in schedules:
        completion_date = schedule.end_time.strftime('%Y-%m-%d') if schedule.end_time else 'N/A'
        actual_cost = schedule.actual_cost if schedule.actual_cost else 0
        
        if schedule.status == 'completed':
            completed_count += 1
            total_actual += actual_cost
        
        total_estimated += schedule.estimated_cost
        
        ws.append([
            schedule.batch_number,
            schedule.product.name,
            schedule.quantity,
            schedule.status,
            schedule.scheduled_date.strftime('%Y-%m-%d'),
            completion_date,
            f'${schedule.estimated_cost:.2f}',
            f'${actual_cost:.2f}' if actual_cost > 0 else 'N/A'
        ])
    
    # Summary
    ws.append([])
    ws.append(['SUMMARY'])
    ws.append(['Total Batches:', len(schedules)])
    ws.append(['Completed:', completed_count])
    ws.append(['Estimated Cost:', f'${total_estimated:.2f}'])
    ws.append(['Actual Cost:', f'${total_actual:.2f}'])
    
    # Column widths
    for col in ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']:
        ws.column_dimensions[col].width = 18
    
    # Save to memory
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    filename = f'production_report_{start_date}_{end_date}.xlsx'
    
    # Save report record
    report = Report(
        title=f'Production Report ({start_date} to {end_date})',
        report_type='production',
        period='custom',
        start_date=start_date,
        end_date=end_date,
        file_format=file_format,
        generated_by=current_user.id
    )
    db.session.add(report)
    db.session.commit()
    
    log_action('generate', 'report', report.id, f'Generated production report')
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


def generate_sales_report(start_date, end_date, file_format='excel'):
    """Generate sales report"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Sales Report'
    
    # Header styling
    header_fill = PatternFill(start_color='1e3a8a', end_color='1e3a8a', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    
    ws['A1'] = 'SALES REPORT'
    ws['A1'].font = Font(size=14, bold=True)
    ws.merge_cells('A1:G1')
    
    ws['A2'] = f'Period: {start_date} to {end_date}'
    ws.merge_cells('A2:G2')
    
    # Table headers
    headers = ['Order Number', 'Customer', 'Date', 'Status', 'Total', 'Paid', 'Balance']
    ws.append([])
    ws.append(headers)
    
    header_row = ws.max_row
    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
    
    # Query orders
    orders = Order.query.filter(
        and_(
            func.date(Order.order_date) >= start_date,
            func.date(Order.order_date) <= end_date
        )
    ).order_by(Order.order_date).all()
    
    total_revenue = 0
    total_paid = 0
    total_balance = 0
    
    for order in orders:
        total_revenue += order.total
        total_paid += order.paid_amount
        total_balance += order.balance_due
        
        ws.append([
            order.order_number,
            order.customer_name,
            order.order_date.strftime('%Y-%m-%d'),
            order.status,
            f'${order.total:.2f}',
            f'${order.paid_amount:.2f}',
            f'${order.balance_due:.2f}'
        ])
    
    # Summary
    ws.append([])
    ws.append(['SUMMARY'])
    ws.append(['Total Orders:', len(orders)])
    ws.append(['Total Revenue:', f'${total_revenue:.2f}'])
    ws.append(['Total Paid:', f'${total_paid:.2f}'])
    ws.append(['Total Balance Due:', f'${total_balance:.2f}'])
    
    # Column widths
    for col in ['A', 'B', 'C', 'D', 'E', 'F', 'G']:
        ws.column_dimensions[col].width = 18
    
    # Save to memory
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    filename = f'sales_report_{start_date}_{end_date}.xlsx'
    
    # Save report record
    report = Report(
        title=f'Sales Report ({start_date} to {end_date})',
        report_type='sales',
        period='custom',
        start_date=start_date,
        end_date=end_date,
        file_format=file_format,
        generated_by=current_user.id
    )
    db.session.add(report)
    db.session.commit()
    
    log_action('generate', 'report', report.id, f'Generated sales report')
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


def generate_employee_report(start_date, end_date, file_format='excel'):
    """Generate employee attendance and performance report"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Employee Report'
    
    # Header styling
    header_fill = PatternFill(start_color='1e3a8a', end_color='1e3a8a', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    
    ws['A1'] = 'EMPLOYEE ATTENDANCE REPORT'
    ws['A1'].font = Font(size=14, bold=True)
    ws.merge_cells('A1:F1')
    
    ws['A2'] = f'Period: {start_date} to {end_date}'
    ws.merge_cells('A2:F2')
    
    # Table headers
    headers = ['Employee ID', 'Name', 'Department', 'Present Days', 'Total Hours', 'Performance Rating']
    ws.append([])
    ws.append(headers)
    
    header_row = ws.max_row
    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center')
    
    # Query employees
    employees = Employee.query.filter_by(employment_status='active').order_by(Employee.first_name).all()
    
    for employee in employees:
        # Get attendance records for the period
        attendance_records = Attendance.query.filter(
            and_(
                Attendance.employee_id == employee.id,
                Attendance.date >= start_date,
                Attendance.date <= end_date
            )
        ).all()
        
        present_days = sum(1 for a in attendance_records if a.status == 'present')
        total_hours = sum(a.total_hours for a in attendance_records)
        rating = employee.performance_rating if employee.performance_rating else 'N/A'
        
        ws.append([
            employee.employee_id,
            employee.full_name,
            employee.department,
            present_days,
            f'{total_hours:.2f}',
            rating
        ])
    
    # Column widths
    for col in ['A', 'B', 'C', 'D', 'E', 'F']:
        ws.column_dimensions[col].width = 20
    
    # Save to memory
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    filename = f'employee_report_{start_date}_{end_date}.xlsx'
    
    # Save report record
    report = Report(
        title=f'Employee Report ({start_date} to {end_date})',
        report_type='employee',
        period='custom',
        start_date=start_date,
        end_date=end_date,
        file_format=file_format,
        generated_by=current_user.id
    )
    db.session.add(report)
    db.session.commit()
    
    log_action('generate', 'report', report.id, f'Generated employee report')
    
    return send_file(
        buffer,
        as_attachment=True,
        download_name=filename,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
