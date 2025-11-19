from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_required, current_user
from config import Config
import os

app = Flask(__name__)
app.config.from_object(Config)

# Import models with db instance
from models import db, User, Product, Category, Supplier, StockMovement, Sale, Purchase

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'auth.login'

# Add JSON filter
from flask.json import dumps
app.jinja_env.filters['tojsonfilter'] = lambda x: dumps(x)

# Import blueprints
from auth import auth_bp
from products import products_bp
from stock import stock_bp
from sales import sales_bp
from reports import reports_bp

# Register blueprints
app.register_blueprint(auth_bp, url_prefix='/auth')
app.register_blueprint(products_bp, url_prefix='/products')
app.register_blueprint(stock_bp, url_prefix='/stock')
app.register_blueprint(sales_bp, url_prefix='/sales')
app.register_blueprint(reports_bp, url_prefix='/reports')

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@app.route('/')
@login_required
def dashboard():
    # Dashboard statistics
    total_products = Product.query.count()
    total_stock_value = db.session.query(db.func.sum(Product.price * Product.quantity)).scalar() or 0
    low_stock_items = Product.query.filter(Product.quantity <= app.config['LOW_STOCK_THRESHOLD']).count()
    
    # Recent sales today
    from datetime import datetime, date
    today = date.today()
    today_sales = Sale.query.filter(
        db.func.date(Sale.created_at) == today
    ).count()
    
    # Recent stock movements
    recent_movements = StockMovement.query.order_by(StockMovement.created_at.desc()).limit(5).all()
    
    # Low stock products
    low_stock_products = Product.query.filter(
        Product.quantity <= app.config['LOW_STOCK_THRESHOLD']
    ).limit(10).all()
    
    # Chart data for stock levels by category
    category_data = db.session.query(
        Category.name,
        db.func.sum(Product.quantity)
    ).join(Product).group_by(Category.id).all()
    
    return render_template('dashboard.html',
                         total_products=total_products,
                         total_stock_value=total_stock_value,
                         low_stock_items=low_stock_items,
                         today_sales=today_sales,
                         recent_movements=recent_movements,
                         low_stock_products=low_stock_products,
                         category_data=category_data)

@app.route('/api/dashboard/sales-data')
@login_required
def sales_data():
    from datetime import datetime, timedelta
    
    # Get sales data for the last 7 days
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=6)
    
    sales_data = []
    for i in range(7):
        current_date = start_date + timedelta(days=i)
        daily_sales = db.session.query(db.func.sum(Sale.total_amount)).filter(
            db.func.date(Sale.created_at) == current_date
        ).scalar() or 0
        
        sales_data.append({
            'date': current_date.strftime('%Y-%m-%d'),
            'sales': float(daily_sales)
        })
    
    return jsonify(sales_data)

# Create upload directories
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['REPORTS_FOLDER'], exist_ok=True)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        # Create default admin user if not exists
        admin = User.query.filter_by(email='admin@inventory.com').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@inventory.com',
                role='admin'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            
            # Create default categories
            categories = ['Electronics', 'Clothing', 'Food & Beverages', 'Office Supplies', 'Hardware']
            for cat_name in categories:
                category = Category(name=cat_name, description=f'{cat_name} products')
                db.session.add(category)
            
            # Create default supplier
            supplier = Supplier(
                name='Default Supplier',
                contact_person='John Doe',
                email='supplier@example.com',
                phone='123-456-7890',
                address='123 Supplier Street'
            )
            db.session.add(supplier)
            
            db.session.commit()
            print("Default admin user created: admin@inventory.com / admin123")
    
    app.run(debug=True, port=5000)