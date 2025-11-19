from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from models import db, Product, Category, Supplier, StockMovement
from werkzeug.utils import secure_filename
import os
import qrcode
import barcode
from barcode.writer import ImageWriter
from PIL import Image
import io
import base64

products_bp = Blueprint('products', __name__)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif', 'webp'}

@products_bp.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    category_id = request.args.get('category_id', type=int)
    supplier_id = request.args.get('supplier_id', type=int)
    low_stock = request.args.get('low_stock', type=bool)
    
    query = Product.query
    
    if search:
        query = query.filter(
            db.or_(
                Product.name.contains(search),
                Product.sku.contains(search),
                Product.barcode.contains(search)
            )
        )
    
    if category_id:
        query = query.filter(Product.category_id == category_id)
    
    if supplier_id:
        query = query.filter(Product.supplier_id == supplier_id)
    
    if low_stock:
        query = query.filter(Product.quantity <= Product.min_stock_level)
    
    products = query.order_by(Product.name).paginate(
        page=page, per_page=current_app.config['PRODUCTS_PER_PAGE'], error_out=False
    )
    
    categories = Category.query.order_by(Category.name).all()
    suppliers = Supplier.query.order_by(Supplier.name).all()
    
    return render_template('products/index.html', 
                         products=products, 
                         categories=categories,
                         suppliers=suppliers,
                         search=search,
                         category_id=category_id,
                         supplier_id=supplier_id,
                         low_stock=low_stock)

@products_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    if not current_user.has_permission('create'):
        flash('You do not have permission to add products.', 'error')
        return redirect(url_for('products.index'))
    
    if request.method == 'POST':
        data = request.form
        
        # Handle file upload
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Add timestamp to filename to avoid conflicts
                import time
                name, ext = os.path.splitext(filename)
                image_filename = f"{name}_{int(time.time())}{ext}"
                file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], image_filename))
        
        # Create product
        product = Product(
            name=data.get('name'),
            sku=data.get('sku'),
            barcode=data.get('barcode'),
            description=data.get('description'),
            price=float(data.get('price', 0)),
            cost_price=float(data.get('cost_price', 0)) if data.get('cost_price') else None,
            quantity=int(data.get('quantity', 0)),
            min_stock_level=int(data.get('min_stock_level', 10)),
            unit=data.get('unit', 'pcs'),
            category_id=int(data.get('category_id')),
            supplier_id=int(data.get('supplier_id')) if data.get('supplier_id') else None,
            image_filename=image_filename
        )
        
        # Generate SKU if not provided
        if not product.sku:
            product.generate_sku()
        
        db.session.add(product)
        db.session.flush()  # Get the product ID
        
        # Create initial stock movement if quantity > 0
        if product.quantity > 0:
            stock_movement = StockMovement(
                product_id=product.id,
                movement_type='in',
                quantity=product.quantity,
                reference_type='initial',
                notes='Initial stock',
                created_by=current_user.id
            )
            db.session.add(stock_movement)
        
        db.session.commit()
        flash('Product added successfully!', 'success')
        return redirect(url_for('products.view', id=product.id))
    
    categories = Category.query.order_by(Category.name).all()
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return render_template('products/add.html', categories=categories, suppliers=suppliers)

@products_bp.route('/<int:id>')
@login_required
def view(id):
    product = Product.query.get_or_404(id)
    recent_movements = StockMovement.query.filter_by(product_id=id).order_by(
        StockMovement.created_at.desc()
    ).limit(10).all()
    
    return render_template('products/view.html', product=product, recent_movements=recent_movements)

@products_bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    if not current_user.has_permission('edit'):
        flash('You do not have permission to edit products.', 'error')
        return redirect(url_for('products.view', id=id))
    
    product = Product.query.get_or_404(id)
    
    if request.method == 'POST':
        data = request.form
        old_quantity = product.quantity
        
        # Handle file upload
        if 'image' in request.files:
            file = request.files['image']
            if file and file.filename and allowed_file(file.filename):
                # Delete old image
                if product.image_filename:
                    old_image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], product.image_filename)
                    if os.path.exists(old_image_path):
                        os.remove(old_image_path)
                
                filename = secure_filename(file.filename)
                import time
                name, ext = os.path.splitext(filename)
                image_filename = f"{name}_{int(time.time())}{ext}"
                file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], image_filename))
                product.image_filename = image_filename
        
        # Update product
        product.name = data.get('name')
        product.sku = data.get('sku')
        product.barcode = data.get('barcode')
        product.description = data.get('description')
        product.price = float(data.get('price', 0))
        product.cost_price = float(data.get('cost_price', 0)) if data.get('cost_price') else None
        product.min_stock_level = int(data.get('min_stock_level', 10))
        product.unit = data.get('unit', 'pcs')
        product.category_id = int(data.get('category_id'))
        product.supplier_id = int(data.get('supplier_id')) if data.get('supplier_id') else None
        
        # Handle quantity change
        new_quantity = int(data.get('quantity', 0))
        if new_quantity != old_quantity:
            quantity_diff = new_quantity - old_quantity
            movement_type = 'in' if quantity_diff > 0 else 'out'
            
            stock_movement = StockMovement(
                product_id=product.id,
                movement_type=movement_type,
                quantity=abs(quantity_diff),
                reference_type='adjustment',
                notes='Manual adjustment via product edit',
                created_by=current_user.id
            )
            db.session.add(stock_movement)
            product.quantity = new_quantity
        
        db.session.commit()
        flash('Product updated successfully!', 'success')
        return redirect(url_for('products.view', id=product.id))
    
    categories = Category.query.order_by(Category.name).all()
    suppliers = Supplier.query.order_by(Supplier.name).all()
    return render_template('products/edit.html', product=product, categories=categories, suppliers=suppliers)

@products_bp.route('/<int:id>/delete', methods=['POST'])
@login_required
def delete(id):
    if not current_user.has_permission('delete'):
        return jsonify({'success': False, 'message': 'Permission denied'})
    
    product = Product.query.get_or_404(id)
    
    # Delete associated image
    if product.image_filename:
        image_path = os.path.join(current_app.config['UPLOAD_FOLDER'], product.image_filename)
        if os.path.exists(image_path):
            os.remove(image_path)
    
    db.session.delete(product)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Product deleted successfully'})

@products_bp.route('/<int:id>/barcode')
@login_required
def generate_barcode(id):
    product = Product.query.get_or_404(id)
    
    if not product.barcode:
        # Generate barcode if not exists
        product.barcode = f"2{product.id:012d}"  # EAN-13 format
        db.session.commit()
    
    # Generate barcode image
    try:
        code128 = barcode.get_barcode_class('code128')
        barcode_instance = code128(product.barcode, writer=ImageWriter())
        
        # Save to memory
        buffer = io.BytesIO()
        barcode_instance.write(buffer)
        buffer.seek(0)
        
        # Convert to base64 for display
        import base64
        barcode_data = base64.b64encode(buffer.getvalue()).decode()
        
        return jsonify({
            'success': True,
            'barcode': product.barcode,
            'image': f"data:image/png;base64,{barcode_data}"
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@products_bp.route('/<int:id>/qrcode')
@login_required
def generate_qrcode(id):
    product = Product.query.get_or_404(id)
    
    # Create QR code data
    qr_data = {
        'id': product.id,
        'name': product.name,
        'sku': product.sku,
        'price': float(product.price)
    }
    
    # Generate QR code
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(str(qr_data))
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to base64
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    qr_data_b64 = base64.b64encode(buffer.getvalue()).decode()
    
    return jsonify({
        'success': True,
        'qrcode': f"data:image/png;base64,{qr_data_b64}"
    })

# API endpoints for AJAX requests
@products_bp.route('/api/search')
@login_required
def api_search():
    query = request.args.get('q', '')
    limit = min(int(request.args.get('limit', 10)), 50)
    
    products = Product.query.filter(
        db.or_(
            Product.name.contains(query),
            Product.sku.contains(query),
            Product.barcode.contains(query)
        )
    ).limit(limit).all()
    
    return jsonify([{
        'id': p.id,
        'name': p.name,
        'sku': p.sku,
        'price': float(p.price),
        'quantity': p.quantity,
        'unit': p.unit
    } for p in products])