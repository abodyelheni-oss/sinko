import os
from flask import Flask, render_template, redirect, url_for
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from config import config
from models import db, User
from datetime import datetime

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def create_app(config_name='development'):
    """Application factory"""
    app = Flask(__name__)
    
    # Load configuration
    app.config.from_object(config[config_name])
    
    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    migrate = Migrate(app, db)
    
    # Create upload folder
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Register blueprints
    from routes.auth import auth_bp
    from routes.main import main_bp
    from routes.inventory import inventory_bp
    from routes.production import production_bp
    from routes.orders import orders_bp
    from routes.employees import employees_bp
    from routes.reports import reports_bp
    from routes.admin import admin_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(inventory_bp, url_prefix='/inventory')
    app.register_blueprint(production_bp, url_prefix='/production')
    app.register_blueprint(orders_bp, url_prefix='/orders')
    app.register_blueprint(employees_bp, url_prefix='/employees')
    app.register_blueprint(reports_bp, url_prefix='/reports')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    
    # Error handlers
    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return render_template('errors/500.html'), 500
    
    # Template context processor
    @app.context_processor
    def inject_globals():
        return {
            'now': datetime.utcnow(),
            'current_year': datetime.utcnow().year
        }
    
    # Database initialization
    with app.app_context():
        db.create_all()
        initialize_default_data()
    
    return app


def initialize_default_data():
    """Create default admin user and sample data"""
    from models import User, Supplier, RawMaterial, Product
    from config import Config
    
    # Create default admin user
    admin = User.query.filter_by(email=Config.DEFAULT_ADMIN_EMAIL).first()
    if not admin:
        admin = User(
            username='admin',
            email=Config.DEFAULT_ADMIN_EMAIL,
            role='admin',
            language='en'
        )
        admin.set_password(Config.DEFAULT_ADMIN_PASSWORD)
        db.session.add(admin)
        
        try:
            db.session.commit()
            print(f"✓ Default admin created: {Config.DEFAULT_ADMIN_EMAIL} / {Config.DEFAULT_ADMIN_PASSWORD}")
        except Exception as e:
            db.session.rollback()
            print(f"Error creating admin: {str(e)}")
    
    # Create sample suppliers if none exist
    if Supplier.query.count() == 0:
        suppliers = [
            Supplier(name='Global Chemicals Ltd', contact_person='John Smith', 
                    email='john@globalchem.com', phone='+1234567890'),
            Supplier(name='Fragrances International', contact_person='Sarah Johnson', 
                    email='sarah@fragrances.com', phone='+1234567891'),
            Supplier(name='Packaging Solutions', contact_person='Mike Brown', 
                    email='mike@packaging.com', phone='+1234567892')
        ]
        for supplier in suppliers:
            db.session.add(supplier)
        
        try:
            db.session.commit()
            print(f"✓ Sample suppliers created")
        except Exception as e:
            db.session.rollback()
            print(f"Error creating suppliers: {str(e)}")


if __name__ == '__main__':
    app = create_app(os.getenv('FLASK_ENV', 'development'))
    app.run(host='0.0.0.0', port=5000, debug=True)
