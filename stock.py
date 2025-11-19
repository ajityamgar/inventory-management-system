from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, Product, StockMovement

stock_bp = Blueprint('stock', __name__)

@stock_bp.route('/')
@login_required
def index():
    page = request.args.get('page', 1, type=int)
    product_id = request.args.get('product_id', type=int)
    movement_type = request.args.get('movement_type')
    
    query = StockMovement.query
    
    if product_id:
        query = query.filter(StockMovement.product_id == product_id)
    
    if movement_type:
        query = query.filter(StockMovement.movement_type == movement_type)
    
    movements = query.order_by(StockMovement.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    products = Product.query.order_by(Product.name).all()
    
    return render_template('stock/index.html', 
                         movements=movements, 
                         products=products,
                         product_id=product_id,
                         movement_type=movement_type)

@stock_bp.route('/adjust', methods=['GET', 'POST'])
@login_required
def adjust():
    if not current_user.has_permission('edit'):
        flash('You do not have permission to adjust stock.', 'error')
        return redirect(url_for('stock.index'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        product_id = int(data.get('product_id'))
        adjustment_type = data.get('adjustment_type')  # 'increase' or 'decrease'
        quantity = int(data.get('quantity'))
        notes = data.get('notes', '')
        
        product = Product.query.get_or_404(product_id)
        
        # Validate adjustment
        if adjustment_type == 'decrease' and quantity > product.quantity:
            error_msg = f'Cannot decrease stock by {quantity}. Only {product.quantity} available.'
            if request.is_json:
                return jsonify({'success': False, 'message': error_msg})
            flash(error_msg, 'error')
            return redirect(url_for('stock.adjust'))
        
        # Update product quantity
        if adjustment_type == 'increase':
            product.quantity += quantity
            movement_type = 'in'
        else:
            product.quantity -= quantity
            movement_type = 'out'
        
        # Create stock movement record
        stock_movement = StockMovement(
            product_id=product_id,
            movement_type=movement_type,
            quantity=quantity,
            reference_type='adjustment',
            notes=notes,
            created_by=current_user.id
        )
        
        db.session.add(stock_movement)
        db.session.commit()
        
        success_msg = f'Stock adjusted successfully. New quantity: {product.quantity}'
        if request.is_json:
            return jsonify({
                'success': True, 
                'message': success_msg,
                'new_quantity': product.quantity
            })
        
        flash(success_msg, 'success')
        return redirect(url_for('products.view', id=product_id))
    
    product_id = request.args.get('product_id', type=int)
    product = None
    if product_id:
        product = Product.query.get_or_404(product_id)
    
    return render_template('stock/adjust.html', product=product)

@stock_bp.route('/low-stock')
@login_required
def low_stock():
    threshold = request.args.get('threshold', 10, type=int)
    page = request.args.get('page', 1, type=int)
    
    products = Product.query.filter(
        Product.quantity <= threshold
    ).order_by(Product.quantity.asc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('stock/low_stock.html', products=products, threshold=threshold)

@stock_bp.route('/bulk-adjust', methods=['GET', 'POST'])
@login_required
def bulk_adjust():
    if not current_user.has_permission('edit'):
        flash('You do not have permission to perform bulk stock adjustments.', 'error')
        return redirect(url_for('stock.index'))
    
    if request.method == 'POST':
        adjustments = request.get_json()
        
        try:
            for adj in adjustments:
                product = Product.query.get(adj['product_id'])
                if not product:
                    continue
                
                quantity = int(adj['quantity'])
                adjustment_type = adj['type']
                notes = adj.get('notes', 'Bulk adjustment')
                
                # Validate adjustment
                if adjustment_type == 'decrease' and quantity > product.quantity:
                    continue  # Skip invalid adjustments
                
                # Update product quantity
                if adjustment_type == 'increase':
                    product.quantity += quantity
                    movement_type = 'in'
                else:
                    product.quantity -= quantity
                    movement_type = 'out'
                
                # Create stock movement record
                stock_movement = StockMovement(
                    product_id=product.id,
                    movement_type=movement_type,
                    quantity=quantity,
                    reference_type='bulk_adjustment',
                    notes=notes,
                    created_by=current_user.id
                )
                
                db.session.add(stock_movement)
            
            db.session.commit()
            return jsonify({'success': True, 'message': 'Bulk adjustments completed successfully'})
        
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': f'Error: {str(e)}'})
    
    products = Product.query.order_by(Product.name).all()
    return render_template('stock/bulk_adjust.html', products=products)

# API endpoints
@stock_bp.route('/api/movement/<int:id>')
@login_required
def api_movement_details(id):
    movement = StockMovement.query.get_or_404(id)
    
    return jsonify({
        'id': movement.id,
        'product': {
            'id': movement.product.id,
            'name': movement.product.name,
            'sku': movement.product.sku
        },
        'movement_type': movement.movement_type,
        'quantity': movement.quantity,
        'reference_type': movement.reference_type,
        'reference_id': movement.reference_id,
        'notes': movement.notes,
        'created_by': movement.user.username if movement.user else 'System',
        'created_at': movement.created_at.isoformat()
    })

@stock_bp.route('/api/product/<int:id>/stock-history')
@login_required
def api_product_stock_history(id):
    page = request.args.get('page', 1, type=int)
    movements = StockMovement.query.filter_by(product_id=id).order_by(
        StockMovement.created_at.desc()
    ).paginate(page=page, per_page=20, error_out=False)
    
    return jsonify({
        'movements': [{
            'id': m.id,
            'movement_type': m.movement_type,
            'quantity': m.quantity,
            'reference_type': m.reference_type,
            'notes': m.notes,
            'created_by': m.user.username if m.user else 'System',
            'created_at': m.created_at.strftime('%Y-%m-%d %H:%M:%S')
        } for m in movements.items],
        'pagination': {
            'page': movements.page,
            'pages': movements.pages,
            'total': movements.total,
            'has_prev': movements.has_prev,
            'has_next': movements.has_next
        }
    })