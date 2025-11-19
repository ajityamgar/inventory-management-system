# Inventory Management System

A modern, web-based Inventory Management System built with Flask, SQLAlchemy, and Tailwind CSS. This system helps businesses manage their inventory, track stock movements, handle sales, and generate reports.

## Features

- **User Management**
  - Role-based access control (Admin, Manager, Staff)
  - Secure authentication and authorization
  - User activity tracking

- **Product Management**
  - Add, edit, and delete products
  - Automatic SKU generation
  - Barcode and QR code generation
  - Image upload support
  - Category and supplier management

- **Stock Management**
  - Real-time stock tracking
  - Stock movement history
  - Low stock alerts
  - Bulk stock adjustments

- **Sales Management**
  - Create and manage sales
  - PDF invoice generation
  - Multiple payment methods
  - Customer information tracking

- **Reporting System**
  - Inventory reports
  - Sales analytics
  - Stock movement reports
  - Export to PDF, Excel, and CSV

## Technology Stack

- **Backend**: Python 3.10+ with Flask
- **Database**: SQLite (easily adaptable to MySQL/PostgreSQL)
- **ORM**: SQLAlchemy
- **Frontend**: 
  - HTML/Jinja2 Templates
  - Tailwind CSS
  - JavaScript
  - Chart.js for analytics
- **Authentication**: Flask-Login
- **Forms**: Flask-WTF
- **PDF Generation**: ReportLab
- **Excel/CSV**: Pandas, OpenPyXL

## File Structure

```
IMS/
├── app.py              # Main application file
├── config.py           # Configuration settings
├── models.py           # Database models
├── requirements.txt    # Python dependencies
├── auth.py            # Authentication routes
├── products.py        # Product management routes
├── sales.py           # Sales management routes
├── stock.py           # Stock management routes
├── reports.py         # Reporting routes
├── instance/          # Database and instance-specific files
│   └── inventory.db   # SQLite database
├── static/            # Static files
│   ├── uploads/       # Product images
│   └── reports/       # Generated reports
├── templates/         # HTML templates
│   ├── base.html     # Base template
│   ├── dashboard.html # Dashboard template
│   ├── auth/         # Authentication templates
│   ├── products/     # Product management templates
│   ├── sales/        # Sales management templates
│   ├── stock/        # Stock management templates
│   └── reports/      # Report templates
└── __pycache__/      # Python cache files
```

## Setup Instructions

1. **Clone the Repository**
   ```bash
   git clone <repository-url>
   cd IMS
   ```

2. **Create Virtual Environment**
   ```bash
   # Windows
   python -m venv .venv
   .venv\Scripts\activate

   # Linux/Mac
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Initialize Database**
   ```bash
   # The database will be automatically created when you run the application
   python app.py
   ```

5. **Run the Application**
   ```bash
   python app.py
   ```

6. **Access the Application**
   - Open a web browser and go to: `http://localhost:5000`
   - Default admin credentials:
     - Email: admin@inventory.com
     - Password: admin123

## Default User Roles

1. **Admin**
   - Full system access
   - User management
   - All CRUD operations
   - Access to all reports

2. **Manager**
   - Product management
   - Stock adjustments
   - Sales management
   - Report access

3. **Staff**
   - View products
   - Create sales
   - Basic stock operations

## Configuration

The system can be configured through `config.py`:

- `SECRET_KEY`: Application secret key
- `SQLALCHEMY_DATABASE_URI`: Database connection string
- `UPLOAD_FOLDER`: Path for product images
- `MAX_CONTENT_LENGTH`: Maximum file upload size
- `PRODUCTS_PER_PAGE`: Pagination setting
- `LOW_STOCK_THRESHOLD`: Low stock alert threshold

## Security Features

- Password hashing using Werkzeug
- CSRF protection with Flask-WTF
- Role-based access control
- Secure file uploads
- SQL injection protection with SQLAlchemy
- Session management

## Production Deployment

For production deployment:

1. **Update Configuration**
   - Set a secure `SECRET_KEY`
   - Configure a production-grade database
   - Set `DEBUG = False`

2. **Use a Production Server**
   - Use Gunicorn or uWSGI instead of Flask's development server
   - Set up Nginx as a reverse proxy

3. **Enable HTTPS**
   - Set up SSL/TLS certificates
   - Configure HTTPS in Nginx

4. **Database Backup**
   - Set up regular database backups
   - Implement backup rotation

## Additional Notes

- Regularly update dependencies for security patches
- Back up the database and uploaded files regularly
- Monitor storage space for uploads and reports
- Check log files for errors and suspicious activities
- Keep the system and dependencies updated

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support, please raise an issue in the repository or contact the system administrator.