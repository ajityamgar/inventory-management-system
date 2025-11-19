from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, make_response
from flask_login import login_required, current_user
from models import db, Sale, SaleItem, Product, StockMovement
from datetime import datetime, date
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
import io

sales_bp = Blueprint('sales', __name__)

@sales_bp.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    customer_name = request.args.get('customer_name', '')
    
    query = Sale.query
    
    if start_date:
        query = query.filter(Sale.created_at >= datetime.strptime(start_date, '%Y-%m-%d'))
    
    if end_date:
        query = query.filter(Sale.created_at <= datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59))
    
    if customer_name:
        query = query.filter(Sale.customer_name.contains(customer_name))
    
    sales = query.order_by(Sale.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('sales/index.html', 
                         sales=sales,
                         start_date=start_date,
                         end_date=end_date,
                         customer_name=customer_name)

@sales_bp.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    if not current_user.has_permission('create'):
        flash('You do not have permission to create sales.', 'error')
        return redirect(url_for('sales.index'))
    
    if request.method == 'POST':
        data = request.get_json()
        
        try:
            # Create sale
            sale = Sale(
                customer_name=data.get('customer_name', ''),
                customer_email=data.get('customer_email', ''),
                customer_phone=data.get('customer_phone', ''),
                subtotal=float(data.get('subtotal', 0)),
                tax_amount=float(data.get('tax_amount', 0)),
                discount_amount=float(data.get('discount_amount', 0)),
                total_amount=float(data.get('total_amount', 0)),
                payment_method=data.get('payment_method', 'cash'),
                notes=data.get('notes', ''),
                created_by=current_user.id
            )
            
            sale.generate_invoice_number()
            db.session.add(sale)
            db.session.flush()  # Get the sale ID
            
            # Process sale items
            for item_data in data.get('items', []):
                product = Product.query.get(item_data['product_id'])
                if not product:
                    continue
                
                quantity = int(item_data['quantity'])
                
                # Check stock availability
                if quantity > product.quantity:
                    return jsonify({
                        'success': False, 
                        'message': f'Insufficient stock for {product.name}. Available: {product.quantity}'
                    })
                
                # Create sale item
                sale_item = SaleItem(
                    sale_id=sale.id,
                    product_id=product.id,
                    quantity=quantity,
                    unit_price=float(item_data['unit_price']),
                    total_price=float(item_data['total_price'])
                )
                db.session.add(sale_item)
                
                # Update product stock
                product.quantity -= quantity
                
                # Create stock movement
                stock_movement = StockMovement(
                    product_id=product.id,
                    movement_type='out',
                    quantity=quantity,
                    reference_type='sale',
                    reference_id=sale.id,
                    notes=f'Sale #{sale.invoice_number}',
                    created_by=current_user.id
                )
                db.session.add(stock_movement)
            
            db.session.commit()
            
            return jsonify({
                'success': True, 
                'message': 'Sale created successfully!',
                'sale_id': sale.id,
                'invoice_number': sale.invoice_number
            })
        
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': f'Error: {str(e)}'})
    
    return render_template('sales/new.html')

@sales_bp.route('/<int:id>')
@login_required
def view(id):
    sale = Sale.query.get_or_404(id)
    return render_template('sales/view.html', sale=sale)

@sales_bp.route('/<int:id>/invoice')
@login_required
def invoice(id):
    sale = Sale.query.get_or_404(id)
    
    # Create PDF invoice
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
    
    # Styles
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=24, spaceAfter=30)
    
    # Build content
    story = []
    
    # Title
    story.append(Paragraph("INVOICE", title_style))
    story.append(Spacer(1, 12))
    
    # Invoice details
    invoice_data = [
        ['Invoice Number:', sale.invoice_number],
        ['Date:', sale.created_at.strftime('%Y-%m-%d %H:%M')],
        ['Customer:', sale.customer_name or 'Walk-in Customer'],
        ['Payment Method:', sale.payment_method.title()],
    ]
    
    if sale.customer_email:
        invoice_data.append(['Email:', sale.customer_email])
    if sale.customer_phone:
        invoice_data.append(['Phone:', sale.customer_phone])
    
    invoice_table = Table(invoice_data, colWidths=[2*inch, 3*inch])
    invoice_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(invoice_table)
    story.append(Spacer(1, 20))
    
    # Items table
    item_data = [['Item', 'Quantity', 'Unit Price', 'Total']]
    for item in sale.items:
        item_data.append([
            item.product.name,
            str(item.quantity),
            f'${item.unit_price:.2f}',
            f'${item.total_price:.2f}'
        ])
    
    items_table = Table(item_data, colWidths=[3*inch, 1*inch, 1.5*inch, 1.5*inch])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(items_table)
    story.append(Spacer(1, 20))
    
    # Totals
    totals_data = [
        ['Subtotal:', f'${sale.subtotal:.2f}'],
        ['Discount:', f'-${sale.discount_amount:.2f}'],
        ['Tax:', f'${sale.tax_amount:.2f}'],
        ['TOTAL:', f'${sale.total_amount:.2f}'],
    ]
    
    totals_table = Table(totals_data, colWidths=[4*inch, 2*inch])
    totals_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LINEABOVE', (0, -1), (-1, -1), 2, colors.black),
    ]))
    story.append(totals_table)
    
    if sale.notes:
        story.append(Spacer(1, 20))
        story.append(Paragraph(f"<b>Notes:</b> {sale.notes}", styles['Normal']))
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    # Return PDF response
    response = make_response(buffer.getvalue())
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'inline; filename=invoice_{sale.invoice_number}.pdf'
    
    return response

@sales_bp.route('/<int:id>/receipt')
@login_required
def receipt(id):
    sale = Sale.query.get_or_404(id)
    return render_template('sales/receipt.html', sale=sale)

# API endpoints
@sales_bp.route('/api/stats')
@login_required
def api_stats():
    today = date.today()
    
    # Today's sales
    today_sales = db.session.query(db.func.sum(Sale.total_amount)).filter(
        db.func.date(Sale.created_at) == today
    ).scalar() or 0
    
    today_count = Sale.query.filter(
        db.func.date(Sale.created_at) == today
    ).count()
    
    # This month's sales
    month_start = today.replace(day=1)
    month_sales = db.session.query(db.func.sum(Sale.total_amount)).filter(
        Sale.created_at >= month_start
    ).scalar() or 0
    
    return jsonify({
        'today_sales': float(today_sales),
        'today_count': today_count,
        'month_sales': float(month_sales)
    })

@sales_bp.route('/api/recent')
@login_required
def api_recent():
    limit = request.args.get('limit', 5, type=int)
    recent_sales = Sale.query.order_by(Sale.created_at.desc()).limit(limit).all()
    
    return jsonify([{
        'id': sale.id,
        'invoice_number': sale.invoice_number,
        'customer_name': sale.customer_name or 'Walk-in Customer',
        'total_amount': float(sale.total_amount),
        'created_at': sale.created_at.strftime('%Y-%m-%d %H:%M')
    } for sale in recent_sales])