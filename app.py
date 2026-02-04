"""
Blood Connect - Blood Bank Management System
Flask Backend with Local Data Storage
"""

from flask import Flask, request, jsonify, render_template, redirect, url_for, session, flash
from flask_cors import CORS
from datetime import datetime, timedelta
import uuid
import json
from functools import wraps

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = 'blood-connect-secret-key-2024'
CORS(app)

# =============================================================================
# LOCAL DATA STORAGE (Python Dictionaries/Lists)
# =============================================================================

# Donors Database
donors_db = {}

# Requestors Database  
requestors_db = {}

# Blood Requests Database
blood_requests_db = {}

# Donations Database (tracks when donors accept requests)
donations_db = {}

# Blood Inventory Database
blood_inventory_db = {
    'A+': {'units': 50, 'last_updated': datetime.now().isoformat()},
    'A-': {'units': 30, 'last_updated': datetime.now().isoformat()},
    'B+': {'units': 45, 'last_updated': datetime.now().isoformat()},
    'B-': {'units': 25, 'last_updated': datetime.now().isoformat()},
    'AB+': {'units': 20, 'last_updated': datetime.now().isoformat()},
    'AB-': {'units': 15, 'last_updated': datetime.now().isoformat()},
    'O+': {'units': 60, 'last_updated': datetime.now().isoformat()},
    'O-': {'units': 35, 'last_updated': datetime.now().isoformat()},
}

# Inventory Transactions
inventory_transactions_db = {}

# Notifications Database
notifications_db = {}

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def generate_id(prefix):
    """Generate unique ID with prefix"""
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"

def get_current_timestamp():
    """Get current timestamp in ISO format"""
    return datetime.now().isoformat()

def calculate_age(dob_string):
    """Calculate age from date of birth"""
    try:
        dob = datetime.strptime(dob_string, '%Y-%m-%d')
        today = datetime.now()
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        return age
    except:
        return 0

def get_compatible_blood_types(blood_type):
    """Get list of compatible blood types for transfusion"""
    compatibility = {
        'A+': ['A+', 'A-', 'O+', 'O-'],
        'A-': ['A-', 'O-'],
        'B+': ['B+', 'B-', 'O+', 'O-'],
        'B-': ['B-', 'O-'],
        'AB+': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],  # Universal recipient
        'AB-': ['A-', 'B-', 'AB-', 'O-'],
        'O+': ['O+', 'O-'],
        'O-': ['O-']  # Universal donor
    }
    return compatibility.get(blood_type, [blood_type])

def find_matching_donors(blood_type, city=None, urgency='normal'):
    """Find donors matching the blood type and location"""
    compatible_types = get_compatible_blood_types(blood_type)
    matching_donors = []
    
    for donor_id, donor in donors_db.items():
        # Check if donor is eligible (not already donated in last 3 months)
        if not is_donor_eligible(donor_id):
            continue
            
        # Check blood type compatibility
        if donor.get('blood_type') in compatible_types:
            # Check location if specified
            if city and donor.get('city', '').lower() != city.lower():
                continue
                
            matching_donors.append({
                'donor_id': donor_id,
                'name': donor.get('name'),
                'blood_type': donor.get('blood_type'),
                'city': donor.get('city'),
                'phone': donor.get('phone'),
                'email': donor.get('email'),
                'last_donation': donor.get('last_donation_date', 'Never')
            })
    
    # Sort by urgency - O- donors first for emergencies
    if urgency == 'critical':
        matching_donors.sort(key=lambda x: (x['blood_type'] != 'O-', x['blood_type'] != blood_type))
    
    return matching_donors

def is_donor_eligible(donor_id):
    """Check if donor is eligible to donate (3 months gap)"""
    if donor_id not in donors_db:
        return False
    
    donor = donors_db[donor_id]
    last_donation = donor.get('last_donation_date')
    
    if not last_donation or last_donation == 'Never':
        return True
    
    try:
        last_date = datetime.fromisoformat(last_donation)
        three_months_ago = datetime.now() - timedelta(days=90)
        return last_date < three_months_ago
    except:
        return True

def add_notification(user_id, user_type, message, notification_type='info'):
    """Add notification for a user"""
    notif_id = generate_id('NOTIF')
    notifications_db[notif_id] = {
        'id': notif_id,
        'user_id': user_id,
        'user_type': user_type,
        'message': message,
        'type': notification_type,
        'read': False,
        'created_at': get_current_timestamp()
    }
    return notif_id

def get_user_notifications(user_id, user_type):
    """Get all notifications for a user"""
    user_notifs = []
    for notif in notifications_db.values():
        if notif['user_id'] == user_id and notif['user_type'] == user_type:
            user_notifs.append(notif)
    return sorted(user_notifs, key=lambda x: x['created_at'], reverse=True)

# =============================================================================
# FLASK ROUTES - HTML PAGES
# =============================================================================

@app.route('/')
def home():
    """Home page"""
    stats = {
        'total_donors': len(donors_db),
        'total_requests': len(blood_requests_db),
        'pending_requests': sum(1 for r in blood_requests_db.values() if r['status'] == 'pending'),
        'fulfilled_requests': sum(1 for r in blood_requests_db.values() if r['status'] == 'fulfilled'),
        'total_donations': len(donations_db)
    }
    return render_template('index.html', stats=stats)

@app.route('/about')
def about():
    """About page"""
    stats = {
        'total_donors': len(donors_db),
        'total_requests': len(blood_requests_db),
        'pending_requests': sum(1 for r in blood_requests_db.values() if r['status'] == 'pending'),
        'fulfilled_requests': sum(1 for r in blood_requests_db.values() if r['status'] == 'fulfilled'),
        'total_donations': len(donations_db)
    }
    return render_template('about.html', stats=stats)

@app.route('/role-selection')
def role_selection():
    """Role selection page"""
    return render_template('role_selection.html')

@app.route('/donor/register')
def donor_register_page():
    """Donor registration page"""
    return render_template('donor_register.html')

@app.route('/donor/login')
def donor_login_page():
    """Donor login page"""
    return render_template('donor_login.html')

@app.route('/donor/dashboard')
def donor_dashboard():
    """Donor dashboard page"""
    donor_id = session.get('donor_id')
    if not donor_id:
        return redirect(url_for('donor_login_page'))
    
    donor = donors_db.get(donor_id)
    if not donor:
        return redirect(url_for('donor_login_page'))
    
    # Get pending blood requests matching donor's blood type
    compatible_requests = []
    for req_id, req in blood_requests_db.items():
        if req['status'] == 'pending':
            compatible_types = get_compatible_blood_types(req['blood_type'])
            if donor['blood_type'] in compatible_types:
                compatible_requests.append(req)
    
    # Get donor's donation history
    donation_history = []
    for donation in donations_db.values():
        if donation['donor_id'] == donor_id:
            donation_history.append(donation)
    
    # Get notifications
    notifications = get_user_notifications(donor_id, 'donor')
    
    return render_template('donor_dashboard.html', 
                         donor=donor, 
                         compatible_requests=compatible_requests,
                         donation_history=donation_history,
                         notifications=notifications)

@app.route('/requestor/register')
def requestor_register_page():
    """Requestor registration page"""
    return render_template('requestor_register.html')

@app.route('/requestor/login')
def requestor_login_page():
    """Requestor login page"""
    return render_template('requestor_login.html')

@app.route('/requestor/dashboard')
def requestor_dashboard():
    """Requestor dashboard page"""
    requestor_id = session.get('requestor_id')
    if not requestor_id:
        return redirect(url_for('requestor_login_page'))
    
    requestor = requestors_db.get(requestor_id)
    if not requestor:
        return redirect(url_for('requestor_login_page'))
    
    # Get requestor's blood requests
    my_requests = []
    for req_id, req in blood_requests_db.items():
        if req['requestor_id'] == requestor_id:
            # Get accepted donors for this request
            accepted_donors = []
            for donation in donations_db.values():
                if donation['request_id'] == req_id:
                    donor = donors_db.get(donation['donor_id'])
                    if donor:
                        accepted_donors.append({
                            'donor_name': donor['name'],
                            'donor_phone': donor['phone'],
                            'donor_email': donor['email'],
                            'donor_blood_type': donor['blood_type'],
                            'accepted_at': donation['accepted_at'],
                            'status': donation['status']
                        })
            req['accepted_donors'] = accepted_donors
            my_requests.append(req)
    
    # Get notifications
    notifications = get_user_notifications(requestor_id, 'requestor')
    
    return render_template('requestor_dashboard.html',
                         requestor=requestor,
                         my_requests=my_requests,
                         notifications=notifications)

@app.route('/request-blood')
def request_blood_page():
    """Blood request page"""
    return render_template('request_blood.html')

@app.route('/inventory')
def inventory_page():
    """Blood inventory page"""
    return render_template('inventory.html', inventory=blood_inventory_db)

@app.route('/find-donors')
def find_donors_page():
    """Find donors page"""
    return render_template('find_donors.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    """Admin dashboard page"""
    stats = {
        'total_donors': len(donors_db),
        'total_requestors': len(requestors_db),
        'total_requests': len(blood_requests_db),
        'pending_requests': sum(1 for r in blood_requests_db.values() if r['status'] == 'pending'),
        'fulfilled_requests': sum(1 for r in blood_requests_db.values() if r['status'] == 'fulfilled'),
        'total_donations': len(donations_db),
        'inventory': blood_inventory_db
    }
    return render_template('admin_dashboard.html', stats=stats)

# =============================================================================
# API ROUTES - DONOR MANAGEMENT
# =============================================================================

@app.route('/api/donor/register', methods=['POST'])
def register_donor():
    """Register a new donor"""
    data = request.get_json()
    
    # Validate required fields
    required_fields = ['name', 'email', 'phone', 'blood_type', 'date_of_birth', 'gender', 'city', 'address']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'{field} is required'}), 400
    
    # Check if email already exists
    for donor in donors_db.values():
        if donor['email'] == data['email']:
            return jsonify({'success': False, 'message': 'Email already registered'}), 400
    
    # Generate donor ID
    donor_id = generate_id('DONOR')
    
    # Calculate age
    age = calculate_age(data['date_of_birth'])
    
    # Create donor record
    donors_db[donor_id] = {
        'donor_id': donor_id,
        'name': data['name'],
        'email': data['email'],
        'phone': data['phone'],
        'blood_type': data['blood_type'],
        'date_of_birth': data['date_of_birth'],
        'age': age,
        'gender': data['gender'],
        'city': data['city'],
        'address': data['address'],
        'medical_conditions': data.get('medical_conditions', 'None'),
        'emergency_contact': data.get('emergency_contact', ''),
        'last_donation_date': 'Never',
        'total_donations': 0,
        'registered_at': get_current_timestamp(),
        'is_active': True
    }
    
    return jsonify({
        'success': True,
        'message': 'Donor registered successfully',
        'donor_id': donor_id,
        'donor': donors_db[donor_id]
    }), 201

@app.route('/api/donor/login', methods=['POST'])
def login_donor():
    """Login donor"""
    data = request.get_json()
    email = data.get('email')
    donor_id = data.get('donor_id')
    
    donor = None
    if donor_id:
        donor = donors_db.get(donor_id)
    elif email:
        for d in donors_db.values():
            if d['email'] == email:
                donor = d
                break
    
    if donor:
        session['donor_id'] = donor['donor_id']
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'donor': donor
        })
    
    return jsonify({'success': False, 'message': 'Donor not found'}), 404

@app.route('/api/donor/logout', methods=['POST'])
def logout_donor():
    """Logout donor"""
    session.pop('donor_id', None)
    return jsonify({'success': True, 'message': 'Logout successful'})

@app.route('/api/donor/profile', methods=['GET'])
def get_donor_profile():
    """Get donor profile"""
    donor_id = request.args.get('donor_id') or session.get('donor_id')
    
    if not donor_id or donor_id not in donors_db:
        return jsonify({'success': False, 'message': 'Donor not found'}), 404
    
    return jsonify({
        'success': True,
        'donor': donors_db[donor_id]
    })

@app.route('/api/donor/update', methods=['PUT'])
def update_donor():
    """Update donor profile"""
    donor_id = session.get('donor_id')
    if not donor_id or donor_id not in donors_db:
        return jsonify({'success': False, 'message': 'Donor not found'}), 404
    
    data = request.get_json()
    
    # Update allowed fields
    allowed_fields = ['phone', 'city', 'address', 'emergency_contact', 'medical_conditions']
    for field in allowed_fields:
        if field in data:
            donors_db[donor_id][field] = data[field]
    
    return jsonify({
        'success': True,
        'message': 'Profile updated successfully',
        'donor': donors_db[donor_id]
    })

@app.route('/api/donors', methods=['GET'])
def get_all_donors():
    """Get all donors"""
    blood_type = request.args.get('blood_type')
    city = request.args.get('city')
    
    donors_list = list(donors_db.values())
    
    if blood_type:
        donors_list = [d for d in donors_list if d['blood_type'] == blood_type]
    
    if city:
        donors_list = [d for d in donors_list if d['city'].lower() == city.lower()]
    
    return jsonify({
        'success': True,
        'count': len(donors_list),
        'donors': donors_list
    })

# =============================================================================
# API ROUTES - REQUESTOR MANAGEMENT
# =============================================================================

@app.route('/api/requestor/register', methods=['POST'])
def register_requestor():
    """Register a new requestor"""
    data = request.get_json()
    
    required_fields = ['name', 'email', 'phone', 'city', 'address']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'{field} is required'}), 400
    
    # Check if email already exists
    for requestor in requestors_db.values():
        if requestor['email'] == data['email']:
            return jsonify({'success': False, 'message': 'Email already registered'}), 400
    
    requestor_id = generate_id('REQTR')
    
    requestors_db[requestor_id] = {
        'requestor_id': requestor_id,
        'name': data['name'],
        'email': data['email'],
        'phone': data['phone'],
        'city': data['city'],
        'address': data['address'],
        'organization': data.get('organization', 'Individual'),
        'registered_at': get_current_timestamp()
    }
    
    return jsonify({
        'success': True,
        'message': 'Requestor registered successfully',
        'requestor_id': requestor_id,
        'requestor': requestors_db[requestor_id]
    }), 201

@app.route('/api/requestor/login', methods=['POST'])
def login_requestor():
    """Login requestor"""
    data = request.get_json()
    email = data.get('email')
    requestor_id = data.get('requestor_id')
    
    requestor = None
    if requestor_id:
        requestor = requestors_db.get(requestor_id)
    elif email:
        for r in requestors_db.values():
            if r['email'] == email:
                requestor = r
                break
    
    if requestor:
        session['requestor_id'] = requestor['requestor_id']
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'requestor': requestor
        })
    
    return jsonify({'success': False, 'message': 'Requestor not found'}), 404

@app.route('/api/requestor/logout', methods=['POST'])
def logout_requestor():
    """Logout requestor"""
    session.pop('requestor_id', None)
    return jsonify({'success': True, 'message': 'Logout successful'})

# =============================================================================
# API ROUTES - BLOOD REQUESTS
# =============================================================================

@app.route('/api/blood-request', methods=['POST'])
def create_blood_request():
    """Create a new blood request"""
    data = request.get_json()
    
    required_fields = ['patient_name', 'blood_type', 'units_needed', 'hospital_name', 'city', 'contact_phone', 'urgency']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'{field} is required'}), 400
    
    requestor_id = data.get('requestor_id') or session.get('requestor_id')
    
    request_id = generate_id('REQ')
    
    blood_requests_db[request_id] = {
        'request_id': request_id,
        'requestor_id': requestor_id,
        'patient_name': data['patient_name'],
        'patient_age': data.get('patient_age', ''),
        'blood_type': data['blood_type'],
        'units_needed': int(data['units_needed']),
        'units_received': 0,
        'hospital_name': data['hospital_name'],
        'hospital_address': data.get('hospital_address', ''),
        'city': data['city'],
        'contact_phone': data['contact_phone'],
        'contact_email': data.get('contact_email', ''),
        'urgency': data['urgency'],  # critical, urgent, normal
        'reason': data.get('reason', ''),
        'status': 'pending',  # pending, fulfilled, cancelled
        'created_at': get_current_timestamp(),
        'fulfilled_at': None,
        'notes': data.get('notes', '')
    }
    
    # Find matching donors and notify them
    matching_donors = find_matching_donors(data['blood_type'], data['city'], data['urgency'])
    
    # Add notifications for matching donors
    for donor in matching_donors[:10]:  # Notify top 10 matching donors
        message = f"Urgent blood request: {data['units_needed']} units of {data['blood_type']} needed at {data['hospital_name']}, {data['city']}"
        add_notification(donor['donor_id'], 'donor', message, 'urgent' if data['urgency'] == 'critical' else 'request')
    
    return jsonify({
        'success': True,
        'message': 'Blood request created successfully',
        'request_id': request_id,
        'matching_donors_count': len(matching_donors),
        'request': blood_requests_db[request_id]
    }), 201

@app.route('/api/blood-requests', methods=['GET'])
def get_blood_requests():
    """Get all blood requests"""
    status = request.args.get('status')
    blood_type = request.args.get('blood_type')
    city = request.args.get('city')
    
    requests_list = list(blood_requests_db.values())
    
    if status:
        requests_list = [r for r in requests_list if r['status'] == status]
    
    if blood_type:
        requests_list = [r for r in requests_list if r['blood_type'] == blood_type]
    
    if city:
        requests_list = [r for r in requests_list if r['city'].lower() == city.lower()]
    
    return jsonify({
        'success': True,
        'count': len(requests_list),
        'requests': sorted(requests_list, key=lambda x: x['created_at'], reverse=True)
    })

@app.route('/api/blood-request/<request_id>', methods=['GET'])
def get_blood_request(request_id):
    """Get specific blood request"""
    if request_id not in blood_requests_db:
        return jsonify({'success': False, 'message': 'Request not found'}), 404
    
    request_data = blood_requests_db[request_id].copy()
    
    # Get accepted donors for this request with units donated
    accepted_donors = []
    for donation in donations_db.values():
        if donation['request_id'] == request_id:
            donor = donors_db.get(donation['donor_id'])
            if donor:
                accepted_donors.append({
                    'donor_id': donor['donor_id'],
                    'donor_name': donor['name'],
                    'donor_phone': donor['phone'],
                    'donor_email': donor['email'],
                    'donor_blood_type': donor['blood_type'],
                    'units_donated': donation['units_donated'],  # Include units donated
                    'accepted_at': donation['accepted_at'],
                    'status': donation['status'],
                    'donation_id': donation['donation_id']
                })
    
    request_data['accepted_donors'] = accepted_donors
    # Calculate remaining units
    remaining = request_data['units_needed'] - request_data['units_received']
    request_data['units_remaining'] = max(0, remaining)
    
    return jsonify({
        'success': True,
        'request': request_data
    })

@app.route('/api/blood-request/<request_id>/cancel', methods=['PUT'])
def cancel_blood_request(request_id):
    """Cancel a blood request"""
    if request_id not in blood_requests_db:
        return jsonify({'success': False, 'message': 'Request not found'}), 404
    
    blood_requests_db[request_id]['status'] = 'cancelled'
    
    return jsonify({
        'success': True,
        'message': 'Request cancelled successfully'
    })

# =============================================================================
# API ROUTES - DONATION ACCEPTANCE (CORE FEATURE)
# =============================================================================

@app.route('/api/donation/accept', methods=['POST'])
def accept_donation():
    """
    DONOR accepts a blood request and specifies how many units they can donate
    When a donor accepts, the requestor gets notified
    """
    data = request.get_json()
    
    donor_id = data.get('donor_id') or session.get('donor_id')
    request_id = data.get('request_id')
    units_donated = data.get('units_donated', 1)
    
    if not donor_id or donor_id not in donors_db:
        return jsonify({'success': False, 'message': 'Donor not found'}), 404
    
    if not request_id or request_id not in blood_requests_db:
        return jsonify({'success': False, 'message': 'Blood request not found'}), 404
    
    # Validate and convert units to integer
    try:
        units_donated = int(units_donated)
    except (ValueError, TypeError):
        units_donated = 1
    
    # Validate units range
    if units_donated < 1:
        return jsonify({'success': False, 'message': 'Units donated must be at least 1'}), 400
    
    donor = donors_db[donor_id]
    blood_request = blood_requests_db[request_id]
    
    # Check if donor already accepted this request
    for donation in donations_db.values():
        if donation['donor_id'] == donor_id and donation['request_id'] == request_id:
            return jsonify({'success': False, 'message': 'You have already accepted this request'}), 400
    
    # Create donation record
    donation_id = generate_id('DONATION')
    donations_db[donation_id] = {
        'donation_id': donation_id,
        'donor_id': donor_id,
        'request_id': request_id,
        'requestor_id': blood_request['requestor_id'],
        'units_donated': units_donated,  # Store the units donor is donating
        'status': 'accepted',  # accepted, completed, cancelled
        'accepted_at': get_current_timestamp(),
        'completed_at': None,
        'notes': data.get('notes', '')
    }
    
    # Update donor's last donation date
    donor['last_donation_date'] = get_current_timestamp()
    donor['total_donations'] = donor.get('total_donations', 0) + 1
    
    # Update request's units received
    blood_request['units_received'] = blood_request.get('units_received', 0) + units_donated
    
    # Calculate remaining units
    remaining_units = blood_request['units_needed'] - blood_request['units_received']
    if remaining_units < 0:
        remaining_units = 0
    
    # Check if request is fulfilled
    if blood_request['units_received'] >= blood_request['units_needed']:
        blood_request['status'] = 'fulfilled'
        blood_request['fulfilled_at'] = get_current_timestamp()
    
    # CRITICAL FEATURE: Notify the requestor that a donor has accepted with units info
    requestor_id = blood_request['requestor_id']
    if requestor_id and requestor_id in requestors_db:
        # Create detailed message with progress
        status_message = "fulfilled" if blood_request['status'] == 'fulfilled' else f"{remaining_units} units still needed"
        detailed_message = f"✅ Great news! {donor['name']} (Blood Type: {donor['blood_type']}) has accepted to donate {units_donated} unit(s). "
        detailed_message += f"Total Required: {blood_request['units_needed']} units | Received: {blood_request['units_received']} units | Remaining: {remaining_units} units | "
        detailed_message += f"Status: {status_message}. Contact: {donor['phone']}"
        add_notification(requestor_id, 'requestor', detailed_message, 'success')
        
        # Also add to donor's notification with request details
        donor_message = f"Your donation request has been updated. Requestor: {blood_request['requestor_id']}, "
        donor_message += f"Patient: {blood_request['patient_name']}, Total Units: {blood_request['units_needed']} | "
        donor_message += f"Received: {blood_request['units_received']} | Remaining: {remaining_units}"
        add_notification(donor_id, 'donor', donor_message, 'info')
    
    return jsonify({
        'success': True,
        'message': f'You have successfully accepted the blood request and committed {units_donated} unit(s). The requestor has been notified.',
        'donation_id': donation_id,
        'donation': donations_db[donation_id],
        'remaining_units': remaining_units,
        'units_received': blood_request['units_received'],
        'units_needed': blood_request['units_needed'],
        'request_status': blood_request['status']
    })

@app.route('/api/donation/complete', methods=['PUT'])
def complete_donation():
    """Mark donation as completed"""
    data = request.get_json()
    donation_id = data.get('donation_id')
    
    if not donation_id or donation_id not in donations_db:
        return jsonify({'success': False, 'message': 'Donation not found'}), 404
    
    donations_db[donation_id]['status'] = 'completed'
    donations_db[donation_id]['completed_at'] = get_current_timestamp()
    
    # Add blood to inventory based on units donated
    donor_id = donations_db[donation_id]['donor_id']
    units_donated = donations_db[donation_id]['units_donated']
    donor = donors_db.get(donor_id)
    if donor:
        blood_type = donor['blood_type']
        if blood_type in blood_inventory_db:
            blood_inventory_db[blood_type]['units'] += units_donated
            blood_inventory_db[blood_type]['last_updated'] = get_current_timestamp()
    
    return jsonify({
        'success': True,
        'message': 'Donation marked as completed'
    })

@app.route('/api/donor/donations', methods=['GET'])
def get_donor_donations():
    """Get donation history for a donor"""
    donor_id = request.args.get('donor_id') or session.get('donor_id')
    
    if not donor_id:
        return jsonify({'success': False, 'message': 'Donor ID required'}), 400
    
    donor_donations = []
    for donation in donations_db.values():
        if donation['donor_id'] == donor_id:
            req = blood_requests_db.get(donation['request_id'], {})
            donation_with_details = donation.copy()
            donation_with_details['request_details'] = req
            donor_donations.append(donation_with_details)
    
    return jsonify({
        'success': True,
        'donations': sorted(donor_donations, key=lambda x: x['accepted_at'], reverse=True)
    })

# =============================================================================
# API ROUTES - BLOOD INVENTORY MANAGEMENT
# =============================================================================

@app.route('/api/inventory', methods=['GET'])
def get_inventory():
    """Get blood inventory"""
    return jsonify({
        'success': True,
        'inventory': blood_inventory_db
    })

@app.route('/api/inventory/update', methods=['PUT'])
def update_inventory():
    """Update blood inventory (add/remove units)"""
    data = request.get_json()
    blood_type = data.get('blood_type')
    units = data.get('units', 0)
    operation = data.get('operation', 'add')  # add or remove
    
    if not blood_type or blood_type not in blood_inventory_db:
        return jsonify({'success': False, 'message': 'Invalid blood type'}), 400
    
    if operation == 'add':
        blood_inventory_db[blood_type]['units'] += units
    elif operation == 'remove':
        if blood_inventory_db[blood_type]['units'] < units:
            return jsonify({'success': False, 'message': 'Insufficient units in inventory'}), 400
        blood_inventory_db[blood_type]['units'] -= units
    
    blood_inventory_db[blood_type]['last_updated'] = get_current_timestamp()
    
    # Record transaction
    transaction_id = generate_id('TRANS')
    inventory_transactions_db[transaction_id] = {
        'transaction_id': transaction_id,
        'blood_type': blood_type,
        'units': units,
        'operation': operation,
        'timestamp': get_current_timestamp(),
        'notes': data.get('notes', '')
    }
    
    return jsonify({
        'success': True,
        'message': f'Inventory updated successfully',
        'inventory': blood_inventory_db[blood_type]
    })

@app.route('/api/inventory/donate-to-request', methods=['POST'])
def donate_from_inventory():
    """
    CRITICAL FEATURE: Donate blood from inventory to a requestor
    This allows fulfilling requests directly from the blood bank inventory
    """
    data = request.get_json()
    request_id = data.get('request_id')
    blood_type = data.get('blood_type')
    units = data.get('units', 1)
    
    if not request_id or request_id not in blood_requests_db:
        return jsonify({'success': False, 'message': 'Blood request not found'}), 404
    
    if not blood_type or blood_type not in blood_inventory_db:
        return jsonify({'success': False, 'message': 'Invalid blood type'}), 400
    
    # Check inventory availability
    if blood_inventory_db[blood_type]['units'] < units:
        return jsonify({
            'success': False, 
            'message': f'Insufficient inventory. Available: {blood_inventory_db[blood_type]["units"]} units'
        }), 400
    
    # Deduct from inventory
    blood_inventory_db[blood_type]['units'] -= units
    blood_inventory_db[blood_type]['last_updated'] = get_current_timestamp()
    
    # Update the request
    blood_request = blood_requests_db[request_id]
    blood_request['units_received'] = blood_request.get('units_received', 0) + units
    
    # Check if request is fulfilled
    if blood_request['units_received'] >= blood_request['units_needed']:
        blood_request['status'] = 'fulfilled'
        blood_request['fulfilled_at'] = get_current_timestamp()
    
    # Record transaction
    transaction_id = generate_id('TRANS')
    inventory_transactions_db[transaction_id] = {
        'transaction_id': transaction_id,
        'request_id': request_id,
        'blood_type': blood_type,
        'units': units,
        'operation': 'donate_to_request',
        'timestamp': get_current_timestamp(),
        'notes': f'Donated {units} units of {blood_type} to request {request_id}'
    }
    
    # Notify requestor
    requestor_id = blood_request['requestor_id']
    if requestor_id and requestor_id in requestors_db:
        message = f"Good news! {units} unit(s) of {blood_type} blood have been allocated from our inventory for your request."
        add_notification(requestor_id, 'requestor', message, 'success')
    
    return jsonify({
        'success': True,
        'message': f'Successfully donated {units} unit(s) of {blood_type} from inventory',
        'remaining_units': blood_inventory_db[blood_type]['units'],
        'request_status': blood_request['status']
    })

@app.route('/api/inventory/transactions', methods=['GET'])
def get_inventory_transactions():
    """Get inventory transaction history"""
    transactions = list(inventory_transactions_db.values())
    return jsonify({
        'success': True,
        'transactions': sorted(transactions, key=lambda x: x['timestamp'], reverse=True)
    })

# =============================================================================
# API ROUTES - NOTIFICATIONS
# =============================================================================

@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    """Get notifications for a user"""
    user_id = request.args.get('user_id')
    user_type = request.args.get('user_type')  # 'donor' or 'requestor'
    
    if not user_id or not user_type:
        return jsonify({'success': False, 'message': 'User ID and type required'}), 400
    
    notifications = get_user_notifications(user_id, user_type)
    
    return jsonify({
        'success': True,
        'count': len(notifications),
        'notifications': notifications
    })

@app.route('/api/notifications/mark-read', methods=['PUT'])
def mark_notifications_read():
    """Mark notifications as read"""
    data = request.get_json()
    notification_ids = data.get('notification_ids', [])
    
    for notif_id in notification_ids:
        if notif_id in notifications_db:
            notifications_db[notif_id]['read'] = True
    
    return jsonify({'success': True, 'message': 'Notifications marked as read'})

# =============================================================================
# API ROUTES - SEARCH & MATCHING
# =============================================================================

@app.route('/api/find-donors', methods=['GET'])
def search_donors():
    """Search for donors based on criteria"""
    blood_type = request.args.get('blood_type')
    city = request.args.get('city')
    urgency = request.args.get('urgency', 'normal')
    
    if not blood_type:
        return jsonify({'success': False, 'message': 'Blood type required'}), 400
    
    matching_donors = find_matching_donors(blood_type, city, urgency)
    
    return jsonify({
        'success': True,
        'count': len(matching_donors),
        'donors': matching_donors
    })

@app.route('/api/search/blood-type', methods=['GET'])
def search_by_blood_type():
    """Search donors and requests by blood type"""
    blood_type = request.args.get('blood_type')
    
    if not blood_type:
        return jsonify({'success': False, 'message': 'Blood type required'}), 400
    
    donors = [d for d in donors_db.values() if d['blood_type'] == blood_type]
    requests = [r for r in blood_requests_db.values() if r['blood_type'] == blood_type and r['status'] == 'pending']
    inventory = blood_inventory_db.get(blood_type, {})
    
    return jsonify({
        'success': True,
        'blood_type': blood_type,
        'available_donors': len(donors),
        'pending_requests': len(requests),
        'inventory_units': inventory.get('units', 0),
        'donors': donors,
        'requests': requests
    })

# =============================================================================
# API ROUTES - STATISTICS & DASHBOARD
# =============================================================================

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    """Get system statistics"""
    total_donors = len(donors_db)
    total_requestors = len(requestors_db)
    total_requests = len(blood_requests_db)
    pending_requests = sum(1 for r in blood_requests_db.values() if r['status'] == 'pending')
    fulfilled_requests = sum(1 for r in blood_requests_db.values() if r['status'] == 'fulfilled')
    total_donations = len(donations_db)
    
    # Blood type distribution
    blood_type_dist = {}
    for donor in donors_db.values():
        bt = donor['blood_type']
        blood_type_dist[bt] = blood_type_dist.get(bt, 0) + 1
    
    # Recent activity
    recent_requests = sorted(
        blood_requests_db.values(), 
        key=lambda x: x['created_at'], 
        reverse=True
    )[:5]
    
    recent_donations = sorted(
        donations_db.values(),
        key=lambda x: x['accepted_at'],
        reverse=True
    )[:5]
    
    return jsonify({
        'success': True,
        'statistics': {
            'total_donors': total_donors,
            'total_requestors': total_requestors,
            'total_requests': total_requests,
            'pending_requests': pending_requests,
            'fulfilled_requests': fulfilled_requests,
            'total_donations': total_donations,
            'fulfillment_rate': round((fulfilled_requests / total_requests * 100), 2) if total_requests > 0 else 0
        },
        'blood_type_distribution': blood_type_dist,
        'inventory': blood_inventory_db,
        'recent_requests': recent_requests,
        'recent_donations': recent_donations
    })

@app.route('/api/request/<request_id>/donors', methods=['GET'])
def get_request_donors(request_id):
    """Get all donors who contributed to a blood request with their details"""
    if request_id not in blood_requests_db:
        return jsonify({'success': False, 'message': 'Request not found'}), 404
    
    blood_request = blood_requests_db[request_id]
    donor_list = []
    
    # Get all donations for this request
    for donation in donations_db.values():
        if donation['request_id'] == request_id:
            donor_id = donation['donor_id']
            if donor_id in donors_db:
                donor = donors_db[donor_id]
                donor_list.append({
                    'donor_id': donor_id,
                    'name': donor.get('name'),
                    'blood_type': donor.get('blood_type'),
                    'phone': donor.get('phone'),
                    'email': donor.get('email'),
                    'city': donor.get('city'),
                    'units_donated': donation['units_donated'],
                    'donated_at': donation['accepted_at'],
                    'donation_id': donation['donation_id']
                })
    
    return jsonify({
        'success': True,
        'request_id': request_id,
        'patient_name': blood_request['patient_name'],
        'blood_type': blood_request['blood_type'],
        'units_needed': blood_request['units_needed'],
        'units_received': blood_request['units_received'],
        'status': blood_request['status'],
        'fulfilled_at': blood_request.get('fulfilled_at'),
        'donors': donor_list,
        'total_donors': len(donor_list)
    })

# =============================================================================
# ERROR HANDLERS
# =============================================================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({'success': False, 'message': 'Resource not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({'success': False, 'message': 'Internal server error'}), 500

# =============================================================================
# INITIALIZE SAMPLE DATA (For Testing)
# =============================================================================

def initialize_sample_data():
    """Initialize sample data for testing"""
    # Sample Donors
    sample_donors = [
        {
            'donor_id': 'DONOR-001A',
            'name': 'Rahul Sharma',
            'email': 'rahul.sharma@email.com',
            'phone': '9876543210',
            'blood_type': 'O+',
            'date_of_birth': '1990-05-15',
            'age': 34,
            'gender': 'Male',
            'city': 'Mumbai',
            'address': '123 Main Street, Andheri West',
            'medical_conditions': 'None',
            'emergency_contact': '9876543211',
            'last_donation_date': 'Never',
            'total_donations': 0,
            'registered_at': get_current_timestamp(),
            'is_active': True
        },
        {
            'donor_id': 'DONOR-002B',
            'name': 'Priya Patel',
            'email': 'priya.patel@email.com',
            'phone': '9876543220',
            'blood_type': 'A+',
            'date_of_birth': '1988-08-20',
            'age': 36,
            'gender': 'Female',
            'city': 'Delhi',
            'address': '456 Park Avenue, Connaught Place',
            'medical_conditions': 'None',
            'emergency_contact': '9876543221',
            'last_donation_date': 'Never',
            'total_donations': 0,
            'registered_at': get_current_timestamp(),
            'is_active': True
        },
        {
            'donor_id': 'DONOR-003C',
            'name': 'Amit Kumar',
            'email': 'amit.kumar@email.com',
            'phone': '9876543230',
            'blood_type': 'B+',
            'date_of_birth': '1992-03-10',
            'age': 32,
            'gender': 'Male',
            'city': 'Bangalore',
            'address': '789 Tech Park, Whitefield',
            'medical_conditions': 'None',
            'emergency_contact': '9876543231',
            'last_donation_date': 'Never',
            'total_donations': 0,
            'registered_at': get_current_timestamp(),
            'is_active': True
        },
        {
            'donor_id': 'DONOR-004D',
            'name': 'Sneha Gupta',
            'email': 'sneha.gupta@email.com',
            'phone': '9876543240',
            'blood_type': 'O-',
            'date_of_birth': '1995-12-25',
            'age': 28,
            'gender': 'Female',
            'city': 'Mumbai',
            'address': '321 Sea View, Juhu',
            'medical_conditions': 'None',
            'emergency_contact': '9876543241',
            'last_donation_date': 'Never',
            'total_donations': 0,
            'registered_at': get_current_timestamp(),
            'is_active': True
        },
        {
            'donor_id': 'DONOR-005E',
            'name': 'Vikram Singh',
            'email': 'vikram.singh@email.com',
            'phone': '9876543250',
            'blood_type': 'AB+',
            'date_of_birth': '1985-07-08',
            'age': 39,
            'gender': 'Male',
            'city': 'Delhi',
            'address': '555 Royal Road, Karol Bagh',
            'medical_conditions': 'None',
            'emergency_contact': '9876543251',
            'last_donation_date': 'Never',
            'total_donations': 0,
            'registered_at': get_current_timestamp(),
            'is_active': True
        }
    ]
    
    for donor in sample_donors:
        donors_db[donor['donor_id']] = donor
    
    # Sample Requestors
    sample_requestors = [
        {
            'requestor_id': 'REQTR-001A',
            'name': 'Dr. Anil Mehta',
            'email': 'anil.mehta@hospital.com',
            'phone': '9876544001',
            'city': 'Mumbai',
            'address': 'City Hospital, Dadar',
            'organization': 'City Hospital',
            'registered_at': get_current_timestamp()
        },
        {
            'requestor_id': 'REQTR-002B',
            'name': 'Sunil Verma',
            'email': 'sunil.verma@email.com',
            'phone': '9876544002',
            'city': 'Delhi',
            'address': '45 Green Park',
            'organization': 'Individual',
            'registered_at': get_current_timestamp()
        }
    ]
    
    for requestor in sample_requestors:
        requestors_db[requestor['requestor_id']] = requestor
    
    print("Sample data initialized successfully!")

# Initialize sample data on startup
initialize_sample_data()

# =============================================================================
# MAIN
# =============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("BLOOD CONNECT - Blood Bank Management System")
    print("=" * 60)
    print("Server starting on http://localhost:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)
