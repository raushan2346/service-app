import os
from flask import Flask, request, jsonify, session, send_from_directory, send_file
from flask_cors import CORS
from flask_session import Session
import sqlite3
import hashlib
import base64
from datetime import datetime, timedelta
import traceback

app = Flask(__name__)

# Use environment variables for configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-this')
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() == 'true'

UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Configure CORS for production
ALLOWED_ORIGINS = os.environ.get('ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000').split(',')
Session(app)
CORS(app, supports_credentials=True, origins=ALLOWED_ORIGINS)

# ... (rest of your app.py code remains the same)

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def init_db():
    conn = sqlite3.connect('serviceapp.db')
    c = conn.cursor()
    
    # Users table
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT NOT NULL,
        password TEXT NOT NULL,
        role TEXT CHECK(role IN ('customer', 'company', 'admin')) NOT NULL,
        city TEXT,
        id_verified TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    # Companies table
    c.execute('''CREATE TABLE IF NOT EXISTS companies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER UNIQUE NOT NULL,
        company_name TEXT NOT NULL,
        description TEXT,
        contact_phone TEXT,
        contact_email TEXT,
        city TEXT,
        cert_verified TEXT DEFAULT 'pending',
        is_verified INTEGER DEFAULT 1,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')
    
    # Company Bank Accounts
    c.execute('''CREATE TABLE IF NOT EXISTS company_bank_accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL,
        bank_name TEXT NOT NULL,
        account_name TEXT NOT NULL,
        account_number TEXT NOT NULL,
        upi_id TEXT,
        is_default INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (company_id) REFERENCES companies (id)
    )''')
    
    # Services table
    c.execute('''CREATE TABLE IF NOT EXISTS services (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER NOT NULL,
        service_name TEXT NOT NULL,
        description TEXT,
        service_city TEXT,
        is_active INTEGER DEFAULT 1,
        FOREIGN KEY (company_id) REFERENCES companies (id)
    )''')
    
    # Service subcategories
    c.execute('''CREATE TABLE IF NOT EXISTS service_categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        service_id INTEGER NOT NULL,
        sub_category TEXT NOT NULL,
        base_price TEXT NOT NULL,
        FOREIGN KEY (service_id) REFERENCES services (id) ON DELETE CASCADE
    )''')
    
    # Bookings table
    c.execute('''CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        booking_number TEXT UNIQUE,
        customer_id INTEGER NOT NULL,
        company_id INTEGER NOT NULL,
        selected_bank_account_id INTEGER,
        service_id INTEGER NOT NULL,
        sub_category_id INTEGER,
        sub_category_name TEXT,
        original_price TEXT,
        proposed_date TEXT,
        proposed_time TEXT,
        company_suggested_date TEXT,
        company_suggested_time TEXT,
        customer_suggested_date TEXT,
        customer_suggested_time TEXT,
        agreed_date TEXT,
        agreed_time TEXT,
        quoted_price TEXT,
        final_price TEXT,
        quote_notes TEXT,
        materials_used TEXT,
        work_duration_days INTEGER,
        advance_percentage INTEGER,
        advance_amount TEXT,
        pending_amount TEXT,
        advance_paid_amount TEXT,
        advance_paid_receipt TEXT,
        advance_paid_receipt_number TEXT,
        advance_paid_status TEXT DEFAULT 'pending',
        final_payment_receipt TEXT,
        final_payment_receipt_number TEXT,
        final_payment_status TEXT DEFAULT 'pending',
        payment_status TEXT DEFAULT 'pending',
        status TEXT DEFAULT 'pending_company_approval',
        rejection_reason TEXT,
        assigned_person_name TEXT,
        assigned_person_phone TEXT,
        work_start_date TEXT,
        work_end_date TEXT,
        customer_name TEXT,
        customer_phone TEXT,
        customer_email TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES users (id),
        FOREIGN KEY (company_id) REFERENCES companies (id),
        FOREIGN KEY (selected_bank_account_id) REFERENCES company_bank_accounts (id),
        FOREIGN KEY (service_id) REFERENCES services (id)
    )''')
    
    # Quotes table
    c.execute('''CREATE TABLE IF NOT EXISTS quotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        booking_id INTEGER NOT NULL,
        quote_number TEXT UNIQUE,
        proposed_price TEXT,
        materials_used TEXT,
        work_duration_days INTEGER,
        advance_percentage INTEGER,
        company_notes TEXT,
        customer_feedback TEXT,
        created_by TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (booking_id) REFERENCES bookings (id)
    )''')
    
    # Work logs
    c.execute('''CREATE TABLE IF NOT EXISTS work_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        booking_id INTEGER NOT NULL,
        status_from TEXT,
        status_to TEXT,
        notes TEXT,
        updated_by TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (booking_id) REFERENCES bookings (id)
    )''')
    
    # Verifications table
    c.execute('''CREATE TABLE IF NOT EXISTS verifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        type TEXT NOT NULL,
        document_url TEXT NOT NULL,
        status TEXT DEFAULT 'pending',
        submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        verified_at TIMESTAMP,
        verified_by INTEGER,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )''')
    
    # Create admin user
    c.execute("SELECT id FROM users WHERE email = 'admin@service.com'")
    if not c.fetchone():
        hashed = hash_password('admin123')
        c.execute("INSERT INTO users (name, email, phone, password, role, id_verified) VALUES (?,?,?,?,?,?)",
                  ('System Admin', 'admin@service.com', '0000000000', hashed, 'admin', 'verified'))
        print("✅ Admin created: admin@service.com / admin123")
    
    # Create sample company if none exists
    c.execute("SELECT id FROM companies LIMIT 1")
    if not c.fetchone():
        hashed = hash_password('company123')
        c.execute("INSERT INTO users (name, email, phone, password, role, city, id_verified) VALUES (?,?,?,?,?,?,?)",
                  ('Sample Company', 'company@example.com', '9876543210', hashed, 'company', 'Mumbai', 'verified'))
        user_id = c.lastrowid
        
        c.execute("""INSERT INTO companies (user_id, company_name, description, contact_phone, contact_email, city, cert_verified) 
                   VALUES (?,?,?,?,?,?,?)""",
                  (user_id, 'Sample Company', 'We provide quality services at affordable prices', 
                   '9876543210', 'company@example.com', 'Mumbai', 'verified'))
        company_id = c.lastrowid
        
        c.execute("""INSERT INTO company_bank_accounts (company_id, bank_name, account_name, account_number, upi_id, is_default) 
                   VALUES (?,?,?,?,?,?)""",
                  (company_id, 'Sample Bank', 'Sample Company', '1234567890', 'company@upi', 1))
        
        c.execute("""INSERT INTO services (company_id, service_name, description, service_city) 
                   VALUES (?,?,?,?)""",
                  (company_id, 'Plumbing Services', 'Expert plumbing services for your home', 'Mumbai'))
        service_id = c.lastrowid
        
        c.execute("""INSERT INTO service_categories (service_id, sub_category, base_price) 
                   VALUES (?,?,?)""",
                  (service_id, 'Pipe Repair', '500'))
        c.execute("""INSERT INTO service_categories (service_id, sub_category, base_price) 
                   VALUES (?,?,?)""",
                  (service_id, 'Tap Installation', '300'))
        c.execute("""INSERT INTO service_categories (service_id, sub_category, base_price) 
                   VALUES (?,?,?)""",
                  (service_id, 'Drain Cleaning', '700'))
        
        c.execute("""INSERT INTO services (company_id, service_name, description, service_city) 
                   VALUES (?,?,?,?)""",
                  (company_id, 'Electrical Services', 'Professional electrical services', 'Mumbai'))
        service_id = c.lastrowid
        
        c.execute("""INSERT INTO service_categories (service_id, sub_category, base_price) 
                   VALUES (?,?,?)""",
                  (service_id, 'Wiring', '1000'))
        c.execute("""INSERT INTO service_categories (service_id, sub_category, base_price) 
                   VALUES (?,?,?)""",
                  (service_id, 'Fan Installation', '400'))
        c.execute("""INSERT INTO service_categories (service_id, sub_category, base_price) 
                   VALUES (?,?,?)""",
                  (service_id, 'Switch Repair', '250'))
        
        print("✅ Sample company created: company@example.com / company123")
    
    conn.commit()
    conn.close()
    print("✅ Database initialized")

init_db()

def get_company_id(user_id):
    conn = sqlite3.connect('serviceapp.db')
    c = conn.cursor()
    c.execute("SELECT id FROM companies WHERE user_id = ?", (user_id,))
    r = c.fetchone()
    conn.close()
    return r[0] if r else None

def generate_booking_number():
    return f"BK-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"

def generate_quote_number():
    return f"QT-{datetime.now().strftime('%Y%m%d')}-{datetime.now().strftime('%H%M%S')}"

def add_work_log(booking_id, status_from, status_to, notes, updated_by):
    conn = sqlite3.connect('serviceapp.db')
    c = conn.cursor()
    c.execute("INSERT INTO work_logs (booking_id, status_from, status_to, notes, updated_by) VALUES (?,?,?,?,?)",
              (booking_id, status_from, status_to, notes, updated_by))
    conn.commit()
    conn.close()

@app.route('/api/upload-receipt', methods=['POST'])
def upload_receipt():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        data = request.json
        image_data = data.get('image', '')
        
        if not image_data:
            return jsonify({'error': 'No image data provided'}), 400
        
        if ',' in image_data:
            image_data = image_data.split(',')[1]
        
        image_bytes = base64.b64decode(image_data)
        
        filename = f"receipt_{session['user_id']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        with open(filepath, 'wb') as f:
            f.write(image_bytes)
        
        image_url = f"/uploads/{filename}"
        
        return jsonify({'success': True, 'receipt_url': image_url})
    except Exception as e:
        print(f"Error uploading: {e}")
        return jsonify({'error': str(e)}), 400

@app.route('/uploads/<filename>')
def serve_upload(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route('/api/download-receipt/<filename>', methods=['GET'])
def download_receipt(filename):
    """Download receipt file"""
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        if os.path.exists(filepath):
            return send_file(filepath, as_attachment=True, download_name=filename)
        return jsonify({'error': 'File not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/test', methods=['GET'])
def test():
    return jsonify({'status': 'ok', 'message': 'Backend working'})

@app.route('/api/register', methods=['POST'])
def register():
    try:
        data = request.json
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        # Check if email already exists
        c.execute("SELECT id FROM users WHERE email = ?", (data['email'],))
        if c.fetchone():
            conn.close()
            return jsonify({'error': 'Email already registered'}), 400
        
        hashed = hash_password(data['password'])
        
        # Insert user with id_verified column
        c.execute("INSERT INTO users (name, email, phone, password, role, city, id_verified) VALUES (?,?,?,?,?,?,?)",
                  (data['name'], data['email'], data['phone'], hashed, data['role'], data.get('city', ''), 'pending'))
        user_id = c.lastrowid
        
        if data['role'] == 'company':
            c.execute("""INSERT INTO companies (user_id, company_name, description, contact_phone, contact_email, city, cert_verified) 
                       VALUES (?,?,?,?,?,?,?)""",
                      (user_id, data['name'], data.get('description', ''), 
                       data.get('contact_phone', data['phone']), data['email'], data.get('city', ''), 'pending'))
        
        conn.commit()
        conn.close()
        
        session['user_id'] = user_id
        session['role'] = data['role']
        session['name'] = data['name']
        
        return jsonify({'success': True, 'user': {'id': user_id, 'name': data['name'], 'email': data['email'], 'role': data['role']}})
    except Exception as e:
        print(f"Registration error: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 400

@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.json
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        hashed = hash_password(data['password'])
        c.execute("SELECT id, name, email, role FROM users WHERE email = ? AND password = ?", (data['email'], hashed))
        user = c.fetchone()
        conn.close()
        
        if user:
            session.clear()
            session['user_id'] = user[0]
            session['role'] = user[3]
            session['name'] = user[1]
            session.permanent = True
            
            return jsonify({'success': True, 'user': {'id': user[0], 'name': user[1], 'email': user[2], 'role': user[3]}})
        return jsonify({'error': 'Invalid credentials'}), 401
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True})

@app.route('/api/check-session', methods=['GET'])
def check_session():
    if 'user_id' in session:
        return jsonify({'logged_in': True, 'role': session.get('role'), 'name': session.get('name')})
    return jsonify({'logged_in': False})

@app.route('/api/profile', methods=['GET'])
def get_profile():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        c.execute("SELECT id, name, email, phone, city, role FROM users WHERE id = ?", (session['user_id'],))
        user = c.fetchone()
        conn.close()
        
        if user:
            return jsonify({
                'id': user[0], 'name': user[1], 'email': user[2],
                'phone': user[3], 'city': user[4] or '', 'role': user[5]
            })
        return jsonify({'error': 'User not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/profile/update', methods=['PUT'])
def update_profile():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        
        data = request.json
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        updates = []
        params = []
        
        if 'name' in data:
            updates.append("name = ?")
            params.append(data['name'])
        if 'phone' in data:
            updates.append("phone = ?")
            params.append(data['phone'])
        if 'city' in data:
            updates.append("city = ?")
            params.append(data['city'])
        if 'description' in data and session.get('role') == 'company':
            company_id = get_company_id(session['user_id'])
            if company_id:
                c.execute("UPDATE companies SET description = ? WHERE id = ?", (data['description'], company_id))
        
        if updates:
            params.append(session['user_id'])
            c.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Profile updated successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/reset-password', methods=['POST'])
def reset_password():
    try:
        data = request.json
        email = data.get('email')
        new_password = data.get('new_password')
        
        if not email or not new_password:
            return jsonify({'error': 'Email and new password required'}), 400
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        hashed = hash_password(new_password)
        c.execute("UPDATE users SET password = ? WHERE email = ?", (hashed, email))
        
        if c.rowcount == 0:
            conn.close()
            return jsonify({'error': 'User not found'}), 404
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Password reset successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/change-password', methods=['POST'])
def change_password():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        data = request.json
        current_password = data.get('current_password')
        new_password = data.get('new_password')
        
        if not current_password or not new_password:
            return jsonify({'error': 'Current and new password required'}), 400
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        hashed_current = hash_password(current_password)
        c.execute("SELECT id FROM users WHERE id = ? AND password = ?", (session['user_id'], hashed_current))
        if not c.fetchone():
            conn.close()
            return jsonify({'error': 'Current password is incorrect'}), 401
        
        hashed_new = hash_password(new_password)
        c.execute("UPDATE users SET password = ? WHERE id = ?", (hashed_new, session['user_id']))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Password changed successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/upload-id-proof', methods=['POST'])
def upload_id_proof():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        if session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can upload ID proof'}), 401
        
        data = request.json
        image_data = data.get('image', '')
        
        if not image_data:
            return jsonify({'error': 'No image data provided'}), 400
        
        if ',' in image_data:
            image_data = image_data.split(',')[1]
        
        image_bytes = base64.b64decode(image_data)
        
        filename = f"idproof_{session['user_id']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        with open(filepath, 'wb') as f:
            f.write(image_bytes)
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id FROM verifications WHERE user_id = ? AND type = 'id_proof'", (session['user_id'],))
        existing = c.fetchone()
        
        if existing:
            c.execute("UPDATE verifications SET document_url = ?, status = 'pending', submitted_at = CURRENT_TIMESTAMP WHERE user_id = ? AND type = 'id_proof'", 
                      (filename, session['user_id']))
        else:
            c.execute("INSERT INTO verifications (user_id, type, document_url, status) VALUES (?, ?, ?, 'pending')", 
                      (session['user_id'], 'id_proof', filename))
        
        c.execute("UPDATE users SET id_verified = 'pending' WHERE id = ?", (session['user_id'],))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'ID Proof submitted for verification', 'file_url': f"/uploads/{filename}"})
    except Exception as e:
        print(f"Error uploading ID proof: {e}")
        return jsonify({'error': str(e)}), 400

@app.route('/api/upload-reg-certificate', methods=['POST'])
def upload_reg_certificate():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        if session.get('role') != 'company':
            return jsonify({'error': 'Only companies can upload registration certificate'}), 401
        
        data = request.json
        image_data = data.get('image', '')
        
        if not image_data:
            return jsonify({'error': 'No image data provided'}), 400
        
        if ',' in image_data:
            image_data = image_data.split(',')[1]
        
        image_bytes = base64.b64decode(image_data)
        
        filename = f"cert_{session['user_id']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        with open(filepath, 'wb') as f:
            f.write(image_bytes)
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id FROM verifications WHERE user_id = ? AND type = 'reg_cert'", (session['user_id'],))
        existing = c.fetchone()
        
        if existing:
            c.execute("UPDATE verifications SET document_url = ?, status = 'pending', submitted_at = CURRENT_TIMESTAMP WHERE user_id = ? AND type = 'reg_cert'", 
                      (filename, session['user_id']))
        else:
            c.execute("INSERT INTO verifications (user_id, type, document_url, status) VALUES (?, ?, ?, 'pending')", 
                      (session['user_id'], 'reg_cert', filename))
        
        company_id = get_company_id(session['user_id'])
        if company_id:
            c.execute("UPDATE companies SET cert_verified = 'pending' WHERE id = ?", (company_id,))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Registration Certificate submitted for verification', 'file_url': f"/uploads/{filename}"})
    except Exception as e:
        print(f"Error uploading certificate: {e}")
        return jsonify({'error': str(e)}), 400

@app.route('/api/verification-status', methods=['GET'])
def verification_status():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id_verified FROM users WHERE id = ?", (session['user_id'],))
        result = c.fetchone()
        id_verified = result[0] if result else 'pending'
        
        conn.close()
        
        return jsonify({'id_verified': id_verified})
    except Exception as e:
        return jsonify({'id_verified': 'pending'})

@app.route('/api/cert-verification-status', methods=['GET'])
def cert_verification_status():
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        company_id = get_company_id(session['user_id'])
        if not company_id:
            return jsonify({'cert_verified': 'none'})
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT cert_verified FROM companies WHERE id = ?", (company_id,))
        result = c.fetchone()
        cert_verified = result[0] if result else 'pending'
        
        conn.close()
        
        return jsonify({'cert_verified': cert_verified})
    except Exception as e:
        return jsonify({'cert_verified': 'pending'})

@app.route('/api/bank-accounts', methods=['GET'])
def get_bank_accounts():
    try:
        if 'user_id' not in session:
            return jsonify([])
        
        booking_id = request.args.get('booking_id', '')
        
        if session.get('role') == 'customer' and booking_id:
            conn = sqlite3.connect('serviceapp.db')
            c = conn.cursor()
            c.execute("SELECT company_id FROM bookings WHERE id = ? AND customer_id = ?", (booking_id, session['user_id']))
            booking = c.fetchone()
            conn.close()
            
            if booking:
                company_id = booking[0]
                conn = sqlite3.connect('serviceapp.db')
                c = conn.cursor()
                c.execute("""SELECT id, bank_name, account_name, account_number, upi_id, is_default 
                             FROM company_bank_accounts WHERE company_id = ? ORDER BY is_default DESC, id ASC""", (company_id,))
                accounts = c.fetchall()
                conn.close()
                
                accounts_list = []
                for acc in accounts:
                    accounts_list.append({
                        'id': acc[0], 'bank_name': acc[1], 'account_name': acc[2],
                        'account_number': acc[3], 'upi_id': acc[4] or '', 'is_default': acc[5]
                    })
                return jsonify(accounts_list)
        
        elif session.get('role') == 'company':
            company_id = get_company_id(session['user_id'])
            if not company_id:
                return jsonify([])
            
            conn = sqlite3.connect('serviceapp.db')
            c = conn.cursor()
            c.execute("""SELECT id, bank_name, account_name, account_number, upi_id, is_default 
                         FROM company_bank_accounts WHERE company_id = ? ORDER BY is_default DESC, id ASC""", (company_id,))
            accounts = c.fetchall()
            conn.close()
            
            accounts_list = []
            for acc in accounts:
                accounts_list.append({
                    'id': acc[0], 'bank_name': acc[1], 'account_name': acc[2],
                    'account_number': acc[3], 'upi_id': acc[4] or '', 'is_default': acc[5]
                })
            return jsonify(accounts_list)
        
        return jsonify([])
    except Exception as e:
        print(f"Error in get_bank_accounts: {e}")
        return jsonify([])

@app.route('/api/bank-accounts', methods=['POST'])
def add_bank_account():
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can add bank accounts'}), 401
        
        data = request.json
        company_id = get_company_id(session['user_id'])
        
        if not company_id:
            return jsonify({'error': 'Company not found'}), 404
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        is_default = data.get('is_default', 0)
        if is_default:
            c.execute("UPDATE company_bank_accounts SET is_default = 0 WHERE company_id = ?", (company_id,))
        
        c.execute("""INSERT INTO company_bank_accounts (company_id, bank_name, account_name, account_number, upi_id, is_default) 
                     VALUES (?,?,?,?,?,?)""",
                  (company_id, data['bank_name'], data['account_name'], 
                   data['account_number'], data.get('upi_id', ''), is_default))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Bank account added successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bank-accounts/<int:account_id>/set-default', methods=['POST'])
def set_default_account(account_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can set default account'}), 401
        
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id FROM company_bank_accounts WHERE id = ? AND company_id = ?", (account_id, company_id))
        if not c.fetchone():
            conn.close()
            return jsonify({'error': 'Bank account not found'}), 404
        
        c.execute("UPDATE company_bank_accounts SET is_default = 0 WHERE company_id = ?", (company_id,))
        c.execute("UPDATE company_bank_accounts SET is_default = 1 WHERE id = ?", (account_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Default bank account set successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bank-accounts/<int:account_id>', methods=['DELETE'])
def delete_bank_account(account_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can delete bank accounts'}), 401
        
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id FROM company_bank_accounts WHERE id = ? AND company_id = ?", (account_id, company_id))
        if not c.fetchone():
            conn.close()
            return jsonify({'error': 'Bank account not found'}), 404
        
        c.execute("DELETE FROM company_bank_accounts WHERE id = ?", (account_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Bank account deleted successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/services', methods=['POST'])
def add_service():
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Please login as company'}), 401
        
        data = request.json
        company_id = get_company_id(session['user_id'])
        
        if not company_id:
            return jsonify({'error': 'Company profile not found'}), 404
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("INSERT INTO services (company_id, service_name, description, service_city) VALUES (?,?,?,?)",
                  (company_id, data['service_name'], data.get('description', ''), data.get('service_city', '')))
        service_id = c.lastrowid
        
        for subcat in data.get('subcategories', []):
            c.execute("INSERT INTO service_categories (service_id, sub_category, base_price) VALUES (?,?,?)",
                      (service_id, subcat['name'], subcat['price']))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Service added!', 'service_id': service_id})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/my-services', methods=['GET'])
def get_my_services():
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify([])
        
        company_id = get_company_id(session['user_id'])
        if not company_id:
            return jsonify([])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        c.execute("SELECT id, service_name, description, service_city FROM services WHERE company_id = ? AND is_active = 1", (company_id,))
        services = c.fetchall()
        
        result = []
        for s in services:
            c.execute("SELECT id, sub_category, base_price FROM service_categories WHERE service_id = ?", (s[0],))
            subcats = c.fetchall()
            result.append({
                'id': s[0], 'service_name': s[1], 'description': s[2] or '',
                'service_city': s[3] or '',
                'subcategories': [{'id': sc[0], 'name': sc[1], 'price': sc[2]} for sc in subcats]
            })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        return jsonify([])

@app.route('/api/services/<int:service_id>', methods=['PUT'])
def update_service(service_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Please login as company'}), 401
        
        data = request.json
        company_id = get_company_id(session['user_id'])
        
        if not company_id:
            return jsonify({'error': 'Company profile not found'}), 404
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        # Verify service belongs to company
        c.execute("SELECT id FROM services WHERE id = ? AND company_id = ?", (service_id, company_id))
        if not c.fetchone():
            conn.close()
            return jsonify({'error': 'Service not found'}), 404
        
        # Update service
        c.execute("""UPDATE services SET 
                     service_name = ?, 
                     description = ?, 
                     service_city = ?, 
                     is_active = ? 
                     WHERE id = ?""",
                  (data['service_name'], data.get('description', ''), data.get('service_city', ''), 
                   1 if data.get('is_active', True) else 0, service_id))
        
        # Delete existing subcategories and insert new ones
        c.execute("DELETE FROM service_categories WHERE service_id = ?", (service_id,))
        for subcat in data.get('subcategories', []):
            c.execute("INSERT INTO service_categories (service_id, sub_category, base_price) VALUES (?,?,?)",
                      (service_id, subcat['name'], subcat['price']))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Service updated successfully'})
    except Exception as e:
        print(f"Error updating service: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 400

@app.route('/api/services/<int:service_id>', methods=['DELETE'])
def delete_service(service_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Please login as company'}), 401
        
        company_id = get_company_id(session['user_id'])
        
        if not company_id:
            return jsonify({'error': 'Company profile not found'}), 404
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        # Verify service belongs to company
        c.execute("SELECT id FROM services WHERE id = ? AND company_id = ?", (service_id, company_id))
        if not c.fetchone():
            conn.close()
            return jsonify({'error': 'Service not found'}), 404
        
        # Soft delete - set is_active to 0
        c.execute("UPDATE services SET is_active = 0 WHERE id = ?", (service_id,))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Service deleted successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/search', methods=['GET'])
def search_services():
    try:
        service = request.args.get('service', '')
        location = request.args.get('location', '')
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        query = """SELECT s.id, s.service_name, s.description, s.service_city,
                          c.id as company_id, c.company_name, c.contact_phone, c.contact_email,
                          u.name
                   FROM services s
                   JOIN companies c ON s.company_id = c.id
                   JOIN users u ON c.user_id = u.id
                   WHERE s.is_active = 1"""
        params = []
        
        if service:
            query += " AND s.service_name LIKE ?"
            params.append(f'%{service}%')
        if location:
            query += " AND s.service_city LIKE ?"
            params.append(f'%{location}%')
        
        c.execute(query, params)
        results = c.fetchall()
        
        services_list = []
        for r in results:
            c.execute("SELECT id, sub_category, base_price FROM service_categories WHERE service_id = ?", (r[0],))
            subcats = c.fetchall()
            services_list.append({
                'id': r[0], 'service_name': r[1], 'description': r[2] or '',
                'service_city': r[3] or 'Not specified',
                'company_id': r[4], 'company_name': r[5],
                'contact_phone': r[6] or 'Not provided',
                'contact_email': r[7] or 'Not provided',
                'subcategories': [{'id': sc[0], 'name': sc[1], 'price': sc[2]} for sc in subcats]
            })
        
        conn.close()
        return jsonify(services_list)
    except Exception as e:
        return jsonify([])

@app.route('/api/bookings', methods=['POST'])
def create_booking():
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Please login as customer'}), 401
        
        data = request.json
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT name, email, phone FROM users WHERE id = ?", (session['user_id'],))
        customer = c.fetchone()
        
        c.execute("SELECT sub_category, base_price FROM service_categories WHERE id = ?", (data['sub_category_id'],))
        subcat = c.fetchone()
        
        booking_number = generate_booking_number()
        
        c.execute("""INSERT INTO bookings 
                     (booking_number, customer_id, company_id, service_id, sub_category_id, sub_category_name, 
                      original_price, proposed_date, proposed_time, status,
                      customer_name, customer_phone, customer_email)
                     VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                  (booking_number, session['user_id'], data['company_id'], data['service_id'], 
                   data['sub_category_id'], subcat[0], subcat[1],
                   data['proposed_date'], data.get('proposed_time', ''), 'pending_company_approval',
                   customer[0], customer[2], customer[1]))
        
        booking_id = c.lastrowid
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Booking request sent! Waiting for company approval.', 
                       'booking_id': booking_id, 'booking_number': booking_number})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/approve-time', methods=['POST'])
def approve_time(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can approve time'}), 401
        
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status, proposed_date, proposed_time FROM bookings WHERE id = ? AND company_id = ?", 
                 (booking_id, company_id))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[0] != 'pending_company_approval':
            return jsonify({'error': f'Cannot approve. Current status: {booking[0]}'}), 400
        
        c.execute("""UPDATE bookings SET agreed_date = ?, agreed_time = ?, status = 'time_agreed', 
                     updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                  (booking[1], booking[2], booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'time_agreed', f'Company approved time: {booking[1]} {booking[2]}', session['name'])
        
        return jsonify({'success': True, 'message': 'Time approved! Ready for quotation.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/suggest-time', methods=['POST'])
def suggest_time(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can suggest time'}), 401
        
        data = request.json
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status FROM bookings WHERE id = ? AND company_id = ?", (booking_id, company_id))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        c.execute("""UPDATE bookings SET company_suggested_date = ?, company_suggested_time = ?, 
                     status = 'company_suggested_time', updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                  (data['suggested_date'], data.get('suggested_time', ''), booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'company_suggested_time', f'Company suggested: {data["suggested_date"]} {data.get("suggested_time", "")}', session['name'])
        
        return jsonify({'success': True, 'message': 'Alternative time suggested! Waiting for customer response.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/accept-suggested-time', methods=['POST'])
def accept_suggested_time(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can accept time suggestions'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status, company_suggested_date, company_suggested_time FROM bookings WHERE id = ? AND customer_id = ?", 
                 (booking_id, session['user_id']))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        c.execute("""UPDATE bookings SET agreed_date = ?, agreed_time = ?, status = 'time_agreed', 
                     updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                  (booking[1], booking[2], booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'time_agreed', f'Customer accepted suggested time: {booking[1]} {booking[2]}', session['name'])
        
        return jsonify({'success': True, 'message': 'Time accepted! Ready for quotation.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/customer-suggest-time', methods=['POST'])
def customer_suggest_time(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can suggest time'}), 401
        
        data = request.json
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status FROM bookings WHERE id = ? AND customer_id = ?", (booking_id, session['user_id']))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        c.execute("""UPDATE bookings SET customer_suggested_date = ?, customer_suggested_time = ?, 
                     status = 'customer_suggested_time', updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                  (data['suggested_date'], data.get('suggested_time', ''), booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'customer_suggested_time', f'Customer suggested: {data["suggested_date"]} {data.get("suggested_time", "")}', session['name'])
        
        return jsonify({'success': True, 'message': 'Alternative time suggested! Waiting for company response.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/reject', methods=['POST'])
def reject_booking(booking_id):
    try:
        if 'user_id' not in session:
            return jsonify({'error': 'Please login'}), 401
        
        data = request.json
        reason = data.get('reason', 'No reason provided')
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        if session['role'] == 'customer':
            c.execute("SELECT status FROM bookings WHERE id = ? AND customer_id = ?", (booking_id, session['user_id']))
        else:
            company_id = get_company_id(session['user_id'])
            c.execute("SELECT status FROM bookings WHERE id = ? AND company_id = ?", (booking_id, company_id))
        
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        c.execute("""UPDATE bookings SET status = 'rejected', rejection_reason = ?, updated_at = CURRENT_TIMESTAMP 
                     WHERE id = ?""", (reason, booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'rejected', f'Booking rejected. Reason: {reason}', session['name'])
        
        return jsonify({'success': True, 'message': 'Booking rejected.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/provide-quote', methods=['POST'])
def provide_quote(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can provide quotes'}), 401
        
        data = request.json
        
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status, original_price FROM bookings WHERE id = ? AND company_id = ?", (booking_id, company_id))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        quoted_price = data.get('quoted_price')
        advance_percentage = data.get('advance_percentage', 0)
        
        if not quoted_price:
            return jsonify({'error': 'Price is required'}), 400
        
        try:
            quoted_price_float = float(quoted_price)
            advance_percentage_int = int(advance_percentage)
            advance_amount = str(round(quoted_price_float * advance_percentage_int / 100, 2))
            pending_amount = str(round(quoted_price_float - float(advance_amount), 2))
        except:
            advance_amount = '0'
            pending_amount = quoted_price
        
        quote_number = generate_quote_number()
        
        c.execute("""INSERT INTO quotes (booking_id, quote_number, proposed_price, materials_used, work_duration_days, 
                     advance_percentage, company_notes, created_by, status)
                     VALUES (?,?,?,?,?,?,?,?,?)""",
                  (booking_id, quote_number, quoted_price, data.get('materials_used', ''), 
                   data.get('work_duration_days', 1), advance_percentage, data.get('notes', ''), 
                   session.get('name', 'Company'), 'pending_customer'))
        
        c.execute("""UPDATE bookings SET 
                     quoted_price = ?, 
                     final_price = ?, 
                     quote_notes = ?, 
                     materials_used = ?,
                     work_duration_days = ?, 
                     advance_percentage = ?, 
                     advance_amount = ?, 
                     pending_amount = ?,
                     status = 'quote_provided', 
                     updated_at = CURRENT_TIMESTAMP 
                     WHERE id = ?""",
                  (quoted_price, quoted_price, data.get('notes', ''), data.get('materials_used', ''),
                   data.get('work_duration_days', 1), advance_percentage, advance_amount, pending_amount, booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'quote_provided', f'Quote: ₹{quoted_price}, Advance: {advance_percentage}% (₹{advance_amount})', session.get('name', 'Company'))
        
        return jsonify({'success': True, 'message': 'Quote provided! Waiting for customer decision.',
                       'quote_details': {'price': quoted_price, 'advance_percentage': advance_percentage, 
                                       'advance_amount': advance_amount, 'pending_amount': pending_amount}})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/accept-quote', methods=['POST'])
def accept_quote(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can accept quotes'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status, quoted_price, advance_amount, pending_amount FROM bookings WHERE id = ? AND customer_id = ?", 
                 (booking_id, session['user_id']))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[0] != 'quote_provided':
            return jsonify({'error': f'Cannot accept quote. Current status: {booking[0]}'}), 400
        
        c.execute("""UPDATE bookings SET status = 'awaiting_advance_payment', 
                     updated_at = CURRENT_TIMESTAMP WHERE id = ?""", (booking_id,))
        
        c.execute("UPDATE quotes SET status = 'accepted' WHERE booking_id = ? AND status = 'pending_customer'", (booking_id,))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'awaiting_advance_payment', 
                    f'Quote accepted. Advance amount: ₹{booking[2]} (Pending: ₹{booking[3]})', session['name'])
        
        return jsonify({'success': True, 'message': f'Quote accepted! Please pay advance amount: ₹{booking[2]}',
                       'advance_amount': booking[2], 'pending_amount': booking[3]})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/reject-quote', methods=['POST'])
def reject_quote(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can reject quotes'}), 401
        
        data = request.json
        reason = data.get('reason', 'No reason provided')
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status FROM bookings WHERE id = ? AND customer_id = ?", (booking_id, session['user_id']))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[0] != 'quote_provided':
            return jsonify({'error': f'Cannot reject quote. Current status: {booking[0]}'}), 400
        
        c.execute("""UPDATE bookings SET status = 'quote_rejected', rejection_reason = ?, 
                     updated_at = CURRENT_TIMESTAMP WHERE id = ?""", (reason, booking_id))
        
        c.execute("UPDATE quotes SET status = 'rejected', customer_feedback = ? WHERE booking_id = ? AND status = 'pending_customer'", 
                  (reason, booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'quote_rejected', f'Quote rejected. Reason: {reason}', session['name'])
        
        return jsonify({'success': True, 'message': 'Quote rejected.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/pay-advance', methods=['POST'])
def pay_advance(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can pay advance'}), 401
        
        data = request.json
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id, status, advance_amount, pending_amount, company_id FROM bookings WHERE id = ? AND customer_id = ?", 
                 (booking_id, session['user_id']))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[1] != 'awaiting_advance_payment':
            return jsonify({'error': f'Cannot pay advance. Current status: {booking[1]}'}), 400
        
        receipt_number = data.get('receipt_number', '')
        receipt_url = data.get('receipt_url', '')
        
        if not receipt_number:
            return jsonify({'error': 'Please provide receipt/transaction number'}), 400
        
        if not receipt_url:
            return jsonify({'error': 'Please upload payment receipt image'}), 400
        
        selected_bank_id = data.get('selected_bank_id')
        
        c.execute("""UPDATE bookings SET 
                     advance_paid_amount = ?, 
                     advance_paid_receipt = ?,
                     advance_paid_receipt_number = ?,
                     advance_paid_status = 'paid', 
                     selected_bank_account_id = ?,
                     status = 'advance_paid', 
                     updated_at = CURRENT_TIMESTAMP 
                     WHERE id = ?""",
                  (booking[2], receipt_url, receipt_number, selected_bank_id, booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[1], 'advance_paid', f'Advance payment of ₹{booking[2]} received. Receipt: {receipt_number}', session['name'])
        
        return jsonify({'success': True, 'message': f'Advance payment of ₹{booking[2]} confirmed! Work will now start.',
                       'pending_amount': booking[3]})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/confirm-booking', methods=['POST'])
def confirm_booking(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can confirm bookings'}), 401
        
        data = request.json
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status, pending_amount FROM bookings WHERE id = ? AND company_id = ?", (booking_id, company_id))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[0] != 'advance_paid':
            return jsonify({'error': f'Cannot confirm. Current status: {booking[0]}'}), 400
        
        work_start_date = datetime.now().strftime('%Y-%m-%d')
        work_end_date = (datetime.now() + timedelta(days=data.get('work_duration_days', 1))).strftime('%Y-%m-%d')
        
        c.execute("""UPDATE bookings SET status = 'confirmed', assigned_person_name = ?, assigned_person_phone = ?,
                     work_start_date = ?, work_end_date = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?""",
                  (data.get('assigned_name', ''), data.get('assigned_phone', ''), work_start_date, work_end_date, booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'confirmed', 
                    f'Booking confirmed. Assigned to: {data.get("assigned_name", "TBD")}', session['name'])
        
        return jsonify({'success': True, 'message': 'Booking confirmed! Work will start soon.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/complete-work', methods=['POST'])
def complete_work(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'company':
            return jsonify({'error': 'Only companies can complete work'}), 401
        
        company_id = get_company_id(session['user_id'])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT status, pending_amount FROM bookings WHERE id = ? AND company_id = ?", (booking_id, company_id))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[0] != 'confirmed':
            return jsonify({'error': f'Cannot complete work. Current status: {booking[0]}'}), 400
        
        c.execute("UPDATE bookings SET status = 'work_completed', updated_at = CURRENT_TIMESTAMP WHERE id = ?", (booking_id,))
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[0], 'work_completed', f'Work completed. Pending payment: ₹{booking[1]}', session['name'])
        
        return jsonify({'success': True, 'message': f'Work completed! Please pay remaining amount: ₹{booking[1]}',
                       'pending_amount': booking[1]})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/bookings/<int:booking_id>/pay-pending', methods=['POST'])
def pay_pending(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'customer':
            return jsonify({'error': 'Only customers can pay'}), 401
        
        data = request.json
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT id, status, pending_amount FROM bookings WHERE id = ? AND customer_id = ?", 
                 (booking_id, session['user_id']))
        booking = c.fetchone()
        
        if not booking:
            return jsonify({'error': 'Booking not found'}), 404
        
        if booking[1] != 'work_completed':
            return jsonify({'error': f'Cannot pay pending amount. Current status: {booking[1]}'}), 400
        
        receipt_number = data.get('receipt_number', '')
        receipt_url = data.get('receipt_url', '')
        
        if not receipt_number:
            return jsonify({'error': 'Please provide receipt/transaction number'}), 400
        
        if not receipt_url:
            return jsonify({'error': 'Please upload payment receipt image'}), 400
        
        selected_bank_id = data.get('selected_bank_id')
        
        c.execute("""UPDATE bookings SET 
                     final_payment_receipt = ?,
                     final_payment_receipt_number = ?,
                     final_payment_status = 'paid', 
                     payment_status = 'completed', 
                     selected_bank_account_id = ?,
                     status = 'completed', 
                     updated_at = CURRENT_TIMESTAMP 
                     WHERE id = ?""",
                  (receipt_url, receipt_number, selected_bank_id, booking_id))
        
        conn.commit()
        conn.close()
        
        add_work_log(booking_id, booking[1], 'completed', f'Final payment of ₹{booking[2]} received. Receipt: {receipt_number}', session['name'])
        
        return jsonify({'success': True, 'message': 'Payment confirmed! Booking completed successfully.'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/my-bookings', methods=['GET'])
def get_my_bookings():
    try:
        if 'user_id' not in session:
            return jsonify([])
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        role = session['role']
        
        if role == 'customer':
            c.execute("""SELECT 
                        b.id, b.booking_number, b.status, 
                        b.proposed_date, b.proposed_time,
                        b.company_suggested_date, b.company_suggested_time,
                        b.customer_suggested_date, b.customer_suggested_time,
                        b.agreed_date, b.agreed_time,
                        b.original_price, b.quoted_price, b.final_price,
                        b.advance_percentage, b.advance_amount, b.pending_amount, b.advance_paid_status,
                        b.materials_used, b.work_duration_days,
                        b.sub_category_name, b.assigned_person_name, b.assigned_person_phone,
                        b.work_start_date, b.work_end_date,
                        b.rejection_reason, b.quote_notes,
                        b.advance_paid_receipt, b.final_payment_receipt,
                        s.service_name, comp.company_name, comp.contact_phone, comp.contact_email
                        FROM bookings b
                        JOIN services s ON b.service_id = s.id
                        JOIN companies comp ON b.company_id = comp.id
                        WHERE b.customer_id = ?
                        ORDER BY b.id DESC""", (session['user_id'],))
        else:
            company_id = get_company_id(session['user_id'])
            if not company_id:
                conn.close()
                return jsonify([])
            c.execute("""SELECT 
                        b.id, b.booking_number, b.status, 
                        b.proposed_date, b.proposed_time,
                        b.company_suggested_date, b.company_suggested_time,
                        b.customer_suggested_date, b.customer_suggested_time,
                        b.agreed_date, b.agreed_time,
                        b.original_price, b.quoted_price, b.final_price,
                        b.advance_percentage, b.advance_amount, b.pending_amount, b.advance_paid_status,
                        b.materials_used, b.work_duration_days,
                        b.sub_category_name, b.assigned_person_name, b.assigned_person_phone,
                        b.work_start_date, b.work_end_date,
                        b.rejection_reason, b.quote_notes,
                        b.advance_paid_receipt, b.final_payment_receipt,
                        s.service_name, b.customer_name, b.customer_phone, b.customer_email
                        FROM bookings b
                        JOIN services s ON b.service_id = s.id
                        WHERE b.company_id = ?
                        ORDER BY b.id DESC""", (company_id,))
        
        bookings = c.fetchall()
        
        result = []
        for b in bookings:
            if role == 'customer':
                result.append({
                    'id': b[0], 'booking_number': b[1], 'status': b[2],
                    'proposed_date': b[3], 'proposed_time': b[4],
                    'company_suggested_date': b[5], 'company_suggested_time': b[6],
                    'customer_suggested_date': b[7], 'customer_suggested_time': b[8],
                    'agreed_date': b[9], 'agreed_time': b[10],
                    'original_price': b[11], 'quoted_price': b[12], 'final_price': b[13] or b[12] or b[11],
                    'advance_percentage': b[14], 'advance_amount': b[15], 'pending_amount': b[16],
                    'advance_paid_status': b[17], 'materials_used': b[18] or '',
                    'work_duration_days': b[19], 'sub_category': b[20] or 'General',
                    'assigned_person': b[21] or '', 'assigned_phone': b[22] or '',
                    'work_start_date': b[23], 'work_end_date': b[24],
                    'rejection_reason': b[25] or '', 'quote_notes': b[26] or '',
                    'advance_receipt': b[27], 'final_receipt': b[28],
                    'service_name': b[29], 'company_name': b[30],
                    'contact_phone': b[31] or 'Not provided', 'contact_email': b[32] or 'Not provided'
                })
            else:
                result.append({
                    'id': b[0], 'booking_number': b[1], 'status': b[2],
                    'proposed_date': b[3], 'proposed_time': b[4],
                    'company_suggested_date': b[5], 'company_suggested_time': b[6],
                    'customer_suggested_date': b[7], 'customer_suggested_time': b[8],
                    'agreed_date': b[9], 'agreed_time': b[10],
                    'original_price': b[11], 'quoted_price': b[12], 'final_price': b[13] or b[12] or b[11],
                    'advance_percentage': b[14], 'advance_amount': b[15], 'pending_amount': b[16],
                    'advance_paid_status': b[17], 'materials_used': b[18] or '',
                    'work_duration_days': b[19], 'sub_category': b[20] or 'General',
                    'assigned_person': b[21] or '', 'assigned_phone': b[22] or '',
                    'work_start_date': b[23], 'work_end_date': b[24],
                    'rejection_reason': b[25] or '', 'quote_notes': b[26] or '',
                    'advance_receipt': b[27], 'final_receipt': b[28],
                    'service_name': b[29], 'customer_name': b[30],
                    'customer_phone': b[31] or 'Not provided', 'customer_email': b[32] or 'Not provided'
                })
        
        conn.close()
        return jsonify(result)
    except Exception as e:
        print(f"Error in get_my_bookings: {e}")
        return jsonify([])

# ============ ADMIN ENDPOINTS ============

@app.route('/api/admin/stats', methods=['GET'])
def admin_stats():
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT COUNT(*) FROM users WHERE role = 'customer'")
        total_customers = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM users WHERE role = 'company'")
        total_companies = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM services WHERE is_active = 1")
        total_services = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM bookings")
        total_bookings = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM bookings WHERE status = 'pending_company_approval'")
        pending_bookings = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM bookings WHERE status = 'confirmed'")
        confirmed_bookings = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM bookings WHERE status = 'completed'")
        completed_bookings = c.fetchone()[0]
        
        c.execute("SELECT COUNT(*) FROM bookings WHERE status = 'rejected'")
        cancelled_bookings = c.fetchone()[0]
        
        c.execute("SELECT SUM(CAST(final_price AS REAL)) FROM bookings WHERE status = 'completed'")
        total_revenue = c.fetchone()[0] or 0
        
        conn.close()
        
        return jsonify({
            'total_customers': total_customers,
            'total_companies': total_companies,
            'total_services': total_services,
            'total_bookings': total_bookings,
            'pending_bookings': pending_bookings,
            'confirmed_bookings': confirmed_bookings,
            'completed_bookings': completed_bookings,
            'cancelled_bookings': cancelled_bookings,
            'total_revenue': total_revenue
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/all-bookings', methods=['GET'])
def admin_all_bookings():
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        status = request.args.get('status', '')
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        query = """
            SELECT b.id, b.booking_number, b.status, b.created_at,
                   u.name as customer_name, u.email as customer_email, u.phone as customer_phone,
                   comp.company_name, comp.contact_phone as company_phone,
                   s.service_name, sc.sub_category,
                   b.original_price, b.quoted_price, b.final_price,
                   b.advance_amount, b.pending_amount, b.advance_paid_status,
                   b.proposed_date, b.proposed_time, b.agreed_date, b.agreed_time,
                   b.assigned_person_name, b.assigned_person_phone,
                   b.advance_paid_receipt, b.final_payment_receipt,
                   b.rejection_reason, b.quote_notes
            FROM bookings b
            JOIN users u ON b.customer_id = u.id
            JOIN companies comp ON b.company_id = comp.id
            JOIN services s ON b.service_id = s.id
            LEFT JOIN service_categories sc ON b.sub_category_id = sc.id
        """
        params = []
        if status:
            query += " WHERE b.status = ?"
            params.append(status)
        query += " ORDER BY b.id DESC"
        
        c.execute(query, params)
        bookings = c.fetchall()
        conn.close()
        
        result = []
        for b in bookings:
            result.append({
                'id': b[0], 'booking_number': b[1], 'status': b[2], 'created_at': b[3],
                'customer_name': b[4], 'customer_email': b[5], 'customer_phone': b[6],
                'company_name': b[7], 'company_phone': b[8],
                'service_name': b[9], 'sub_category': b[10] or 'General',
                'original_price': b[11], 'quoted_price': b[12], 'final_price': b[13],
                'advance_amount': b[14], 'pending_amount': b[15], 'advance_paid_status': b[16],
                'proposed_date': b[17], 'proposed_time': b[18], 'agreed_date': b[19], 'agreed_time': b[20],
                'assigned_person': b[21] or '', 'assigned_phone': b[22] or '',
                'advance_receipt': b[23], 'final_receipt': b[24],
                'rejection_reason': b[25] or '', 'quote_notes': b[26] or ''
            })
        
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/booking/<int:booking_id>', methods=['PUT'])
def admin_update_booking(booking_id):
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        data = request.json
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        updates = []
        params = []
        
        if 'status' in data:
            updates.append("status = ?")
            params.append(data['status'])
        if 'assigned_person_name' in data:
            updates.append("assigned_person_name = ?")
            params.append(data['assigned_person_name'])
        if 'assigned_person_phone' in data:
            updates.append("assigned_person_phone = ?")
            params.append(data['assigned_person_phone'])
        if 'final_price' in data:
            updates.append("final_price = ?")
            params.append(data['final_price'])
        if 'quote_notes' in data:
            updates.append("quote_notes = ?")
            params.append(data['quote_notes'])
        
        if updates:
            params.append(booking_id)
            c.execute(f"UPDATE bookings SET {', '.join(updates)}, updated_at = CURRENT_TIMESTAMP WHERE id = ?", params)
            add_work_log(booking_id, 'admin_edit', data.get('status', 'updated'), f'Admin updated booking: {data}', 'Admin')
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Booking updated successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/users', methods=['GET'])
def admin_get_users():
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        role = request.args.get('role', '')
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        query = "SELECT id, name, email, phone, role, city, id_verified, created_at FROM users"
        params = []
        if role:
            query += " WHERE role = ?"
            params.append(role)
        query += " ORDER BY id DESC"
        
        c.execute(query, params)
        users = c.fetchall()
        conn.close()
        
        result = []
        for u in users:
            result.append({
                'id': u[0], 'name': u[1], 'email': u[2], 'phone': u[3],
                'role': u[4], 'city': u[5] or '', 'id_verified': u[6] or 'pending', 'created_at': u[7]
            })
        
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/customers', methods=['GET'])
def admin_get_customers():
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("""
            SELECT u.id, u.name, u.email, u.phone, u.city, u.id_verified,
                   v.document_url as id_document
            FROM users u
            LEFT JOIN verifications v ON u.id = v.user_id AND v.type = 'id_proof'
            WHERE u.role = 'customer'
            ORDER BY u.id DESC
        """)
        customers = c.fetchall()
        conn.close()
        
        result = []
        for cust in customers:
            result.append({
                'id': cust[0],
                'name': cust[1],
                'email': cust[2],
                'phone': cust[3],
                'city': cust[4] or '',
                'id_verified': cust[5] or 'pending',
                'id_document': cust[6] or None
            })
        
        return jsonify(result)
    except Exception as e:
        print(f"Error in admin_get_customers: {e}")
        return jsonify([])

@app.route('/api/admin/companies', methods=['GET'])
def admin_get_companies():
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("""
            SELECT u.id, u.name, u.email, u.phone, u.city, u.id_verified,
                   c.id as company_id, c.company_name, c.description, c.contact_phone, 
                   c.contact_email, c.city as company_city, c.cert_verified,
                   v.document_url as cert_document
            FROM users u
            JOIN companies c ON u.id = c.user_id
            LEFT JOIN verifications v ON u.id = v.user_id AND v.type = 'reg_cert'
            WHERE u.role = 'company'
            ORDER BY u.id DESC
        """)
        companies = c.fetchall()
        conn.close()
        
        result = []
        for comp in companies:
            result.append({
                'user_id': comp[0],
                'name': comp[1],
                'email': comp[2],
                'phone': comp[3],
                'city': comp[4] or '',
                'id_verified': comp[5] or 'pending',
                'company_id': comp[6],
                'company_name': comp[7],
                'description': comp[8] or '',
                'contact_phone': comp[9] or '',
                'contact_email': comp[10] or '',
                'company_city': comp[11] or '',
                'cert_verified': comp[12] or 'pending',
                'cert_document': comp[13] or None
            })
        
        return jsonify(result)
    except Exception as e:
        print(f"Error in admin_get_companies: {e}")
        return jsonify([])

@app.route('/api/admin/customer/<int:customer_id>/verify-id', methods=['POST'])
def admin_verify_customer_id(customer_id):
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("UPDATE users SET id_verified = 'verified' WHERE id = ?", (customer_id,))
        
        c.execute("UPDATE verifications SET status = 'verified', verified_at = CURRENT_TIMESTAMP, verified_by = ? WHERE user_id = ? AND type = 'id_proof'", 
                  (session['user_id'], customer_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Customer ID proof verified successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/company/<int:company_id>/verify-cert', methods=['POST'])
def admin_verify_company_cert(company_id):
    try:
        if 'user_id' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Unauthorized'}), 401
        
        conn = sqlite3.connect('serviceapp.db')
        c = conn.cursor()
        
        c.execute("SELECT user_id FROM companies WHERE id = ?", (company_id,))
        result = c.fetchone()
        if not result:
            conn.close()
            return jsonify({'error': 'Company not found'}), 404
        
        user_id = result[0]
        
        c.execute("UPDATE companies SET cert_verified = 'verified' WHERE id = ?", (company_id,))
        
        c.execute("UPDATE verifications SET status = 'verified', verified_at = CURRENT_TIMESTAMP, verified_by = ? WHERE user_id = ? AND type = 'reg_cert'", 
                  (session['user_id'], user_id))
        
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Company registration certificate verified successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    print("\n" + "="*60)
    print("🚀 BACKEND RUNNING on http://localhost:5001")
    print("👑 Admin: admin@service.com / admin123")
    print("🏢 Company: company@example.com / company123")
    print("="*60)
    print("✅ Features:")
    print("   - Customer booking with advance & final payments")
    print("   - Company quote management")
    print("   - Receipt upload & download")
    print("   - Admin dashboard with full control")
    print("   - Password reset functionality")
    print("   - ID proof & certificate verification")
    print("   - Service edit & delete")
    print("="*60 + "\n")
    app.run(debug=True, port=5001, host='0.0.0.0')