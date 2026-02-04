"""
Blood Connect - Blood Bank Management System
AWS-Enabled Flask Backend with DynamoDB Integration
Designed for EC2 Deployment
"""

from flask import Flask, request, jsonify, render_template, redirect, url_for, session, flash
from flask_cors import CORS
from datetime import datetime, timedelta
import uuid
import json
import os
import boto3
from botocore.exceptions import ClientError
from functools import wraps

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.environ.get('SECRET_KEY', 'blood-connect-secret-key-2024')
CORS(app)

# =============================================================================
# AWS CONFIGURATION
# =============================================================================

# AWS Region - can be set via environment variable
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')

# DynamoDB resource - uses IAM role when running on EC2
dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION)

# DynamoDB Table Names
DONORS_TABLE = os.environ.get('DONORS_TABLE', 'blood_connect_donors')
REQUESTORS_TABLE = os.environ.get('REQUESTORS_TABLE', 'blood_connect_requestors')
BLOOD_REQUESTS_TABLE = os.environ.get('BLOOD_REQUESTS_TABLE', 'blood_connect_blood_requests')
DONATIONS_TABLE = os.environ.get('DONATIONS_TABLE', 'blood_connect_donations')
INVENTORY_TABLE = os.environ.get('INVENTORY_TABLE', 'blood_connect_inventory')
TRANSACTIONS_TABLE = os.environ.get('TRANSACTIONS_TABLE', 'blood_connect_transactions')
NOTIFICATIONS_TABLE = os.environ.get('NOTIFICATIONS_TABLE', 'blood_connect_notifications')

# Get table references
donors_table = dynamodb.Table(DONORS_TABLE)
requestors_table = dynamodb.Table(REQUESTORS_TABLE)
blood_requests_table = dynamodb.Table(BLOOD_REQUESTS_TABLE)
donations_table = dynamodb.Table(DONATIONS_TABLE)
inventory_table = dynamodb.Table(INVENTORY_TABLE)
transactions_table = dynamodb.Table(TRANSACTIONS_TABLE)
notifications_table = dynamodb.Table(NOTIFICATIONS_TABLE)

# =============================================================================
# DYNAMODB TABLE SETUP (Run once to create tables)
# =============================================================================

def create_tables():
    """Create all DynamoDB tables if they don't exist"""
    
    try:
        # Donors Table
        dynamodb.create_table(
            TableName=DONORS_TABLE,
            KeySchema=[{'AttributeName': 'donor_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[
                {'AttributeName': 'donor_id', 'AttributeType': 'S'},
                {'AttributeName': 'email', 'AttributeType': 'S'},
                {'AttributeName': 'blood_type', 'AttributeType': 'S'},
                {'AttributeName': 'city', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'email-index',
                    'KeySchema': [{'AttributeName': 'email', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                },
                {
                    'IndexName': 'blood_type-city-index',
                    'KeySchema': [
                        {'AttributeName': 'blood_type', 'KeyType': 'HASH'},
                        {'AttributeName': 'city', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                }
            ],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {DONORS_TABLE}")
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating donors table: {e}")
    
    try:
        # Requestors Table
        dynamodb.create_table(
            TableName=REQUESTORS_TABLE,
            KeySchema=[{'AttributeName': 'requestor_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[
                {'AttributeName': 'requestor_id', 'AttributeType': 'S'},
                {'AttributeName': 'email', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'email-index',
                    'KeySchema': [{'AttributeName': 'email', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                }
            ],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {REQUESTORS_TABLE}")
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating requestors table: {e}")
    
    try:
        # Blood Requests Table
        dynamodb.create_table(
            TableName=BLOOD_REQUESTS_TABLE,
            KeySchema=[{'AttributeName': 'request_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[
                {'AttributeName': 'request_id', 'AttributeType': 'S'},
                {'AttributeName': 'requestor_id', 'AttributeType': 'S'},
                {'AttributeName': 'status', 'AttributeType': 'S'},
                {'AttributeName': 'blood_type', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'requestor_id-index',
                    'KeySchema': [{'AttributeName': 'requestor_id', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                },
                {
                    'IndexName': 'status-index',
                    'KeySchema': [{'AttributeName': 'status', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                },
                {
                    'IndexName': 'blood_type-index',
                    'KeySchema': [{'AttributeName': 'blood_type', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                }
            ],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {BLOOD_REQUESTS_TABLE}")
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating blood requests table: {e}")
    
    try:
        # Donations Table
        dynamodb.create_table(
            TableName=DONATIONS_TABLE,
            KeySchema=[{'AttributeName': 'donation_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[
                {'AttributeName': 'donation_id', 'AttributeType': 'S'},
                {'AttributeName': 'donor_id', 'AttributeType': 'S'},
                {'AttributeName': 'request_id', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'donor_id-index',
                    'KeySchema': [{'AttributeName': 'donor_id', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                },
                {
                    'IndexName': 'request_id-index',
                    'KeySchema': [{'AttributeName': 'request_id', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                }
            ],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {DONATIONS_TABLE}")
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating donations table: {e}")
    
    try:
        # Inventory Table
        dynamodb.create_table(
            TableName=INVENTORY_TABLE,
            KeySchema=[{'AttributeName': 'blood_type', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'blood_type', 'AttributeType': 'S'}],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {INVENTORY_TABLE}")
        # Initialize inventory
        initialize_inventory()
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating inventory table: {e}")
    
    try:
        # Transactions Table
        dynamodb.create_table(
            TableName=TRANSACTIONS_TABLE,
            KeySchema=[{'AttributeName': 'transaction_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[{'AttributeName': 'transaction_id', 'AttributeType': 'S'}],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {TRANSACTIONS_TABLE}")
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating transactions table: {e}")
    
    try:
        # Notifications Table
        dynamodb.create_table(
            TableName=NOTIFICATIONS_TABLE,
            KeySchema=[{'AttributeName': 'notification_id', 'KeyType': 'HASH'}],
            AttributeDefinitions=[
                {'AttributeName': 'notification_id', 'AttributeType': 'S'},
                {'AttributeName': 'user_id', 'AttributeType': 'S'}
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'user_id-index',
                    'KeySchema': [{'AttributeName': 'user_id', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'},
                    'ProvisionedThroughput': {'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
                }
            ],
            ProvisionedThroughput={'ReadCapacityUnits': 5, 'WriteCapacityUnits': 5}
        )
        print(f"Created table: {NOTIFICATIONS_TABLE}")
    except ClientError as e:
        if e.response['Error']['Code'] != 'ResourceInUseException':
            print(f"Error creating notifications table: {e}")

def initialize_inventory():
    """Initialize blood inventory with default values"""
    default_inventory = {
        'A+': {'units': 50, 'last_updated': get_current_timestamp()},
        'A-': {'units': 30, 'last_updated': get_current_timestamp()},
        'B+': {'units': 45, 'last_updated': get_current_timestamp()},
        'B-': {'units': 25, 'last_updated': get_current_timestamp()},
        'AB+': {'units': 20, 'last_updated': get_current_timestamp()},
        'AB-': {'units': 15, 'last_updated': get_current_timestamp()},
        'O+': {'units': 60, 'last_updated': get_current_timestamp()},
        'O-': {'units': 35, 'last_updated': get_current_timestamp()},
    }
    
    for blood_type, data in default_inventory.items():
        try:
            inventory_table.put_item(Item={
                'blood_type': blood_type,
                'units': data['units'],
                'last_updated': data['last_updated']
            })
        except ClientError as e:
            print(f"Error initializing inventory for {blood_type}: {e}")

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
        'AB+': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
        'AB-': ['A-', 'B-', 'AB-', 'O-'],
        'O+': ['O+', 'O-'],
        'O-': ['O-']
    }
    return compatibility.get(blood_type, [blood_type])

def is_donor_eligible(donor_id):
    """Check if donor is eligible to donate (3 months gap)"""
    try:
        response = donors_table.get_item(Key={'donor_id': donor_id})
        donor = response.get('Item')
        if not donor:
            return False
        
        last_donation = donor.get('last_donation_date')
        if not last_donation or last_donation == 'Never':
            return True
        
        last_date = datetime.fromisoformat(last_donation)
        three_months_ago = datetime.now() - timedelta(days=90)
        return last_date < three_months_ago
    except ClientError:
        return False

def find_matching_donors(blood_type, city=None, urgency='normal'):
    """Find donors matching the blood type and location"""
    compatible_types = get_compatible_blood_types(blood_type)
    matching_donors = []
    
    try:
        # Scan for all donors (in production, use query with GSI)
        response = donors_table.scan()
        donors = response.get('Items', [])
        
        for donor in donors:
            donor_id = donor.get('donor_id')
            
            # Check if donor is eligible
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
        
    except ClientError as e:
        print(f"Error finding matching donors: {e}")
    
    return matching_donors

def add_notification(user_id, user_type, message, notification_type='info'):
    """Add notification for a user"""
    try:
        notif_id = generate_id('NOTIF')
        notifications_table.put_item(Item={
            'notification_id': notif_id,
            'user_id': user_id,
            'user_type': user_type,
            'message': message,
            'type': notification_type,
            'read': False,
            'created_at': get_current_timestamp()
        })
        return notif_id
    except ClientError as e:
        print(f"Error adding notification: {e}")
        return None

def get_user_notifications(user_id, user_type):
    """Get all notifications for a user"""
    try:
        response = notifications_table.query(
            IndexName='user_id-index',
            KeyConditionExpression='user_id = :uid',
            FilterExpression='user_type = :utype',
            ExpressionAttributeValues={
                ':uid': user_id,
                ':utype': user_type
            }
        )
        notifications = response.get('Items', [])
        return sorted(notifications, key=lambda x: x.get('created_at', ''), reverse=True)
    except ClientError as e:
        print(f"Error getting notifications: {e}")
        return []

def get_stats():
    """Get system statistics"""
    try:
        donors_count = donors_table.scan(Select='COUNT')['Count']
        requestors_count = requestors_table.scan(Select='COUNT')['Count']
        requests_count = blood_requests_table.scan(Select='COUNT')['Count']
        donations_count = donations_table.scan(Select='COUNT')['Count']
        
        # Count pending requests
        pending_response = blood_requests_table.query(
            IndexName='status-index',
            KeyConditionExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'pending'},
            Select='COUNT'
        )
        pending_count = pending_response['Count']
        
        # Count fulfilled requests
        fulfilled_response = blood_requests_table.query(
            IndexName='status-index',
            KeyConditionExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'fulfilled'},
            Select='COUNT'
        )
        fulfilled_count = fulfilled_response['Count']
        
        return {
            'total_donors': donors_count,
            'total_requestors': requestors_count,
            'total_requests': requests_count,
            'pending_requests': pending_count,
            'fulfilled_requests': fulfilled_count,
            'total_donations': donations_count
        }
    except ClientError as e:
        print(f"Error getting stats: {e}")
        return {
            'total_donors': 0,
            'total_requestors': 0,
            'total_requests': 0,
            'pending_requests': 0,
            'fulfilled_requests': 0,
            'total_donations': 0
        }

# =============================================================================
# FLASK ROUTES - HTML PAGES
# =============================================================================

@app.route('/')
def home():
    """Home page"""
    stats = get_stats()
    return render_template('index.html', stats=stats)

@app.route('/about')
def about():
    """About page"""
    stats = get_stats()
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
    
    try:
        response = donors_table.get_item(Key={'donor_id': donor_id})
        donor = response.get('Item')
        if not donor:
            return redirect(url_for('donor_login_page'))
        
        # Get pending blood requests matching donor's blood type
        compatible_requests = []
        compatible_types = get_compatible_blood_types(donor['blood_type'])
        
        for bt in compatible_types:
            try:
                response = blood_requests_table.query(
                    IndexName='blood_type-index',
                    KeyConditionExpression='blood_type = :bt',
                    FilterExpression='#status = :status',
                    ExpressionAttributeNames={'#status': 'status'},
                    ExpressionAttributeValues={':bt': bt, ':status': 'pending'}
                )
                compatible_requests.extend(response.get('Items', []))
            except ClientError:
                continue
        
        # Get donor's donation history
        donation_history = []
        try:
            response = donations_table.query(
                IndexName='donor_id-index',
                KeyConditionExpression='donor_id = :did',
                ExpressionAttributeValues={':did': donor_id}
            )
            donation_history = response.get('Items', [])
        except ClientError:
            pass
        
        # Get notifications
        notifications = get_user_notifications(donor_id, 'donor')
        
        return render_template('donor_dashboard.html', 
                             donor=donor, 
                             compatible_requests=compatible_requests,
                             donation_history=donation_history,
                             notifications=notifications)
    except ClientError:
        return redirect(url_for('donor_login_page'))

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
    
    try:
        response = requestors_table.get_item(Key={'requestor_id': requestor_id})
        requestor = response.get('Item')
        if not requestor:
            return redirect(url_for('requestor_login_page'))
        
        # Get requestor's blood requests
        my_requests = []
        try:
            response = blood_requests_table.query(
                IndexName='requestor_id-index',
                KeyConditionExpression='requestor_id = :rid',
                ExpressionAttributeValues={':rid': requestor_id}
            )
            my_requests = response.get('Items', [])
            
            # Get accepted donors for each request
            for req in my_requests:
                accepted_donors = []
                try:
                    donation_response = donations_table.query(
                        IndexName='request_id-index',
                        KeyConditionExpression='request_id = :reqid',
                        ExpressionAttributeValues={':reqid': req['request_id']}
                    )
                    for donation in donation_response.get('Items', []):
                        donor_response = donors_table.get_item(Key={'donor_id': donation['donor_id']})
                        donor = donor_response.get('Item')
                        if donor:
                            accepted_donors.append({
                                'donor_name': donor['name'],
                                'donor_phone': donor['phone'],
                                'donor_email': donor['email'],
                                'donor_blood_type': donor['blood_type'],
                                'accepted_at': donation['accepted_at'],
                                'status': donation['status']
                            })
                except ClientError:
                    pass
                req['accepted_donors'] = accepted_donors
        except ClientError:
            pass
        
        # Get notifications
        notifications = get_user_notifications(requestor_id, 'requestor')
        
        return render_template('requestor_dashboard.html',
                             requestor=requestor,
                             my_requests=my_requests,
                             notifications=notifications)
    except ClientError:
        return redirect(url_for('requestor_login_page'))

@app.route('/request-blood')
def request_blood_page():
    """Blood request page"""
    return render_template('request_blood.html')

@app.route('/inventory')
def inventory_page():
    """Blood inventory page"""
    try:
        response = inventory_table.scan()
        inventory = {item['blood_type']: item for item in response.get('Items', [])}
    except ClientError:
        inventory = {}
    return render_template('inventory.html', inventory=inventory)

@app.route('/find-donors')
def find_donors_page():
    """Find donors page"""
    return render_template('find_donors.html')

@app.route('/admin/dashboard')
def admin_dashboard():
    """Admin dashboard page"""
    stats = get_stats()
    try:
        response = inventory_table.scan()
        inventory = {item['blood_type']: item for item in response.get('Items', [])}
    except ClientError:
        inventory = {}
    stats['inventory'] = inventory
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
    try:
        response = donors_table.query(
            IndexName='email-index',
            KeyConditionExpression='email = :email',
            ExpressionAttributeValues={':email': data['email']}
        )
        if response.get('Items'):
            return jsonify({'success': False, 'message': 'Email already registered'}), 400
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    
    # Generate donor ID
    donor_id = generate_id('DONOR')
    
    # Calculate age
    age = calculate_age(data['date_of_birth'])
    
    # Create donor record
    donor_item = {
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
    
    try:
        donors_table.put_item(Item=donor_item)
        return jsonify({
            'success': True,
            'message': 'Donor registered successfully',
            'donor_id': donor_id,
            'donor': donor_item
        }), 201
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/donor/login', methods=['POST'])
def login_donor():
    """Login donor"""
    data = request.get_json()
    email = data.get('email')
    donor_id = data.get('donor_id')
    
    try:
        donor = None
        if donor_id:
            response = donors_table.get_item(Key={'donor_id': donor_id})
            donor = response.get('Item')
        elif email:
            response = donors_table.query(
                IndexName='email-index',
                KeyConditionExpression='email = :email',
                ExpressionAttributeValues={':email': email}
            )
            items = response.get('Items', [])
            if items:
                donor = items[0]
        
        if donor:
            session['donor_id'] = donor['donor_id']
            return jsonify({
                'success': True,
                'message': 'Login successful',
                'donor': donor
            })
        
        return jsonify({'success': False, 'message': 'Donor not found'}), 404
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/donor/logout', methods=['POST'])
def logout_donor():
    """Logout donor"""
    session.pop('donor_id', None)
    return jsonify({'success': True, 'message': 'Logout successful'})

@app.route('/api/donor/profile', methods=['GET'])
def get_donor_profile():
    """Get donor profile"""
    donor_id = request.args.get('donor_id') or session.get('donor_id')
    
    if not donor_id:
        return jsonify({'success': False, 'message': 'Donor ID required'}), 400
    
    try:
        response = donors_table.get_item(Key={'donor_id': donor_id})
        donor = response.get('Item')
        
        if not donor:
            return jsonify({'success': False, 'message': 'Donor not found'}), 404
        
        return jsonify({
            'success': True,
            'donor': donor
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/donor/update', methods=['PUT'])
def update_donor():
    """Update donor profile"""
    donor_id = session.get('donor_id')
    if not donor_id:
        return jsonify({'success': False, 'message': 'Not logged in'}), 401
    
    data = request.get_json()
    
    # Update allowed fields
    allowed_fields = ['phone', 'city', 'address', 'emergency_contact', 'medical_conditions']
    update_expr = 'SET '
    expr_values = {}
    expr_names = {}
    
    for i, field in enumerate(allowed_fields):
        if field in data:
            if i > 0:
                update_expr += ', '
            update_expr += f'#{field} = :{field}'
            expr_values[f':{field}'] = data[field]
            expr_names[f'#{field}'] = field
    
    if not expr_values:
        return jsonify({'success': False, 'message': 'No fields to update'}), 400
    
    try:
        response = donors_table.update_item(
            Key={'donor_id': donor_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values,
            ReturnValues='ALL_NEW'
        )
        return jsonify({
            'success': True,
            'message': 'Profile updated successfully',
            'donor': response['Attributes']
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/donors', methods=['GET'])
def get_all_donors():
    """Get all donors"""
    blood_type = request.args.get('blood_type')
    city = request.args.get('city')
    
    try:
        if blood_type and city:
            # Use GSI for blood_type + city query
            response = donors_table.query(
                IndexName='blood_type-city-index',
                KeyConditionExpression='blood_type = :bt AND city = :city',
                ExpressionAttributeValues={':bt': blood_type, ':city': city}
            )
            donors_list = response.get('Items', [])
        elif blood_type:
            # Filter by blood type
            response = donors_table.scan(
                FilterExpression='blood_type = :bt',
                ExpressionAttributeValues={':bt': blood_type}
            )
            donors_list = response.get('Items', [])
        elif city:
            # Filter by city
            response = donors_table.scan(
                FilterExpression='city = :city',
                ExpressionAttributeValues={':city': city}
            )
            donors_list = response.get('Items', [])
        else:
            response = donors_table.scan()
            donors_list = response.get('Items', [])
        
        return jsonify({
            'success': True,
            'count': len(donors_list),
            'donors': donors_list
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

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
    try:
        response = requestors_table.query(
            IndexName='email-index',
            KeyConditionExpression='email = :email',
            ExpressionAttributeValues={':email': data['email']}
        )
        if response.get('Items'):
            return jsonify({'success': False, 'message': 'Email already registered'}), 400
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500
    
    requestor_id = generate_id('REQTR')
    
    requestor_item = {
        'requestor_id': requestor_id,
        'name': data['name'],
        'email': data['email'],
        'phone': data['phone'],
        'city': data['city'],
        'address': data['address'],
        'organization': data.get('organization', 'Individual'),
        'registered_at': get_current_timestamp()
    }
    
    try:
        requestors_table.put_item(Item=requestor_item)
        return jsonify({
            'success': True,
            'message': 'Requestor registered successfully',
            'requestor_id': requestor_id,
            'requestor': requestor_item
        }), 201
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/requestor/login', methods=['POST'])
def login_requestor():
    """Login requestor"""
    data = request.get_json()
    email = data.get('email')
    requestor_id = data.get('requestor_id')
    
    try:
        requestor = None
        if requestor_id:
            response = requestors_table.get_item(Key={'requestor_id': requestor_id})
            requestor = response.get('Item')
        elif email:
            response = requestors_table.query(
                IndexName='email-index',
                KeyConditionExpression='email = :email',
                ExpressionAttributeValues={':email': email}
            )
            items = response.get('Items', [])
            if items:
                requestor = items[0]
        
        if requestor:
            session['requestor_id'] = requestor['requestor_id']
            return jsonify({
                'success': True,
                'message': 'Login successful',
                'requestor': requestor
            })
        
        return jsonify({'success': False, 'message': 'Requestor not found'}), 404
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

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
    
    request_item = {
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
        'urgency': data['urgency'],
        'reason': data.get('reason', ''),
        'status': 'pending',
        'created_at': get_current_timestamp(),
        'fulfilled_at': None,
        'notes': data.get('notes', '')
    }
    
    try:
        blood_requests_table.put_item(Item=request_item)
        
        # Find matching donors and notify them
        matching_donors = find_matching_donors(data['blood_type'], data['city'], data['urgency'])
        
        # Add notifications for matching donors
        for donor in matching_donors[:10]:
            message = f"Urgent blood request: {data['units_needed']} units of {data['blood_type']} needed at {data['hospital_name']}, {data['city']}"
            add_notification(donor['donor_id'], 'donor', message, 'urgent' if data['urgency'] == 'critical' else 'request')
        
        return jsonify({
            'success': True,
            'message': 'Blood request created successfully',
            'request_id': request_id,
            'matching_donors_count': len(matching_donors),
            'request': request_item
        }), 201
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/blood-requests', methods=['GET'])
def get_blood_requests():
    """Get all blood requests"""
    status = request.args.get('status')
    blood_type = request.args.get('blood_type')
    city = request.args.get('city')
    
    try:
        if status:
            response = blood_requests_table.query(
                IndexName='status-index',
                KeyConditionExpression='#status = :status',
                ExpressionAttributeNames={'#status': 'status'},
                ExpressionAttributeValues={':status': status}
            )
            requests_list = response.get('Items', [])
        elif blood_type:
            response = blood_requests_table.query(
                IndexName='blood_type-index',
                KeyConditionExpression='blood_type = :bt',
                ExpressionAttributeValues={':bt': blood_type}
            )
            requests_list = response.get('Items', [])
        else:
            response = blood_requests_table.scan()
            requests_list = response.get('Items', [])
        
        # Filter by city if specified
        if city:
            requests_list = [r for r in requests_list if r.get('city', '').lower() == city.lower()]
        
        return jsonify({
            'success': True,
            'count': len(requests_list),
            'requests': sorted(requests_list, key=lambda x: x.get('created_at', ''), reverse=True)
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/blood-request/<request_id>', methods=['GET'])
def get_blood_request(request_id):
    """Get specific blood request"""
    try:
        response = blood_requests_table.get_item(Key={'request_id': request_id})
        request_data = response.get('Item')
        
        if not request_data:
            return jsonify({'success': False, 'message': 'Request not found'}), 404
        
        # Get accepted donors for this request
        accepted_donors = []
        try:
            donation_response = donations_table.query(
                IndexName='request_id-index',
                KeyConditionExpression='request_id = :reqid',
                ExpressionAttributeValues={':reqid': request_id}
            )
            for donation in donation_response.get('Items', []):
                donor_response = donors_table.get_item(Key={'donor_id': donation['donor_id']})
                donor = donor_response.get('Item')
                if donor:
                    accepted_donors.append({
                        'donor_id': donor['donor_id'],
                        'donor_name': donor['name'],
                        'donor_phone': donor['phone'],
                        'donor_email': donor['email'],
                        'donor_blood_type': donor['blood_type'],
                        'units_donated': donation.get('units_donated', 1),
                        'accepted_at': donation['accepted_at'],
                        'status': donation['status'],
                        'donation_id': donation['donation_id']
                    })
        except ClientError:
            pass
        
        request_data['accepted_donors'] = accepted_donors
        remaining = request_data['units_needed'] - request_data['units_received']
        request_data['units_remaining'] = max(0, remaining)
        
        return jsonify({
            'success': True,
            'request': request_data
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/blood-request/<request_id>/cancel', methods=['PUT'])
def cancel_blood_request(request_id):
    """Cancel a blood request"""
    try:
        blood_requests_table.update_item(
            Key={'request_id': request_id},
            UpdateExpression='SET #status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'cancelled'}
        )
        return jsonify({
            'success': True,
            'message': 'Request cancelled successfully'
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API ROUTES - DONATION ACCEPTANCE
# =============================================================================

@app.route('/api/donation/accept', methods=['POST'])
def accept_donation():
    """Donor accepts a blood request"""
    data = request.get_json()
    
    donor_id = data.get('donor_id') or session.get('donor_id')
    request_id = data.get('request_id')
    units_donated = data.get('units_donated', 1)
    
    if not donor_id:
        return jsonify({'success': False, 'message': 'Donor not logged in'}), 401
    
    if not request_id:
        return jsonify({'success': False, 'message': 'Request ID required'}), 400
    
    try:
        # Validate and convert units
        try:
            units_donated = int(units_donated)
        except (ValueError, TypeError):
            units_donated = 1
        
        if units_donated < 1:
            return jsonify({'success': False, 'message': 'Units donated must be at least 1'}), 400
        
        # Get donor and request
        donor_response = donors_table.get_item(Key={'donor_id': donor_id})
        donor = donor_response.get('Item')
        if not donor:
            return jsonify({'success': False, 'message': 'Donor not found'}), 404
        
        request_response = blood_requests_table.get_item(Key={'request_id': request_id})
        blood_request = request_response.get('Item')
        if not blood_request:
            return jsonify({'success': False, 'message': 'Blood request not found'}), 404
        
        # Check if donor already accepted this request
        donation_check = donations_table.query(
            IndexName='donor_id-index',
            KeyConditionExpression='donor_id = :did',
            FilterExpression='request_id = :reqid',
            ExpressionAttributeValues={':did': donor_id, ':reqid': request_id}
        )
        if donation_check.get('Items'):
            return jsonify({'success': False, 'message': 'You have already accepted this request'}), 400
        
        # Create donation record
        donation_id = generate_id('DONATION')
        donation_item = {
            'donation_id': donation_id,
            'donor_id': donor_id,
            'request_id': request_id,
            'requestor_id': blood_request.get('requestor_id'),
            'units_donated': units_donated,
            'status': 'accepted',
            'accepted_at': get_current_timestamp(),
            'completed_at': None,
            'notes': data.get('notes', '')
        }
        donations_table.put_item(Item=donation_item)
        
        # Update donor's last donation date
        donors_table.update_item(
            Key={'donor_id': donor_id},
            UpdateExpression='SET last_donation_date = :date, total_donations = if_not_exists(total_donations, :zero) + :inc',
            ExpressionAttributeValues={':date': get_current_timestamp(), ':zero': 0, ':inc': 1}
        )
        
        # Update request's units received
        new_units = blood_request.get('units_received', 0) + units_donated
        update_expr = 'SET units_received = :units'
        expr_values = {':units': new_units}
        
        if new_units >= blood_request['units_needed']:
            update_expr += ', #status = :status, fulfilled_at = :ftime'
            expr_values[':status'] = 'fulfilled'
            expr_values[':ftime'] = get_current_timestamp()
        
        blood_requests_table.update_item(
            Key={'request_id': request_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues=expr_values
        )
        
        # Notify requestor
        requestor_id = blood_request.get('requestor_id')
        if requestor_id:
            status_message = "fulfilled" if new_units >= blood_request['units_needed'] else f"{blood_request['units_needed'] - new_units} units still needed"
            detailed_message = f"Great news! {donor['name']} (Blood Type: {donor['blood_type']}) has accepted to donate {units_donated} unit(s). "
            detailed_message += f"Total Required: {blood_request['units_needed']} units | Received: {new_units} units | Status: {status_message}. Contact: {donor['phone']}"
            add_notification(requestor_id, 'requestor', detailed_message, 'success')
        
        return jsonify({
            'success': True,
            'message': f'You have successfully accepted the blood request and committed {units_donated} unit(s).',
            'donation_id': donation_id,
            'remaining_units': max(0, blood_request['units_needed'] - new_units),
            'units_received': new_units,
            'units_needed': blood_request['units_needed'],
            'request_status': 'fulfilled' if new_units >= blood_request['units_needed'] else 'pending'
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/donation/complete', methods=['PUT'])
def complete_donation():
    """Mark donation as completed"""
    data = request.get_json()
    donation_id = data.get('donation_id')
    
    if not donation_id:
        return jsonify({'success': False, 'message': 'Donation ID required'}), 400
    
    try:
        # Get donation details
        donation_response = donations_table.get_item(Key={'donation_id': donation_id})
        donation = donation_response.get('Item')
        
        if not donation:
            return jsonify({'success': False, 'message': 'Donation not found'}), 404
        
        # Update donation status
        donations_table.update_item(
            Key={'donation_id': donation_id},
            UpdateExpression='SET #status = :status, completed_at = :ctime',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'completed', ':ctime': get_current_timestamp()}
        )
        
        # Add blood to inventory
        donor_id = donation['donor_id']
        units_donated = donation.get('units_donated', 1)
        donor_response = donors_table.get_item(Key={'donor_id': donor_id})
        donor = donor_response.get('Item')
        
        if donor:
            blood_type = donor['blood_type']
            inventory_table.update_item(
                Key={'blood_type': blood_type},
                UpdateExpression='SET units = units + :units, last_updated = :time',
                ExpressionAttributeValues={':units': units_donated, ':time': get_current_timestamp()}
            )
        
        return jsonify({
            'success': True,
            'message': 'Donation marked as completed'
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/donor/donations', methods=['GET'])
def get_donor_donations():
    """Get donation history for a donor"""
    donor_id = request.args.get('donor_id') or session.get('donor_id')
    
    if not donor_id:
        return jsonify({'success': False, 'message': 'Donor ID required'}), 400
    
    try:
        response = donations_table.query(
            IndexName='donor_id-index',
            KeyConditionExpression='donor_id = :did',
            ExpressionAttributeValues={':did': donor_id}
        )
        donations = response.get('Items', [])
        
        # Add request details
        for donation in donations:
            req_response = blood_requests_table.get_item(Key={'request_id': donation['request_id']})
            donation['request_details'] = req_response.get('Item', {})
        
        return jsonify({
            'success': True,
            'donations': sorted(donations, key=lambda x: x.get('accepted_at', ''), reverse=True)
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API ROUTES - BLOOD INVENTORY MANAGEMENT
# =============================================================================

@app.route('/api/inventory', methods=['GET'])
def get_inventory():
    """Get blood inventory"""
    try:
        response = inventory_table.scan()
        inventory = {item['blood_type']: item for item in response.get('Items', [])}
        return jsonify({
            'success': True,
            'inventory': inventory
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/inventory/update', methods=['PUT'])
def update_inventory():
    """Update blood inventory (add/remove units)"""
    data = request.get_json()
    blood_type = data.get('blood_type')
    units = data.get('units', 0)
    operation = data.get('operation', 'add')
    
    if not blood_type:
        return jsonify({'success': False, 'message': 'Blood type required'}), 400
    
    try:
        if operation == 'add':
            inventory_table.update_item(
                Key={'blood_type': blood_type},
                UpdateExpression='SET units = units + :units, last_updated = :time',
                ExpressionAttributeValues={':units': units, ':time': get_current_timestamp()}
            )
        elif operation == 'remove':
            # Check current inventory
            response = inventory_table.get_item(Key={'blood_type': blood_type})
            current = response.get('Item', {})
            if current.get('units', 0) < units:
                return jsonify({'success': False, 'message': 'Insufficient units in inventory'}), 400
            
            inventory_table.update_item(
                Key={'blood_type': blood_type},
                UpdateExpression='SET units = units - :units, last_updated = :time',
                ExpressionAttributeValues={':units': units, ':time': get_current_timestamp()}
            )
        
        # Record transaction
        transaction_id = generate_id('TRANS')
        transactions_table.put_item(Item={
            'transaction_id': transaction_id,
            'blood_type': blood_type,
            'units': units,
            'operation': operation,
            'timestamp': get_current_timestamp(),
            'notes': data.get('notes', '')
        })
        
        # Get updated inventory
        response = inventory_table.get_item(Key={'blood_type': blood_type})
        return jsonify({
            'success': True,
            'message': 'Inventory updated successfully',
            'inventory': response.get('Item', {})
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/inventory/donate-to-request', methods=['POST'])
def donate_from_inventory():
    """Donate blood from inventory to a requestor"""
    data = request.get_json()
    request_id = data.get('request_id')
    blood_type = data.get('blood_type')
    units = data.get('units', 1)
    
    if not request_id:
        return jsonify({'success': False, 'message': 'Request ID required'}), 400
    
    if not blood_type:
        return jsonify({'success': False, 'message': 'Blood type required'}), 400
    
    try:
        # Get request
        request_response = blood_requests_table.get_item(Key={'request_id': request_id})
        blood_request = request_response.get('Item')
        
        if not blood_request:
            return jsonify({'success': False, 'message': 'Blood request not found'}), 404
        
        # Check inventory
        inventory_response = inventory_table.get_item(Key={'blood_type': blood_type})
        inventory = inventory_response.get('Item', {})
        
        if inventory.get('units', 0) < units:
            return jsonify({
                'success': False,
                'message': f'Insufficient inventory. Available: {inventory.get("units", 0)} units'
            }), 400
        
        # Deduct from inventory
        inventory_table.update_item(
            Key={'blood_type': blood_type},
            UpdateExpression='SET units = units - :units, last_updated = :time',
            ExpressionAttributeValues={':units': units, ':time': get_current_timestamp()}
        )
        
        # Update request
        new_units = blood_request.get('units_received', 0) + units
        update_expr = 'SET units_received = :units'
        expr_values = {':units': new_units}
        
        if new_units >= blood_request['units_needed']:
            update_expr += ', #status = :status, fulfilled_at = :ftime'
            expr_values[':status'] = 'fulfilled'
            expr_values[':ftime'] = get_current_timestamp()
        
        blood_requests_table.update_item(
            Key={'request_id': request_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues=expr_values
        )
        
        # Record transaction
        transaction_id = generate_id('TRANS')
        transactions_table.put_item(Item={
            'transaction_id': transaction_id,
            'request_id': request_id,
            'blood_type': blood_type,
            'units': units,
            'operation': 'donate_to_request',
            'timestamp': get_current_timestamp(),
            'notes': f'Donated {units} units of {blood_type} to request {request_id}'
        })
        
        # Notify requestor
        requestor_id = blood_request.get('requestor_id')
        if requestor_id:
            message = f"Good news! {units} unit(s) of {blood_type} blood have been allocated from our inventory for your request."
            add_notification(requestor_id, 'requestor', message, 'success')
        
        # Get updated inventory
        inventory_response = inventory_table.get_item(Key={'blood_type': blood_type})
        
        return jsonify({
            'success': True,
            'message': f'Successfully donated {units} unit(s) of {blood_type} from inventory',
            'remaining_units': inventory_response.get('Item', {}).get('units', 0),
            'request_status': 'fulfilled' if new_units >= blood_request['units_needed'] else 'pending'
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/inventory/transactions', methods=['GET'])
def get_inventory_transactions():
    """Get inventory transaction history"""
    try:
        response = transactions_table.scan()
        transactions = response.get('Items', [])
        return jsonify({
            'success': True,
            'transactions': sorted(transactions, key=lambda x: x.get('timestamp', ''), reverse=True)
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API ROUTES - NOTIFICATIONS
# =============================================================================

@app.route('/api/notifications', methods=['GET'])
def get_notifications():
    """Get notifications for a user"""
    user_id = request.args.get('user_id')
    user_type = request.args.get('user_type')
    
    if not user_id or not user_type:
        return jsonify({'success': False, 'message': 'User ID and type required'}), 400
    
    try:
        notifications = get_user_notifications(user_id, user_type)
        return jsonify({
            'success': True,
            'count': len(notifications),
            'notifications': notifications
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/mark-read', methods=['PUT'])
def mark_notifications_read():
    """Mark notifications as read"""
    data = request.get_json()
    notification_ids = data.get('notification_ids', [])
    
    try:
        for notif_id in notification_ids:
            notifications_table.update_item(
                Key={'notification_id': notif_id},
                UpdateExpression='SET #read = :read',
                ExpressionAttributeNames={'#read': 'read'},
                ExpressionAttributeValues={':read': True}
            )
        return jsonify({'success': True, 'message': 'Notifications marked as read'})
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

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
    
    try:
        # Get donors
        donors_response = donors_table.scan(
            FilterExpression='blood_type = :bt',
            ExpressionAttributeValues={':bt': blood_type}
        )
        donors = donors_response.get('Items', [])
        
        # Get pending requests
        requests_response = blood_requests_table.query(
            IndexName='blood_type-index',
            KeyConditionExpression='blood_type = :bt',
            FilterExpression='#status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':bt': blood_type, ':status': 'pending'}
        )
        requests = requests_response.get('Items', [])
        
        # Get inventory
        inventory_response = inventory_table.get_item(Key={'blood_type': blood_type})
        inventory = inventory_response.get('Item', {})
        
        return jsonify({
            'success': True,
            'blood_type': blood_type,
            'available_donors': len(donors),
            'pending_requests': len(requests),
            'inventory_units': inventory.get('units', 0),
            'donors': donors,
            'requests': requests
        })
    except ClientError as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# =============================================================================
# API ROUTES - STATISTICS & DASHBOARD
# =============================================================================

@app.route('/api/statistics', methods=['GET'])
def get_statistics():
    """Get system statistics"""
    stats = get_stats()
    return jsonify({
        'success': True,
        'statistics': stats
    })

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint for load balancers"""
    try:
        # Quick check to verify DynamoDB connection
        donors_table.scan(Limit=1)
        return jsonify({
            'status': 'healthy',
            'service': 'blood-connect-api',
            'timestamp': get_current_timestamp()
        })
    except ClientError as e:
        return jsonify({
            'status': 'unhealthy',
            'error': str(e),
            'timestamp': get_current_timestamp()
        }), 503

# =============================================================================
# INITIALIZATION
# =============================================================================

@app.before_first_request
def initialize():
    """Initialize tables on first request"""
    # Uncomment the line below to auto-create tables on first request
    # create_tables()
    pass

# =============================================================================
# MAIN
# =============================================================================

if __name__ == '__main__':
    # For local development
    # To create tables, run: python aws_app.py --create-tables
    import sys
    if '--create-tables' in sys.argv:
        create_tables()
        print("Tables created successfully!")
    else:
        # Get port from environment variable (for Elastic Beanstalk/EC2)
        port = int(os.environ.get('PORT', 5000))
        # Bind to 0.0.0.0 for EC2 accessibility
        app.run(host='0.0.0.0', port=port, debug=False)
