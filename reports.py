from flask import Blueprint, render_template, request, jsonify, make_response, current_app
from flask_login import login_required, current_user
from models import db, Product, Sale, Purchase, StockMovement, Category, Supplier
from datetime import datetime, date, timedelta
import pandas as pd
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch
import os

reports_bp = Blueprint('reports', __name__)

@reports_bp.route('/')
@login_required
def index():
    if not current_user.has_permission('view_reports'):
        flash('You do not have permission to view reports.', 'error')
        return redirect(url_for('dashboard'))
    
    return render_template('reports/index.html')

@reports_bp.route('/inventory')
@login_required
def inventory_report():
    if not current_user.has_permission('view_reports'):
        return redirect(url_for('dashboard'))
    
    category_id = request.args.get('category_id', type=int)
    supplier_id = request.args.get('supplier_id', type=int)
    low_stock_only = request.args.get('low_stock_only', type=bool)
    
    query = Product.query
    
    if category_id:
        query = query.filter(Product.category_id == category_id)
    
    if supplier_id:
        query = query.filter(Product.supplier_id == supplier_id)
    
    if low_stock_only:
        query = query.filter(Product.quantity <= Product.min_stock_level)
    
    products = query.order_by(Product.name).all()
    categories = Category.query.order_by(Category.name).all()
    suppliers = Supplier.query.order_by(Supplier.name).all()
    
    # Calculate totals
    total_products = len(products)
    total_stock_value = sum(p.stock_value for p in products)
    low_stock_count = sum(1 for p in products if p.is_low_stock)
    
    return render_template('reports/inventory.html',
                         products=products,
                         categories=categories,
                         suppliers=suppliers,
                         category_id=category_id,
                         supplier_id=supplier_id,
                         low_stock_only=low_stock_only,
                         total_products=total_products,
                         total_stock_value=total_stock_value,
                         low_stock_count=low_stock_count)

@reports_bp.route('/sales')
@login_required
def sales_report():
    if not current_user.has_permission('view_reports'):
        return redirect(url_for('dashboard'))
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # Default to current month if no dates provided
    if not start_date or not end_date:
        today = date.today()
        start_date = today.replace(day=1).strftime('%Y-%m-%d')
        end_date = today.strftime('%Y-%m-%d')
    
    query = Sale.query.filter(
        Sale.created_at >= datetime.strptime(start_date, '%Y-%m-%d'),
        Sale.created_at <= datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
    )
    
    sales = query.order_by(Sale.created_at.desc()).all()
    
    # Calculate statistics
    total_sales = len(sales)
    total_revenue = sum(s.total_amount for s in sales)
    avg_sale_value = total_revenue / total_sales if total_sales > 0 else 0
    
    # Top products
    product_sales = {}
    for sale in sales:
        for item in sale.items:
            if item.product_id not in product_sales:
                product_sales[item.product_id] = {
                    'product': item.product,
                    'quantity': 0,
                    'revenue': 0
                }
            product_sales[item.product_id]['quantity'] += item.quantity
            product_sales[item.product_id]['revenue'] += item.total_price
    
    top_products = sorted(product_sales.values(), key=lambda x: x['revenue'], reverse=True)[:10]
    
    return render_template('reports/sales.html',
                         sales=sales,
                         start_date=start_date,
                         end_date=end_date,
                         total_sales=total_sales,
                         total_revenue=total_revenue,
                         avg_sale_value=avg_sale_value,
                         top_products=top_products)

@reports_bp.route('/stock-movement')
@login_required
def stock_movement_report():
    if not current_user.has_permission('view_reports'):
        return redirect(url_for('dashboard'))
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    product_id = request.args.get('product_id', type=int)
    movement_type = request.args.get('movement_type')
    
    # Default to last 30 days if no dates provided
    if not start_date or not end_date:
        end_date = date.today().strftime('%Y-%m-%d')
        start_date = (date.today() - timedelta(days=30)).strftime('%Y-%m-%d')
    
    query = StockMovement.query.filter(
        StockMovement.created_at >= datetime.strptime(start_date, '%Y-%m-%d'),
        StockMovement.created_at <= datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
    )
    
    if product_id:
        query = query.filter(StockMovement.product_id == product_id)
    
    if movement_type:
        query = query.filter(StockMovement.movement_type == movement_type)
    
    movements = query.order_by(StockMovement.created_at.desc()).all()
    products = Product.query.order_by(Product.name).all()
    
    # Calculate statistics
    total_movements = len(movements)
    stock_in = sum(m.quantity for m in movements if m.movement_type == 'in')
    stock_out = sum(m.quantity for m in movements if m.movement_type == 'out')
    
    return render_template('reports/stock_movement.html',
                         movements=movements,
                         products=products,
                         start_date=start_date,
                         end_date=end_date,
                         product_id=product_id,
                         movement_type=movement_type,
                         total_movements=total_movements,
                         stock_in=stock_in,
                         stock_out=stock_out)

@reports_bp.route('/export/inventory')
@login_required
def export_inventory():
    if not current_user.has_permission('view_reports'):
        return redirect(url_for('dashboard'))
    
    format_type = request.args.get('format', 'excel')  # excel, csv, pdf
    
    products = Product.query.order_by(Product.name).all()
    
    if format_type == 'csv':
        # Create CSV
        data = []
        for product in products:
            data.append({
                'SKU': product.sku,
                'Name': product.name,
                'Category': product.category.name,
                'Supplier': product.supplier.name if product.supplier else '',
                'Price': product.price,
                'Cost Price': product.cost_price or '',
                'Quantity': product.quantity,
                'Min Stock Level': product.min_stock_level,
                'Stock Value': product.stock_value,
                'Status': 'Low Stock' if product.is_low_stock else 'In Stock'
            })
        
        df = pd.DataFrame(data)
        
        # Create response
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=inventory_report.csv'
        
        return response
    
    elif format_type == 'excel':
        # Create Excel file
        data = []
        for product in products:
            data.append({
                'SKU': product.sku,
                'Name': product.name,
                'Category': product.category.name,
                'Supplier': product.supplier.name if product.supplier else '',
                'Price': float(product.price),
                'Cost Price': float(product.cost_price) if product.cost_price else '',
                'Quantity': product.quantity,
                'Min Stock Level': product.min_stock_level,
                'Stock Value': product.stock_value,
                'Status': 'Low Stock' if product.is_low_stock else 'In Stock'
            })
        
        df = pd.DataFrame(data)
        
        # Create Excel file
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Inventory Report', index=False)
        
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = 'attachment; filename=inventory_report.xlsx'
        
        return response
    
    elif format_type == 'pdf':
        # Create PDF report
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        
        styles = getSampleStyleSheet()
        story = []
        
        # Title
        story.append(Paragraph("Inventory Report", styles['Title']))
        story.append(Spacer(1, 12))
        story.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
        story.append(Spacer(1, 20))
        
        # Summary
        total_products = len(products)
        total_value = sum(p.stock_value for p in products)
        low_stock_count = sum(1 for p in products if p.is_low_stock)
        
        summary_data = [
            ['Total Products:', str(total_products)],
            ['Total Stock Value:', f'${total_value:.2f}'],
            ['Low Stock Items:', str(low_stock_count)]
        ]
        
        summary_table = Table(summary_data, colWidths=[2*inch, 2*inch])
        summary_table.setStyle(TableStyle([
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 20))
        
        # Products table
        table_data = [['SKU', 'Name', 'Category', 'Quantity', 'Price', 'Stock Value']]
        
        for product in products:
            table_data.append([
                product.sku,
                product.name[:30] + '...' if len(product.name) > 30 else product.name,
                product.category.name,
                str(product.quantity),
                f'${product.price:.2f}',
                f'${product.stock_value:.2f}'
            ])
        
        table = Table(table_data, colWidths=[1*inch, 2.5*inch, 1.5*inch, 0.8*inch, 0.8*inch, 1*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(table)
        
        doc.build(story)
        buffer.seek(0)
        
        response = make_response(buffer.getvalue())
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = 'attachment; filename=inventory_report.pdf'
        
        return response

@reports_bp.route('/export/sales')
@login_required
def export_sales():
    if not current_user.has_permission('view_reports'):
        return redirect(url_for('dashboard'))
    
    format_type = request.args.get('format', 'excel')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    # Default to current month if no dates provided
    if not start_date or not end_date:
        today = date.today()
        start_date = today.replace(day=1).strftime('%Y-%m-%d')
        end_date = today.strftime('%Y-%m-%d')
    
    query = Sale.query.filter(
        Sale.created_at >= datetime.strptime(start_date, '%Y-%m-%d'),
        Sale.created_at <= datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
    )
    
    sales = query.order_by(Sale.created_at.desc()).all()
    
    # Prepare data
    data = []
    for sale in sales:
        data.append({
            'Invoice Number': sale.invoice_number,
            'Date': sale.created_at.strftime('%Y-%m-%d %H:%M'),
            'Customer': sale.customer_name or 'Walk-in Customer',
            'Subtotal': float(sale.subtotal),
            'Tax': float(sale.tax_amount),
            'Discount': float(sale.discount_amount),
            'Total': float(sale.total_amount),
            'Payment Method': sale.payment_method,
            'Status': sale.status
        })
    
    df = pd.DataFrame(data)
    
    if format_type == 'csv':
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'text/csv'
        response.headers['Content-Disposition'] = 'attachment; filename=sales_report.csv'
        
        return response
    
    elif format_type == 'excel':
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Sales Report', index=False)
        
        output.seek(0)
        
        response = make_response(output.getvalue())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = 'attachment; filename=sales_report.xlsx'
        
        return response

# API endpoints for charts
@reports_bp.route('/api/sales-chart')
@login_required
def api_sales_chart():
    days = request.args.get('days', 30, type=int)
    end_date = date.today()
    start_date = end_date - timedelta(days=days-1)
    
    # Get daily sales data
    sales_data = []
    for i in range(days):
        current_date = start_date + timedelta(days=i)
        daily_sales = db.session.query(db.func.sum(Sale.total_amount)).filter(
            db.func.date(Sale.created_at) == current_date
        ).scalar() or 0
        
        sales_data.append({
            'date': current_date.strftime('%Y-%m-%d'),
            'sales': float(daily_sales)
        })
    
    return jsonify(sales_data)

@reports_bp.route('/api/category-chart')
@login_required
def api_category_chart():
    # Get stock value by category
    category_data = db.session.query(
        Category.name,
        db.func.sum(Product.price * Product.quantity).label('value')
    ).join(Product).group_by(Category.id).all()
    
    return jsonify([{
        'category': name,
        'value': float(value or 0)
    } for name, value in category_data])

@reports_bp.route('/api/top-products')
@login_required
def api_top_products():
    days = request.args.get('days', 30, type=int)
    limit = request.args.get('limit', 10, type=int)
    
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    
    # Get top selling products
    top_products = db.session.query(
        Product.name,
        db.func.sum(SaleItem.quantity).label('quantity_sold'),
        db.func.sum(SaleItem.total_price).label('revenue')
    ).join(SaleItem).join(Sale).filter(
        Sale.created_at >= start_date,
        Sale.created_at <= end_date
    ).group_by(Product.id).order_by(
        db.desc('revenue')
    ).limit(limit).all()
    
    return jsonify([{
        'name': name,
        'quantity_sold': int(quantity_sold or 0),
        'revenue': float(revenue or 0)
    } for name, quantity_sold, revenue in top_products])