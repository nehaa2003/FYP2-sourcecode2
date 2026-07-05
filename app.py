from flask import Flask, render_template, request, redirect, url_for, session, jsonify, Response
import qrcode
import os
import qrcode.image.svg
import hashlib
import csv
import cv2
import base64
import numpy as np
import random
import mysql.connector
import requests
import sys
import json
print(sys.executable)
from blockchain import get_total_blockchain_records, get_blockchain_record
from datetime import datetime, timedelta
from blockchain import (
    store_iot_hash,
    add_batch_to_blockchain,
    update_batch_to_blockchain,
    create_blockchain_record
)
from blockchain import store_iot_hash
from io import StringIO
from flask import Response
from flask import request, jsonify
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask import jsonify

app = Flask(__name__)
app.secret_key = "flishy_secret_key"
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024


def detect_fish_condition(image_path):

    image = cv2.imread(image_path)

    if image is None:
        return "Unknown"

    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    brightness = np.mean(hsv[:, :, 2])
    saturation = np.mean(hsv[:, :, 1])

    if brightness > 120 and saturation > 50:
        return "Fresh"

    elif brightness > 80:
        return "Moderate"

    else:
        return "Spoiled"

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="flishy"
    )

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True

app.config['MAIL_USERNAME'] = 'ytbaksian@gmail.com'

app.config['MAIL_PASSWORD'] = 'pphxpjgvpskujxng'

app.config['MAIL_DEFAULT_SENDER'] = 'flishy.system@gmail.com'

mail = Mail(app)

def generate_blockchain_hash(data):
    
    record = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(record.encode()).hexdigest()

def generate_hash(batch_id, fish_type, catch_date, catch_location, quantity, status):
    data = {
        "batch_id": batch_id,
        "fish_type": fish_type,
        "catch_date": str(catch_date),
        "catch_location": catch_location,
        "quantity": quantity,
        "status": status
    }

    return generate_blockchain_hash(data)

def analyze_fish_image(image_path, entered_quantity):

    image = cv2.imread(image_path)

    if image is None:
        return "Unknown", 0, "Unable to analyze image"

    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

    brightness = np.mean(hsv[:, :, 2])
    saturation = np.mean(hsv[:, :, 1])

    if brightness > 120 and saturation > 50:
        fish_condition = "Fresh"
    elif brightness > 80:
        fish_condition = "Moderate"
    else:
        fish_condition = "Spoiled"

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (7, 7), 0)

    _, thresh = cv2.threshold(
        blur,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    contours, _ = cv2.findContours(
        thresh,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    fish_count = 0

    for contour in contours:
        area = cv2.contourArea(contour)

        if area > 1500:
            fish_count += 1

    entered_quantity = int(entered_quantity)

    if fish_count == entered_quantity:
        match_status = "Quantity Matched"
    else:
        match_status = "Quantity Mismatch"

    return fish_condition, fish_count, match_status

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['GET','POST'])
def register():

    message=""

    if request.method=="POST":

        username=request.form['username'].strip().upper()
        email=request.form['email']
        password=request.form['password']
        role=request.form['role']

        import re
        if not re.match(r'^[A-Z0-9]+$', username):
            return render_template(
                'register.html',
                message="Username can only contain letters and numbers. No spaces or special characters."
                )
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            "SELECT * FROM users WHERE email=%s",
            (email,)
            )
        
        existing_user = cursor.fetchone()
        conn.close()
        
        if existing_user:
            return render_template(
                'register.html',
                message="This email is already registered."
                )
            
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE username=%s",
            (username,)
            )
        existing_username = cursor.fetchone()
        conn.close()
        
        if existing_username:
            return render_template(
                'register.html',
                message="This username is already taken."
                )

        otp=str(
        random.randint(
        100000,
        999999
        )
        )

        session['pending_username']=username
        session['pending_email']=email
        session['pending_password']=password
        session['pending_role']=role

        session['otp']=otp

        msg=Message(
        "FLISHY Verification Code",
        recipients=[email]
        )

        msg.body=f"""

Hello,

Your FLISHY verification code is:

{otp}

Please enter this code to continue registration.

"""

        mail.send(msg)

        return redirect(
        url_for(
        'verify_otp'
        )
        )

    return render_template(
    'register.html',
    message=message
    )

@app.route(
'/verify_otp',
methods=['GET','POST']
)

def verify_otp():

    message=""

    if request.method=="POST":

        entered=request.form['otp']

        if entered==session.get('otp'):

            username=session[
            'pending_username'
            ]

            email=session[
            'pending_email'
            ]

            password=session[
            'pending_password'
            ]

            role=session[
            'pending_role'
            ]

            hashed_password=generate_password_hash(
            password
            )

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute(
                "SELECT * FROM users WHERE email=%s",
                (email,)
                )
            
            existing_user = cursor.fetchone()
            
            if existing_user:
                
                conn.close()
                message = "This email is already registered. Please login instead."
                return render_template(
                    'verify_otp.html',
                    message=message
                    )
                
            cursor.execute(
                "SELECT * FROM users WHERE username=%s",
                (username,)
                )
            
            existing_username = cursor.fetchone()
            
            if existing_username:
                conn.close()
                message = "This username is already taken."
                return render_template(
                    'verify_otp.html',
                    message=message
                    )

            cursor.execute(
            '''
            INSERT INTO users
            (
            username,
            email,
            password,
            role
            )

            VALUES
            (%s,%s,%s,%s)
            ''',
            (
            username,
            email,
            hashed_password,
            role
            )
            )

            conn.commit()
            conn.close()

            session.pop(
            'otp',
            None
            )

            return redirect(
            url_for(
            'login'
            )
            )

        else:

            message="Wrong OTP"

    return render_template(
    'verify_otp.html',
    message=message
    )

@app.route('/login', methods=['GET', 'POST'])
def login():

    message = ""

    if request.method == 'POST':

        email = request.form['email']
        password = request.form['password']

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT username, password, role, status
            FROM users
            WHERE email=%s
            """,
            (email,)
        )

        user = cursor.fetchone()

        conn.close()

        if user and check_password_hash(user[1], password):

            if user[3] == "Suspended":
                return render_template(
        "login.html",
        message="Your account has been suspended. Submit a request to contact admin.",
        suspended=True,
        email=email
    )

            session['username'] = user[0]
            session['role'] = user[2]

            return redirect(url_for('dashboard'))

        else:

            message = "Invalid email or password!"

    return render_template(
        'login.html',
        message=message
    )

@app.route('/request_unsuspend', methods=['POST'])
def request_unsuspend():

    email = request.form.get('email')
    reason = request.form.get('reason')

    if not reason:
        return render_template(
            "login.html",
            message="Please enter a reason before submitting the request.",
            suspended=True,
            email=email
        )

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO unsuspend_requests
        (email, reason, status, created_at)
        VALUES (%s, %s, %s, %s)
    """, (
        email,
        reason,
        "Pending",
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ))

    conn.commit()
    conn.close()

    return render_template(
        "login.html",
        message="Your request has been sent to admin. Please wait for approval."
    )

@app.route('/unsuspend_requests')
def unsuspend_requests():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM unsuspend_requests
        ORDER BY id DESC
    """)

    requests = cursor.fetchall()

    conn.close()

    return render_template(
        "unsuspend_requests.html",
        requests=requests
    )

@app.route('/approve_unsuspend/<int:request_id>', methods=['POST'])
def approve_unsuspend(request_id):

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT email
        FROM unsuspend_requests
        WHERE id=%s
    """, (request_id,))

    request_data = cursor.fetchone()

    if request_data:

        cursor.execute("""
            UPDATE users
            SET status='Active'
            WHERE email=%s
        """, (request_data['email'],))

        cursor.execute("""
            UPDATE unsuspend_requests
            SET status='Approved'
            WHERE id=%s
        """, (request_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('unsuspend_requests'))

@app.route('/dashboard')
def dashboard():

    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    # Total batches
    cursor.execute("""
        SELECT COUNT(*)
        FROM fish_batches
    """)
    total_batches = cursor.fetchone()[0]

    # Caught batches
    cursor.execute("""
        SELECT COUNT(*)
        FROM fish_batches
        WHERE status = 'Caught'
    """)
    caught_batches = cursor.fetchone()[0]

    # Transit batches
    cursor.execute("""
        SELECT COUNT(*)
        FROM fish_batches
        WHERE status = 'In Transit'
    """)
    transit_batches = cursor.fetchone()[0]

    # Delivered batches
    cursor.execute("""
        SELECT COUNT(*)
        FROM fish_batches
        WHERE status = 'Delivered'
    """)
    delivered_batches = cursor.fetchone()[0]

    # Cold chain alerts
    cursor.execute("""
        SELECT COUNT(DISTINCT batch_id)
        FROM iot_data
        WHERE temperature > 35
    """)
    cold_chain_alerts = cursor.fetchone()[0]

    # Alert batches
    cursor.execute("""
        SELECT batch_id, MAX(temperature) AS temperature
        FROM iot_data
        WHERE temperature > 35
        GROUP BY batch_id
        ORDER BY MAX(id) DESC
        LIMIT 5
    """)
    alert_batches = cursor.fetchall()

    # Recent activity
    cursor.execute("""
        SELECT batch_id,
               action,
               changed_by,
               changed_at
        FROM batch_history
        ORDER BY id DESC
        LIMIT 10
    """)
    recent_activity = cursor.fetchall()

    # Latest GPS
    cursor.execute("""
        SELECT latitude, longitude
        FROM gps_tracking
        ORDER BY id DESC
        LIMIT 1
    """)
    latest_gps = cursor.fetchone()

    cursor.execute("""
    SELECT COUNT(*)
    FROM blockchain_alerts
    WHERE status IN ('Unresolved', 'Restored')
                   """)
    
    notification_count = cursor.fetchone()[0]

    if latest_gps:
        map_lat = latest_gps[0]
        map_lng = latest_gps[1]
    else:
        map_lat = 2.920907
        map_lng = 101.632365

    # Notification count
    cursor.execute("""
                   SELECT
                   (
                   (SELECT COUNT(*) FROM edit_requests WHERE status='Pending')
                   +
                   (SELECT COUNT(*) FROM unsuspend_requests WHERE status='Pending')
                   ) AS total_notifications
                   """)
    
    notification_count = cursor.fetchone()[0]

    conn.close()

    return render_template(
        'dashboard.html',
        username=session['username'],
        role=session['role'],
        total_batches=total_batches,
        caught_batches=caught_batches,
        transit_batches=transit_batches,
        delivered_batches=delivered_batches,
        cold_chain_alerts=cold_chain_alerts,
        alert_batches=alert_batches,
        recent_activity=recent_activity,
        notification_count=notification_count,
        map_lat=map_lat,
        map_lng=map_lng,
        chart_data=[
            caught_batches,
            transit_batches,
            delivered_batches,
            cold_chain_alerts
        ]
    )

@app.route('/add_batch', methods=['GET', 'POST'])
def add_batch():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Fisherman':
        return "Access Denied: Only Fisherman can add batches."

    message = ""

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT fisherman_id, vessel, license_no
        FROM users
        WHERE username=%s
    """, (session['username'],))

    profile = cursor.fetchone()
    print(profile)

    profile_incomplete = (
        not profile['fisherman_id']
        or not profile['vessel']
        or not profile['license_no']
    )

    conn.close()

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM fish_batches
    """)

    total = cursor.fetchone()[0]
    batch_id = f"FLISHY-{1000 + total + 1}"

    conn.close()

    if request.method == 'POST':

        if profile_incomplete:

            message = "Please complete your fisherman profile before creating a batch."

            return render_template(
                'add_batch.html',
                message=message,
                batch_id=batch_id,
                profile_incomplete=True
            )

        fish_type = request.form['fish_type']
        catch_date = request.form['catch_date']
        catch_location = request.form['catch_location']
        latitude = request.form['latitude']
        longitude = request.form['longitude']
        quantity = request.form['quantity']
        fishing_vessel = request.form['fishing_vessel']
        catch_method = request.form['catch_method']
        status = "Caught"
        captured_image = request.form.get('captured_image')
        
        if not captured_image:
            message = "Please open live camera and capture fish condition before saving."
            
            return render_template(
                'add_batch.html',
                message=message,
                batch_id=batch_id,
                profile_incomplete=profile_incomplete
            )
        
        image_data = captured_image.split(",")[1]
        image_bytes = base64.b64decode(image_data)
        
        upload_folder = os.path.join("static", "fish_images")
        os.makedirs(upload_folder, exist_ok=True)
        
        fish_image_filename = f"{batch_id}.jpg"
        fish_image_path = os.path.join(upload_folder, fish_image_filename)
        
        with open(fish_image_path, "wb") as file:
            file.write(image_bytes)
            
        fish_condition, estimated_fish_count, quantity_match_status = analyze_fish_image(
            fish_image_path,
            quantity
            )

        if not quantity.isdigit() or int(quantity) <= 0:

            message = "Quantity must be a positive number."

            return render_template(
                'add_batch.html',
                message=message,
                batch_id=batch_id,
                profile_incomplete=profile_incomplete
            )

        blockchain_hash = generate_hash(
            batch_id,
            fish_type,
            catch_date,
            catch_location,
            quantity,
            status
        )

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
                       INSERT INTO fish_batches
                       (batch_id, fish_type, catch_date, catch_location, quantity,
                       available_quantity,
                       status, blockchain_hash, created_by, latitude, longitude,
                       fishing_vessel, catch_method, fish_image, fish_condition,
                       estimated_fish_count, quantity_match_status)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                       """, (
                           batch_id,
                           fish_type,
                           catch_date,
                           catch_location,
                           quantity,
                           quantity,
                           status,
                           blockchain_hash,
                           session['username'],
                           latitude,
                           longitude,
                           fishing_vessel,
                           catch_method,
                           fish_image_path,
                           fish_condition,
                           estimated_fish_count,
                           quantity_match_status
                           ))
        
        

        cursor.execute("""
            INSERT INTO batch_history
            (batch_id, action, old_status, new_status,
             changed_by, changed_at)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            batch_id,
            'Batch Created',
            '',
            status,
            profile['fisherman_id'],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ))

        cursor.execute("""
            INSERT INTO gps_tracking
            (batch_id, latitude, longitude, updated_at)
            VALUES (%s, %s, %s, %s)
        """, (
            batch_id,
            latitude,
            longitude,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ))

        cursor.execute("""
    INSERT INTO batch_snapshots
    (batch_id, fish_type, catch_date, catch_location, quantity, status, blockchain_hash, created_at)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
""", (
    batch_id,
    fish_type,
    catch_date,
    catch_location,
    quantity,
    status,
    blockchain_hash,
    datetime.now().strftime('%Y-%m-%d %H:%M:%S')
))

        cursor.execute("UPDATE fish_batches SET monitoring = 0")

        cursor.execute("""
            UPDATE fish_batches
            SET monitoring = 1
            WHERE batch_id = %s
        """, (batch_id,))
        
        try:
            from blockchain import create_blockchain_record, add_batch_to_blockchain

            blockchain_data, current_hash = create_blockchain_record(
                batch_id=batch_id,
                previous_hash="GENESIS",
                transaction_type="Create Batch",
                actor_id=session["username"],
                supply_chain_stage="Fisherman",
                product_status=status,
                gps_coordinates=f"{latitude},{longitude}",
                temperature=None,
                humidity=None,
                cold_chain_status=None,
                inspection_result=fish_condition,
                trust_score=None,
                qr_verification_event=None
            )

            receipt = add_batch_to_blockchain(blockchain_data)

            cursor.execute("""
                           UPDATE fish_batches
                           SET blockchain_hash=%s
                           WHERE batch_id=%s
                           """, (current_hash, batch_id))

            print("BLOCKCHAIN SAVED SUCCESSFULLY")
            print(receipt.transactionHash.hex())

        except Exception as e:
            conn.rollback()
            conn.close()
            print("BLOCKCHAIN ERROR:", e)
            return "Blockchain error: " + str(e)

        conn.commit()
        conn.close()
        message = "Fish batch added successfully!"

    return render_template(
        'add_batch.html',
        message=message,
        batch_id=batch_id,
        profile_incomplete=profile_incomplete
    )

@app.route('/complete_sale/<batch_id>/<quantity>')
def complete_sale(batch_id, quantity):

    if session.get('role') != 'Retailer':
        return "Access Denied"

    quantity = int(quantity)

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
                   INSERT INTO customer_purchases
                   (batch_id, quantity, purchase_time, sold_by)
                   VALUES (%s,%s,%s,%s)
                   """, (
                       batch_id,
                       quantity,
                       datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                       session['username']
                       ))

    cursor.execute("""
                   INSERT INTO customer_purchases
                   (batch_id, quantity, purchase_time)
                   VALUES (%s, %s, %s)
                   """, (
                       batch_id,
                       quantity,
                       datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                       ))

    cursor.execute("""
        SELECT available_quantity
        FROM fish_batches
        WHERE batch_id=%s
    """, (batch_id,))

    batch = cursor.fetchone()

    if not batch:
        conn.close()
        return redirect(url_for('retailer_status'))

    new_quantity = batch['available_quantity'] - quantity
    if new_quantity <= 0:
        cursor.execute("""
                       UPDATE fish_batches
                       SET available_quantity=0,
                       status='Sold'
                       WHERE batch_id=%s
                       """, (batch_id,))

        cursor.execute("""
                       SELECT catch_date
                       FROM fish_batches
                       WHERE batch_id=%s
                       """, (batch_id,))
        
        batch_info = cursor.fetchone()
        start_time = datetime.combine(batch_info['catch_date'], datetime.min.time())
        end_time = datetime.now()
        
        generate_iot_every_8_hours(batch_id, start_time, end_time)
        
        cursor.execute("""
                       SELECT retailer_id
                       FROM users
                       WHERE username=%s
                       """, (session['username'],))
        retailer = cursor.fetchone()
        
        
        
        cursor.execute("""
                       INSERT INTO batch_history
                       (batch_id, action, old_status, new_status, changed_by, changed_at)
                       VALUES (%s,%s,%s,%s,%s,%s)
                       """, (
                           
                           batch_id,
                           "Retailer Step",
                           "Arrival at Retailer",
                           "Sold",
                           retailer['retailer_id'],
                           datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                           ))
        
    else:
        cursor.execute("""
        UPDATE fish_batches
        SET available_quantity=%s
        WHERE batch_id=%s
    """, (
        new_quantity,
        batch_id
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('retailer_status'))

@app.route('/sell_fish', methods=['POST'])
def sell_fish():

    if session.get('role') != 'Retailer':
        return "Access Denied"

    batch_id = request.form['batch_id']
    sold_quantity = int(request.form['sold_quantity'])

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT available_quantity
        FROM fish_batches
        WHERE batch_id=%s
    """, (batch_id,))

    batch = cursor.fetchone()
    
    if sold_quantity > batch['available_quantity']:
        conn.close()
        
        return """
        <script>
        alert('Cannot sell more fish than available quantity');
        window.location='/retailer_status';
        </script>
        """

    if sold_quantity > batch['available_quantity']:

        conn.close()

        return redirect(url_for('retailer_status'))

    new_quantity = batch['available_quantity'] - sold_quantity

    cursor.execute("""
        UPDATE fish_batches
        SET available_quantity=%s
        WHERE batch_id=%s
    """, (
        new_quantity,
        batch_id
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('retailer_status'))

@app.route('/edit_batch/<batch_id>', methods=['GET', 'POST'])
def edit_batch(batch_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT * FROM fish_batches WHERE batch_id=%s",
        (batch_id,)
    )
    batch = cursor.fetchone()

    if not batch:
        conn.close()
        return "Batch not found."

    current_status = batch[6]

    created_by = batch[9]
    
    if session.get('role') == 'Fisherman' and created_by != session['username']:
        conn.close()
        return "Access Denied: You can only edit your own batches."

    if session.get('role') == 'Fisherman' and current_status != 'Caught':
        conn.close()
        return "Access Denied: Fisherman can only edit batches while status is Caught."

    if session.get('role') not in ['Fisherman', 'Admin']:
        conn.close()
        return "Access Denied."

    if request.method == 'POST':
        fish_type = request.form['fish_type']
        catch_date = request.form['catch_date']
        catch_location = request.form['catch_location']
        latitude = request.form['latitude']
        longitude = request.form['longitude']
        quantity = request.form['quantity']

        new_hash = generate_hash(
            batch_id,
            fish_type,
            catch_date,
            catch_location,
            quantity,
            current_status
        )

        cursor.execute("""
            UPDATE fish_batches
            SET fish_type=%s,
                catch_date=%s,
                catch_location=%s,
                quantity=%s,
                blockchain_hash=%s
            WHERE batch_id=%s
        """, (
            fish_type,
            catch_date,
            catch_location,
            quantity,
            new_hash,
            batch_id
        ))

        cursor.execute("""
                       SELECT fisherman_id
                       FROM users
                       WHERE username=%s
                       """, (session['username'],))
        
        fisherman = cursor.fetchone()

        cursor.execute("""
            INSERT INTO batch_history
            (batch_id, action, old_status, new_status, changed_by, changed_at)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            batch_id,
            'Batch Edited',
            current_status,
            current_status,
            fisherman[0],
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ))

        conn.commit()
        conn.close()

        return redirect(url_for('traceability'))

    conn.close()

    return render_template(
        'edit_batch.html',
        batch=batch
    )

@app.route('/traceability')
def traceability():
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM fish_batches")
    batches = cursor.fetchall()
    conn.close()

    updated_batches = []

    for batch in batches:
        batch_id = batch[1]
        qr_file = f"static/qr/{batch_id}.svg"
        qr_exists = os.path.exists(qr_file)
        updated_batches.append(batch + (qr_exists,))

    return render_template("traceability.html", batches=updated_batches)

@app.route('/generate_qr/<batch_id>')
def generate_qr(batch_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    url = f" https://wing-unbridle-floss.ngrok-free.dev/consumer_batch/{batch_id}"

    factory = qrcode.image.svg.SvgImage
    img = qrcode.make(url, image_factory=factory)

    os.makedirs("static/qr", exist_ok=True)
    path = f"static/qr/{batch_id}.svg"
    img.save(path)

    return redirect(url_for('traceability'))

@app.route('/update_status/<int:id>', methods=['GET', 'POST'])
def update_status(id):
    if 'username' not in session:
        return redirect(url_for('login'))

    role = session.get('role')

    conn = get_db_connection()
    cursor = conn.cursor()

    if request.method == 'POST':
        new_status = request.form['status']
        if new_status == "Caught":
            stage = "Fisherman"
        elif new_status == "Processing":
            stage = "Processor"
        elif new_status == "In Transit":
            stage = "Transport"
        else:
            stage = "Consumer"

        if role == 'Processor' and new_status != 'Processing':
            conn.close()
            return "Access Denied: Processor can only set status to Processing."

        if role == 'Transporter' and new_status not in ['In Transit', 'Delivered']:
            conn.close()
            return "Access Denied: Transporter can only set status to In Transit or Delivered."

        if role == 'Fisherman' and new_status != 'Caught':
            conn.close()
            return "Access Denied: Fisherman can only set status to Caught."

        if role == 'Consumer':
            conn.close()
            return "Access Denied: Consumer cannot update status."

        cursor.execute(
    "SELECT batch_id, fish_type, catch_date, catch_location, quantity, status FROM fish_batches WHERE id=%s",
    (id,)
)
        old_batch = cursor.fetchone()
        old_status = old_batch[5]

        new_hash = generate_hash(
            old_batch[0],
            old_batch[1],
            old_batch[2],
            old_batch[3],
            old_batch[4],
            new_status
        )

        cursor.execute(
            '''
            UPDATE fish_batches
            SET status=%s,
            blockchain_hash=%s
            WHERE id=%s
            ''',
            (new_status, new_hash, id)
            )
        
        cursor.execute("""
                       SELECT fisherman_id,
                       processor_id,
                       transporter_id,
                       retailer_id
                       FROM users
                       WHERE username=%s
                       """, (session['username'],))
        user = cursor.fetchone()

        if role == "Fisherman":
            changed_by = user[0] or session['username']
            
        elif role == "Processor":
            changed_by = user[1] or session['username']
            
        elif role == "Transporter":
            changed_by = user[2] or session['username']
            
        elif role == "Retailer":
            changed_by = user[3] or session['username']
            
        else:
            changed_by = "ADMIN"
        
        cursor.execute('''
                       INSERT INTO batch_history
                       (batch_id, action, old_status, new_status, changed_by, changed_at)
                       VALUES (%s, %s, %s, %s, %s, %s)
                       ''', (
                           old_batch[0],
                           'Status Updated',
                           old_status,
                           new_status,
                           changed_by,
                           datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                           ))
        conn.commit()
        conn.close()
        
        try:
            update_batch_to_blockchain(
                old_batch[0],
                new_hash,
                new_status
                )
            
        except Exception as e:
            
            print(
        "Blockchain update error:",
        e
    )

        return redirect(url_for('traceability'))

    cursor.execute("SELECT * FROM fish_batches WHERE id=%s", (id,))
    batch = cursor.fetchone()
    conn.close()

    return render_template('update_status.html', batch=batch)
@app.route('/delete_batch/<int:id>')
def delete_batch(id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Fisherman':
        return "Access Denied: Only Fisherman can delete batches."

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT batch_id FROM fish_batches WHERE id=%s",
        (id,)
    )

    batch = cursor.fetchone()

    if batch:
        batch_id = batch[0]

    cursor.execute(
        "DELETE FROM fish_batches WHERE id=%s",
        (id,)
    )
    
    cursor.execute(
            "DELETE FROM batch_history WHERE batch_id=%s",
            (batch_id,)
        )
    
    cursor.execute(
            "DELETE FROM iot_data WHERE batch_id=%s",
            (batch_id,)
        )

    conn.commit()

    conn.close()

    return redirect(url_for('traceability'))

@app.route('/blockchain_audit')
def blockchain_audit():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    total_records = get_total_blockchain_records()
    blockchain_records = []

    for i in range(total_records):
        record = get_blockchain_record(i)

        batch_id = record[0]
        blockchain_hash = record[2]

        cursor.execute("""
            SELECT batch_id, blockchain_hash, status
            FROM fish_batches
            WHERE batch_id=%s
        """, (batch_id,))

        batch = cursor.fetchone()

        if batch:
            mysql_hash = batch["blockchain_hash"]
            
            hash_mismatch = mysql_hash != blockchain_hash
            status_mismatch = batch["status"] != record[6]
            is_mismatch = hash_mismatch or status_mismatch
            
        else:
            is_mismatch = True

        blockchain_records.append({
            "batch_id": batch_id,
            "blockchain_hash": blockchain_hash,
            "role": record[4],
            "stage": record[5],
            "status": record[6],
            "is_mismatch": is_mismatch
        })

    conn.close()

    return render_template(
        'blockchain_audit.html',
        blockchain_records=blockchain_records
    )

@app.route('/simulate_temp/<batch_id>/<temp>')
def simulate_temp(batch_id, temp):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        '''
        UPDATE iot_data
        SET temperature=%s
        WHERE batch_id=%s
        ''',
        (float(temp), batch_id)
    )

    conn.commit()
    conn.close()

    return redirect(
        url_for(
            'batch_details',
            batch_id=batch_id
        )
    )

@app.route('/iot_data')
def iot_data():
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
    SELECT 
        f.batch_id,
        f.fish_type,
        f.catch_location,
        i.temperature,
        i.humidity,
        i.gps_location,
        i.cold_chain_status,
        i.reason,
        i.timestamp
    FROM fish_batches f
    LEFT JOIN (
        SELECT i1.*
        FROM iot_data i1
        INNER JOIN (
            SELECT batch_id, MAX(id) AS latest_id
            FROM iot_data
            GROUP BY batch_id
        ) latest
        ON i1.id = latest.latest_id
    ) i
    ON f.batch_id = i.batch_id
    ORDER BY f.id DESC
""")

    all_batches = cursor.fetchall()

    conn.close()

    return render_template(
        'iot_data.html',
        all_batches=all_batches
    )

@app.route('/api/iot_live', methods=['POST'])
def iot_live():

    batch_id = request.form['batch_id']

    temperature = float(request.form['temperature'])
    humidity = float(request.form['humidity'])

    if temperature > 8:
        cold_chain_status = "Critical"

        reason = (
            "Temperature exceeds 8°C. "
            "Cold chain integrity may be compromised."
        )

    elif temperature > 5:
        cold_chain_status = "Warning"

        reason = (
            "Temperature exceeds recommended seafood storage range (0°C–5°C)."
        )

    else:
        cold_chain_status = "Safe"
        reason = ""

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE iot_data
        SET temperature=%s,
            humidity=%s,
            cold_chain_status=%s,
            reason=%s,
            timestamp=NOW()
        WHERE batch_id=%s
    """, (
        temperature,
        humidity,
        cold_chain_status,
        reason,
        batch_id
    ))

    conn.commit()
    conn.close()

    return "OK"

@app.route('/api/iot_live_all', methods=['POST'])
def iot_live_all():

    print("ESP32 DATA RECEIVED")
    print(request.form)

    temperature = float(request.form['temperature'])
    humidity = float(request.form['humidity'])

    if temperature > 8:
        cold_chain_status = "Critical"
        reason = "Temperature exceeds 8°C. Cold chain integrity may be compromised."

    elif temperature > 5:
        cold_chain_status = "Warning"
        reason = "Temperature exceeds recommended seafood storage range."

    else:
        cold_chain_status = "Safe"
        reason = ""

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT batch_id
        FROM fish_batches
        WHERE status IN ('Caught', 'Processing', 'In Transit', 'Received at Retailer')
    """)

    batches = cursor.fetchall()

    for batch in batches:
        cursor.execute("""
            INSERT INTO iot_data
            (batch_id, temperature, humidity, gps_location,
             cold_chain_status, reason, timestamp)
            VALUES (%s,%s,%s,%s,%s,%s,NOW())
        """, (
            batch['batch_id'],
            temperature,
            humidity,
            "No GPS",
            cold_chain_status,
            reason
        ))

    conn.commit()
    conn.close()

    return "OK"

@app.route('/api/iot_history/<batch_id>')
def iot_history(batch_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT temperature, humidity, timestamp
        FROM iot_data
        WHERE batch_id = %s
        ORDER BY id DESC
        LIMIT 10
    """, (batch_id,))

    rows = cursor.fetchall()
    rows.reverse()

    conn.close()
    return jsonify(rows)

@app.route('/api/live_gps/<batch_id>')
def live_gps(batch_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT latitude, longitude, updated_at
        FROM gps_tracking
        WHERE batch_id=%s
        ORDER BY id DESC
        LIMIT 1
    """, (batch_id,))

    gps = cursor.fetchone()
    conn.close()

    if gps:
        return jsonify({
            "latitude": float(gps[0]),
            "longitude": float(gps[1]),
            "updated_at": str(gps[2])
        })

    return jsonify({
        "latitude": 3.1390,
        "longitude": 101.6869,
        "updated_at": "No GPS yet"
    })

@app.route('/api/all_live_gps')
def all_live_gps():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT 
            ts.batch_id,
            g.latitude,
            g.longitude,
            g.updated_at
        FROM tracking_sessions ts
        JOIN (
            SELECT g1.*
            FROM gps_tracking g1
            INNER JOIN (
                SELECT batch_id, MAX(id) AS latest_id
                FROM gps_tracking
                GROUP BY batch_id
            ) latest
            ON g1.id = latest.latest_id
        ) g
        ON ts.batch_id = g.batch_id
        WHERE ts.is_active = 1
    """)

    rows = cursor.fetchall()
    conn.close()

    result = []

    for row in rows:
        result.append({
            "batch_id": row["batch_id"],
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
            "updated_at": str(row["updated_at"])
        })

    return jsonify(result)

@app.route('/batch_location/<batch_id>')
def batch_location(batch_id):
        return render_template('batch_location.html', batch_id=batch_id)

@app.route('/batch/<batch_id>')
def batch_details(batch_id):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT
        id,
        batch_id,
        fish_type,
        catch_date,
        catch_location,
        quantity,
        status,
        blockchain_hash,
        created_by,
        latitude,
        longitude,
        fishing_vessel,
        catch_method,
        fish_image,
        fish_condition,
        estimated_fish_count,
        quantity_match_status
    FROM fish_batches
    WHERE batch_id=%s
""", (batch_id,))

    batch = cursor.fetchone()

    cursor.execute("""
        SELECT action, old_status, new_status, changed_by, changed_at
        FROM batch_history
        WHERE batch_id=%s
        ORDER BY id ASC
    """, (batch_id,))

    history = cursor.fetchall()

    cursor.execute("""
        SELECT 
                   temperature, 
                   humidity, 
                   gps_location, 
                   cold_chain_status,
                   reason
        FROM iot_data
        WHERE batch_id=%s
        ORDER BY id DESC
        LIMIT 1
    """, (batch_id,))

    iot = cursor.fetchone()

    conn.close()

    if not batch:
        return "Batch not found"

    recalculated_hash = generate_hash(
        batch[1],
        batch[2],
        batch[3],
        batch[4],
        batch[5],
        batch[6]
    )

    is_verified = (batch[7] == recalculated_hash)

    return render_template(
        'batch_details.html',
        batch=batch,
        recalculated_hash=recalculated_hash,
        is_verified=is_verified,
        history=history,
        iot=iot
    )

@app.route('/tamper/<batch_id>')
def tamper(batch_id):
        if 'username' not in session:
            return redirect(url_for('login'))
        
        if session.get('role') != 'Admin':
            return "Access Denied: Only Admin can simulate tampering."
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
        UPDATE fish_batches 
        SET quantity = quantity + 50
        WHERE batch_id = %s
    """, (batch_id,))
        
        conn.commit()
        conn.close()
        
        return redirect(url_for('batch_details', batch_id=batch_id))

@app.route('/start_tracking/<batch_id>', methods=['POST'])
def start_tracking(batch_id):

    if 'username' not in session:
        return jsonify({
            "status": "error",
            "message": "Please login first."
        })

    if session.get('role') != 'Transporter':
        return jsonify({
            "status": "error",
            "message": "Only transporter can start live tracking."
        })

    data = request.json
    device_id = data['device_id']

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT device_id FROM tracking_sessions WHERE batch_id=%s AND is_active=1",
        (batch_id,)
    )

    active = cursor.fetchone()

    if active and active[0] == device_id:
        conn.close()
        return jsonify({
            "status": "already",
            "message": "Already tracking this batch."
        })

    if active and active[0] != device_id:
        conn.close()
        return jsonify({
            "status": "blocked",
            "message": "Tracking already active on another device."
        })

    if not active:
        cursor.execute('''
            INSERT INTO tracking_sessions
            (batch_id, device_id, transporter, is_active, started_at)
            VALUES (%s, %s, %s, %s, %s)
        ''', (
            batch_id,
            device_id,
            session.get('username'),
            1,
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ))

    conn.commit()
    conn.close()

    return jsonify({
        "status": "success",
        "message": "Tracking started."
    })

@app.route('/update_live_gps/<batch_id>', methods=['POST'])
def update_live_gps(batch_id):
    data = request.get_json()

    lat = data.get("latitude")
    lng = data.get("longitude")
    device_id = data.get("device_id")

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO gps_tracking
        (batch_id, latitude, longitude, updated_at)
        VALUES (%s, %s, %s, NOW())
    """, (batch_id, lat, lng))

    cursor.execute("""
        UPDATE tracking_sessions
        SET is_active = 1,
            device_id = %s
        WHERE batch_id = %s
    """, (device_id, batch_id))

    conn.commit()
    conn.close()

    return jsonify({"status": "success"})

@app.route('/recalculate_hash/<batch_id>')
def recalculate_hash(batch_id):
    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied: Only Admin can recalculate hash."

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT batch_id, fish_type, catch_date, catch_location, quantity, status FROM fish_batches WHERE batch_id=%s",
        (batch_id,)
    )
    batch = cursor.fetchone()

    if not batch:
        conn.close()
        return "Batch not found"

    new_hash = generate_hash(
        batch[0],
        batch[1],
        batch[2],
        batch[3],
        batch[4],
        batch[5]
    )

    cursor.execute(
        "UPDATE fish_batches SET blockchain_hash=%s WHERE batch_id=%s",
        (new_hash, batch_id)
    )

    conn.commit()
    conn.close()

    return redirect(url_for('batch_details', batch_id=batch_id))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

@app.route('/export_csv')
def export_csv():
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT batch_id, fish_type, catch_date, catch_location, quantity, status, blockchain_hash, status
        FROM fish_batches
    """)

    batches = cursor.fetchall()
    conn.close()

    output = StringIO()

    output.write("FLISHY TRACEABILITY REPORT\n")
    output.write("=" * 40 + "\n\n")

    for batch in batches:
        output.write(f"Batch ID        : {batch[0]}\n")
        output.write(f"Fish Type       : {batch[1]}\n")
        output.write(f"Catch Date      : {batch[2]}\n")
        output.write(f"Location        : {batch[3]}\n")
        output.write(f"Quantity        : {batch[4]}\n")
        output.write(f"Status          : {batch[5]}\n")
        output.write(f"Record Hash     : {batch[6]}\n")
        output.write(f"Tracking Stage  : {batch[7]}\n")
        output.write("-" * 40 + "\n\n")

    response = Response(
        output.getvalue(),
        mimetype="text/plain"
    )

    response.headers["Content-Disposition"] = "attachment; filename=flishy_traceability_report.txt"

    return response

@app.route('/api/iot', methods=['POST'])
def receive_iot():

    data = request.json

    temperature = data['temperature']
    humidity = data['humidity']

    if temperature > 5:
        cold_chain_status = "Warning"
    else:
        cold_chain_status = "Safe"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT batch_id
        FROM fish_batches
        WHERE monitoring = 1
        LIMIT 1
    """)

    active_batch = cursor.fetchone()

    if active_batch:
        batch_id = active_batch[0]
    else:
        conn.close()
        return jsonify({
            "status": "no_active_batch",
            "message": "No active batch for IoT monitoring"
        })

    cursor.execute("""
        SELECT temperature, humidity
        FROM iot_data
        WHERE batch_id=%s
        ORDER BY id DESC
        LIMIT 1
    """, (batch_id,))

    previous = cursor.fetchone()

    cursor.execute("""
        INSERT INTO iot_data
        (batch_id, temperature, humidity, gps_location,
        cold_chain_status, reason)
        VALUES (%s,%s,%s,%s,%s,%s)
    """, (
        batch_id,
        temperature,
        humidity,
        "IoT Device",
        cold_chain_status
    ))

    should_store_blockchain = False
    data_hash = None

    if previous is None:
        should_store_blockchain = True
    else:
        previous_temp = float(previous[0])
        previous_humidity = float(previous[1])

        temp_difference = abs(float(temperature) - previous_temp)
        humidity_difference = abs(float(humidity) - previous_humidity)

        if temp_difference >= 1 or humidity_difference >= 5:
            should_store_blockchain = True

    if should_store_blockchain:
        cursor.execute("""
            SELECT quantity
            FROM fish_batches
            WHERE batch_id=%s
        """, (batch_id,))

        batch_info = cursor.fetchone()

        if batch_info:
            quantity = batch_info[0]
        else:
            quantity = 0

        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        data_string = f"{batch_id}{temperature}{humidity}{timestamp}{quantity}"

        data_hash = hashlib.sha256(
            data_string.encode()
        ).hexdigest()

    conn.commit()

    try:
        if should_store_blockchain:
            store_iot_hash(
                batch_id,
                data_hash
            )
    except Exception as e:
        print("Blockchain IoT error:", e)

    conn.close()

    return jsonify({
        "status": "success",
        "batch_id": batch_id,
        "blockchain_saved": should_store_blockchain
    })

@app.route('/activate_batch/<batch_id>')
def activate_batch(batch_id):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("UPDATE fish_batches SET monitoring = 0")

    cursor.execute(
        "UPDATE fish_batches SET monitoring = 1 WHERE batch_id = %s",
        (batch_id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for('traceability'))

@app.route('/alerts')
def alerts():

    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT i.batch_id, i.temperature, i.humidity, i.cold_chain_status, i.reason, i.timestamp
        FROM iot_data i
        INNER JOIN (
            SELECT batch_id, MAX(id) AS max_id
            FROM iot_data
            WHERE temperature > 5
            GROUP BY batch_id
        ) latest
        ON i.id = latest.max_id
        ORDER BY i.id DESC
    """)

    alerts = cursor.fetchall()

    conn.close()

    return render_template(
        'alerts.html',
        alerts=alerts
    )


transport_steps = [
    "Packing & Preparing",
    "Transporting",
    "Arrival at Distribution Center",
    "Dispatch for Final Delivery",
    "Arrival at Retailer"
]

retailer_steps = [
    "Received from Transporter",
    "Sold to Customer"
]

def get_clean_location_name(lat, lng):
    try:
        url = "https://nominatim.openstreetmap.org/reverse"

        params = {
            "format": "jsonv2",
            "lat": float(lat),
            "lon": float(lng)
        }

        headers = {
            "User-Agent": "FLISHY-FYP-Project"
        }

        response = requests.get(url, params=params, headers=headers, timeout=5)

        if response.status_code == 200:
            data = response.json()
            address = data.get("address", {})

            place = (
                address.get("university") or
                address.get("building") or
                address.get("road") or
                address.get("suburb") or
                address.get("city") or
                address.get("town") or
                address.get("village")
            )

            state = address.get("state")

            if place and state:
                return f"{place}, {state}"
            elif place:
                return place
            elif state:
                return state

        return "Location Found"

    except Exception as e:
        print("Location name error:", e)
        return "Location Found"

@app.route('/transport_status')
def transport_status():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Transporter':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT transporter_id, company, vehicle, driver_name
        FROM users
        WHERE username=%s
    """, (session['username'],))

    profile = cursor.fetchone()

    profile_incomplete = False

    if (
        not profile['transporter_id'] or
        not profile['company'] or
        not profile['vehicle'] or
        not profile['driver_name']
    ):
        profile_incomplete = True

    cursor.execute("""
        SELECT 
            f.batch_id,
            f.fish_type,
            f.status,
            f.transport_step,
            f.handled_by_transporter,

            i.temperature,
            i.humidity,
            i.cold_chain_status,
            i.reason,

            gps_latest.latitude,
            gps_latest.longitude,
            gps_latest.updated_at,

            ts.is_active AS tracking_active

        FROM fish_batches f

        LEFT JOIN (
            SELECT i1.*
            FROM iot_data i1
            INNER JOIN (
                SELECT batch_id, MAX(id) AS latest_id
                FROM iot_data
                GROUP BY batch_id
            ) latest_iot
            ON i1.id = latest_iot.latest_id
        ) i
        ON f.batch_id = i.batch_id

                   
        LEFT JOIN (
                   SELECT g1.*
                   FROM gps_tracking g1
                   INNER JOIN (
                   SELECT batch_id, MAX(id) AS latest_gps_id
                   FROM gps_tracking
                   GROUP BY batch_id
                   ) latest_gps
                   ON g1.id = latest_gps.latest_gps_id
                   ) gps_latest
                   ON f.batch_id = gps_latest.batch_id

        LEFT JOIN tracking_sessions ts
        ON f.batch_id = ts.batch_id
        AND ts.is_active = 1

        WHERE f.handed_to_transporter = 1
          AND f.handed_to_retailer = 0

        ORDER BY f.id DESC
    """)

    batches = cursor.fetchall()

    conn.close()

    for batch in batches:
        if batch["latitude"] is not None and batch["longitude"] is not None:
            batch["gps_location"] = get_clean_location_name(
                batch["latitude"],
                batch["longitude"]
            )
        else:
            batch["gps_location"] = "No GPS"

    return render_template(
        'transport_status.html',
        batches=batches,
        transport_steps=transport_steps,
        profile_incomplete=profile_incomplete,
        current_user=profile['transporter_id']
    )

@app.route('/complete_transport_step/<batch_id>', methods=['POST'])
def complete_transport_step(batch_id):

    if session.get('role') != 'Transporter':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT transport_step,
               handled_by_transporter
        FROM fish_batches
        WHERE batch_id=%s
    """, (batch_id,))

    batch = cursor.fetchone()

    if not batch:
        conn.close()
        return redirect(url_for('transport_status'))

    cursor.execute("""
                   SELECT transporter_id
                   FROM users
                   WHERE username=%s
                   """, (session['username'],))
    transporter = cursor.fetchone()
    if not transporter:
        conn.close()
        return "Transporter ID not found"
    current_transporter = transporter['transporter_id']

    if batch['handled_by_transporter'] is None:

        cursor.execute("""
            UPDATE fish_batches
            SET handled_by_transporter=%s
            WHERE batch_id=%s
        """, (
            current_transporter,
            batch_id
        ))

    elif batch['handled_by_transporter'] != current_transporter:
        conn.close()
        return redirect(url_for('transport_status'))

    current_step = batch['transport_step']
    next_step = current_step + 1

    if next_step > 5:
        conn.close()
        return redirect(url_for('transport_status'))

    if next_step == 5:
        new_status = "Received at Retailer"
    else:
        new_status = "In Transit"

    current_transport_step = transport_steps[next_step - 1]

    if current_step == 0:
        previous_step = "In Transit"
    else:
        previous_step = transport_steps[current_step - 1]

    if next_step == 5:

        cursor.execute("""
            UPDATE fish_batches
            SET transport_step=%s,
                status=%s,
                       handed_to_retailer=1
            WHERE batch_id=%s
        """, (
            next_step,
            new_status,
            batch_id
        ))

    else:

        cursor.execute("""
            UPDATE fish_batches
            SET transport_step=%s,
                status=%s
            WHERE batch_id=%s
        """, (
            next_step,
            new_status,
            batch_id
        ))

        cursor.execute("""
                       SELECT transporter_id
                       FROM users
                       WHERE username=%s
                       """, (session['username'],))
        transporter = cursor.fetchone()

    cursor.execute("""
        INSERT INTO batch_history
        (batch_id, action, old_status, new_status, changed_by, changed_at)
        VALUES (%s,%s,%s,%s,%s,%s)
    """, (
        batch_id,
        "Transport Step",
        previous_step,
        current_transport_step,
        transporter['transporter_id'],
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('transport_status'))

@app.route('/profile', methods=['GET', 'POST'])
def profile():

    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    cursor.execute("""
        SELECT *
        FROM users
        WHERE username=%s
    """, (session['username'],))
    user = cursor.fetchone()

    if session.get("role") == "Admin":

        cursor.execute("""
            SELECT COUNT(*) AS total_users
            FROM users
        """)
        total_users = cursor.fetchone()['total_users']

        cursor.execute("""
            SELECT COUNT(*) AS total_batches
            FROM fish_batches
        """)
        total_batches = cursor.fetchone()['total_batches']

        stats = {
            "total_users": total_users,
            "total_batches": total_batches
        }

    else:
        
        if session.get("role") == "Fisherman":
            cursor.execute("""
                           SELECT COUNT(*) AS total_batches,
                           COALESCE(SUM(quantity),0) AS total_quantity
                           FROM fish_batches
                           WHERE created_by=%s
                           """, (session['username'],))
            stats = cursor.fetchone()
            
        elif session.get("role") == "Processor":
            cursor.execute("""
            SELECT COUNT(*) AS batches_processed
            FROM fish_batches
            WHERE tracking_stage IN ('Processor','Transporter','Retailer')
        """)
            processed = cursor.fetchone()
            
            stats = {
                "batches_processed": processed['batches_processed']
                }
        elif session.get("role") == "Transporter":
            cursor.execute("""
                           SELECT transporter_id
                           FROM users
                           WHERE username=%s
                           """, (session['username'],))
            transporter = cursor.fetchone()
            cursor.execute("""
                           SELECT
                           COUNT(CASE
                           WHEN handled_by_transporter=%s
                           AND status IN ('Received at Retailer', 'Sold')
                           THEN 1 END) AS deliveries_completed,
                           
                           COUNT(CASE
                           WHEN handled_by_transporter=%s
                           AND status='In Transit'
                           THEN 1 END) AS active_deliveries
                           
                           FROM fish_batches
                           """, (
                               transporter['transporter_id'],
                               transporter['transporter_id']
                               ))
            stats = cursor.fetchone()
            
        elif session.get("role") == "Retailer":
            cursor.execute("""
            SELECT
                COUNT(CASE WHEN status='Received at Retailer' THEN 1 END)
                    AS stock_available,

                COUNT(CASE WHEN status='Sold' THEN 1 END)
                    AS total_sold
            FROM fish_batches
        """)

            stats = cursor.fetchone()

    if request.method == 'POST':

        if session.get("role") == "Admin":
            conn.close()
            return redirect(url_for('profile'))

        photo = request.files.get('profile_pic')
        profile_pic = user.get('profile_pic')

        if photo and photo.filename != "":
            profile_pic = secure_filename(photo.filename)
            photo.save(os.path.join("static/uploads", profile_pic))

        import re

        if session.get("role") == "Fisherman":

            fisherman_id = request.form.get('fisherman_id')
            vessel = request.form.get('vessel')
            license_no = request.form.get('license_no')

            if not fisherman_id or not re.match(r"^FISH\d{7}$", fisherman_id):
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Fisherman ID must start with FISH followed by 7 numbers. Example: FISH2153468",
                    edit_mode=True
                )

            pattern = r"^MY-FISH-\d{4}-\d{3}$"

            if not license_no or not re.match(pattern, license_no):
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Invalid License Number",
                    edit_mode=True
                )
            
            cursor.execute("""
                           SELECT id
                           FROM users
                           WHERE fisherman_id=%s
                           AND username != %s
                           """, (
                               fisherman_id,
                               session['username']
                               ))
            
            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Fisherman ID already exists",
                    edit_mode=True
                    )
                
            cursor.execute("""
                           SELECT id
                           FROM users
                           WHERE license_no=%s
                           AND username != %s
                           """, (
                               license_no,
                               session['username']
                               ))
            
            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="License Number already exists",
                    edit_mode=True
                    )

            if user['fisherman_id']:
                fisherman_id = user['fisherman_id']

            cursor.execute("""
                UPDATE users
                SET fisherman_id=%s,
                    vessel=%s,
                    license_no=%s,
                    profile_pic=%s
                WHERE username=%s
            """, (
                fisherman_id,
                vessel,
                license_no,
                profile_pic,
                session['username']
            ))

        elif session.get("role") == "Transporter":

            transporter_id = request.form.get('transporter_id')
            company = request.form.get('company')
            vehicle = request.form.get('vehicle')
            driver_name = request.form.get('driver_name')

            if not transporter_id or not re.match(r"^TRANS\d{7}$", transporter_id):
                user['transporter_id'] = transporter_id
                user['company'] = company
                user['vehicle'] = vehicle
                user['driver_name'] = driver_name

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Transporter ID must start with TRANS followed by 7 numbers. Example: TRANS2153468",
                    edit_mode=True
                )

            if not company:
                user['transporter_id'] = transporter_id
                user['company'] = company
                user['vehicle'] = vehicle
                user['driver_name'] = driver_name

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Company Name is required",
                    edit_mode=True
                )

            vehicle_pattern = r"^[A-Z]{1,3}[0-9]{1,4}$"

            if not vehicle or not re.match(vehicle_pattern, vehicle):
                user['transporter_id'] = transporter_id
                user['company'] = company
                user['vehicle'] = vehicle
                user['driver_name'] = driver_name

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Invalid vehicle number. Example: BTR1234",
                    edit_mode=True
                )

            if not driver_name:
                user['transporter_id'] = transporter_id
                user['company'] = company
                user['vehicle'] = vehicle
                user['driver_name'] = driver_name

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Driver Name is required",
                    edit_mode=True
                )
            
            cursor.execute("""
                           SELECT id
                           FROM users
                           WHERE transporter_id=%s
                           AND username != %s
                           """, (
                               transporter_id,
                               session['username']
                               ))
            
            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Transporter ID already exists",
                    edit_mode=True
                    )
                
            cursor.execute("""
                           SELECT id
                           FROM users
                           WHERE vehicle=%s
                           AND username != %s
                           """, (
                               vehicle,
                               session['username']
                               ))
            
            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Vehicle Number already exists",
                    edit_mode=True
                    )
            
            if user['transporter_id']:
                transporter_id = user['transporter_id']

            cursor.execute("""
                UPDATE users
                SET transporter_id=%s,
                    company=%s,
                    vehicle=%s,
                    driver_name=%s,
                    profile_pic=%s
                WHERE username=%s
            """, (
                transporter_id,
                company,
                vehicle,
                driver_name,
                profile_pic,
                session['username']
            ))

        elif session.get("role") == "Processor":

            processor_id = request.form.get('processor_id')
            company = request.form.get('company')
            facility_location = request.form.get('facility_location')
            license_no = request.form.get('license_no')

            if not processor_id or not re.match(r"^PROC\d{7}$", processor_id):
                

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Processor ID must start with PROC followed by 7 numbers. Example: PROC2153468",
                    edit_mode=True
                )

            if not company:
                user['processor_id'] = processor_id
                user['company'] = company
                user['facility_location'] = facility_location
                user['license_no'] = license_no

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Company Name is required",
                    edit_mode=True
                )

            if not facility_location:
                user['processor_id'] = processor_id
                user['company'] = company
                user['facility_location'] = facility_location
                user['license_no'] = license_no

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Facility Location is required",
                    edit_mode=True
                )

            proc_pattern = r"^MY-PROC-\d{4}-\d{3}$"

            if not license_no or not re.match(proc_pattern, license_no):
                user['processor_id'] = processor_id
                user['company'] = company
                user['facility_location'] = facility_location
                user['license_no'] = license_no

                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="License Number must follow MY-PROC-2026-001 format",
                    edit_mode=True
                )
            
            cursor.execute("""
                           SELECT id
                           FROM users
                           WHERE processor_id=%s
                           AND username != %s
                           """, (
                               processor_id,
                               session['username']
                               ))
            
            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Processor ID already exists",
                    edit_mode=True
                    )
                
            cursor.execute("""
                           SELECT id
                           FROM users
                           WHERE license_no=%s
                           AND username != %s
                           """, (
                               license_no,
                               session['username']
                               ))
            
            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="License Number already exists",
                    edit_mode=True
                    )
            
            if user['processor_id']:
                processor_id = user['processor_id']

            cursor.execute("""
                UPDATE users
                SET processor_id=%s,
                    company=%s,
                    facility_location=%s,
                    license_no=%s,
                    profile_pic=%s
                WHERE username=%s
            """, (
                processor_id,
                company,
                facility_location,
                license_no,
                profile_pic,
                session['username']
            ))

        elif session.get("role") == "Retailer":

            retailer_id = request.form.get('retailer_id')
            company = request.form.get('company')
            outlet_location = request.form.get('outlet_location')

            if not retailer_id or not re.match(r"^RET\d{7}$", retailer_id):
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Retailer ID must start with RET followed by 7 numbers. Example: RET2153468",
                    edit_mode=True
                )

            cursor.execute("""
                SELECT id
                FROM users
                WHERE retailer_id=%s
                AND username != %s
            """, (
                retailer_id,
                session['username']
            ))

            if cursor.fetchone():
                conn.close()
                return render_template(
                    "profile.html",
                    user=user,
                    stats=stats,
                    error="Retailer ID already exists",
                    edit_mode=True
                )
            
            if user['retailer_id']:
                retailer_id = user['retailer_id']

            cursor.execute("""
                UPDATE users
                SET retailer_id=%s,
                    company=%s,
                    outlet_location=%s,
                    profile_pic=%s
                WHERE username=%s
            """, (
                retailer_id,
                company,
                outlet_location,
                profile_pic,
                session['username']
            ))

        
        conn.commit()
        conn.close()
        
        return redirect(url_for('profile'))
    
    conn.close()
    return render_template(
        'profile.html',
        user=user,
        stats=stats,
        error=None,
        edit_mode=False
        )
    

@app.route('/processor_status')
def processor_status():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Processor':
        return "Access Denied"

    processor_steps = [
        "Receive Fish Batches",
        "Quality Inspection",
        "Cleaning & Sorting",
        "Processing",
        "Cold Storage",
        "Ready for Transport"
    ]

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT processor_id, company, facility_location, license_no
        FROM users
        WHERE username=%s
    """, (session['username'],))

    profile = cursor.fetchone()

    profile_incomplete = (
        not profile['processor_id'] or
        not profile['company'] or
        not profile['facility_location'] or
        not profile['license_no']
    )

    cursor.execute("""
    SELECT batch_id,
           fish_type,
           status,
           processor_step,
           handled_by_processor
    FROM fish_batches
    WHERE handed_to_processor = 1
    ORDER BY id DESC
""")

    batches = cursor.fetchall()

    conn.close()

    return render_template(
    "processor_status.html",
    batches=batches,
    processor_steps=processor_steps,
    profile_incomplete=profile_incomplete,
    current_user=profile['processor_id']
)

@app.route('/complete_processor_step/<batch_id>', methods=['POST'])
def complete_processor_step(batch_id):
    
    if 'username' not in session:
        return redirect(url_for('login'))
    if session.get('role') != 'Processor':
        return "Access Denied"
    processor_steps = [
        "Receive Fish Batches",
        "Quality Inspection",
        "Cleaning & Sorting",
        "Processing",
        "Cold Storage",
        "Ready for Transport"
        ]
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
    SELECT processor_step,
           status,
           handled_by_processor
    FROM fish_batches
    WHERE batch_id=%s
""", (batch_id,))
    
    batch = cursor.fetchone()

    if not batch:
        conn.close()
        return "Batch not found"
    
    

    cursor.execute("""
                   SELECT processor_id
                   FROM users
                   WHERE username=%s
                   """, (session['username'],))
    
    processor = cursor.fetchone()

    if not processor:
        conn.close()
        return "Processor ID not found"
    
    current_processor = processor['processor_id']

    if batch['handled_by_processor'] is None:
        
        cursor.execute("""
                       UPDATE fish_batches
                       SET handled_by_processor=%s
                       WHERE batch_id=%s
                       """, (
                           current_processor,
                           batch_id
                           ))
        
    elif batch['handled_by_processor'] != current_processor:
        conn.close()
        return redirect(url_for('processor_status'))

    
    current_step = batch['processor_step']
    if current_step >= len(processor_steps):
        conn.close()
        return redirect(url_for('processor_status'))
    current_processor_step = processor_steps[current_step]
    if current_step == 0:
        previous_step = "Processing"
    else:
        previous_step = processor_steps[current_step - 1]
# LAST STEP -> MOVE TO TRANSPORTER
    if current_step == len(processor_steps) - 1:
        cursor.execute("""
                       UPDATE fish_batches
                       SET processor_step=%s,
                       status='In Transit',
                       tracking_stage='Transporter',
                       handed_to_transporter=1
                       WHERE batch_id=%s
                       """, (
                           current_step + 1,
                           batch_id
                           ))
        
        
        
        cursor.execute("""
                       INSERT INTO batch_history
                       (batch_id, action, old_status, new_status, changed_by, changed_at)
                       VALUES (%s,%s,%s,%s,%s,%s)
                       """, (
                           batch_id,
                           "Processor Completed",
                           "Ready for Transport",
                           "In Transit",
                           processor['processor_id'],
                           datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                           ))
    else:
        cursor.execute("""
                       UPDATE fish_batches
                       SET processor_step=%s
                       WHERE batch_id=%s
                       """, (
                           current_step + 1,
                           batch_id
                           ))
        
        
        
        cursor.execute("""
                       INSERT INTO batch_history
                       (batch_id, action, old_status, new_status, changed_by, changed_at)
                       VALUES (%s,%s,%s,%s,%s,%s)
                       """, (
                           batch_id,
                           "Processor Step",
                           previous_step,
                           current_processor_step,
                           processor['processor_id'],
                           datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                           ))
    conn.commit()
    conn.close()
    return redirect(url_for('processor_status'))

@app.route('/test')
def test():
    return "FLISHY Connected!"

@app.route('/contact', methods=['POST'])
def contact():
    name = request.form['name']
    email = request.form['email']
    user_message = request.form['message']

    msg = Message(
        subject="FLISHY Contact Form Message",
        recipients=['sinehaanehaa2003@gmail.com']
    )

    msg.body = f"""
New contact message from FLISHY website.

Name: {name}
Email: {email}

Message:
{user_message}
"""

    mail.send(msg)

    return redirect(url_for('home'))

@app.route('/suspend_user/<int:user_id>', methods=['POST'])
def suspend_user(user_id):

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE users
        SET status='Suspended'
        WHERE id=%s AND role != 'Admin'
    """, (user_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_users'))

@app.route('/activate_user/<int:user_id>', methods=['POST'])
def activate_user(user_id):

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE users
        SET status='Active'
        WHERE id=%s AND role != 'Admin'
    """, (user_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_users'))

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM users
        WHERE id=%s AND role != 'Admin'
    """, (user_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_users'))

@app.route('/manage_users')
def manage_users():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT id, username, email, role, status
        FROM users
        WHERE role != 'Admin'
        ORDER BY id DESC
    """)

    users = cursor.fetchall()

    conn.close()

    return render_template(
        'manage_users.html',
        users=users
    )

@app.route('/manage_batches')
def manage_batches():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    search = request.args.get('search', '')

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if search:
        cursor.execute("""
            SELECT *
            FROM fish_batches
            WHERE batch_id LIKE %s
               OR fish_type LIKE %s
               OR status LIKE %s
               OR catch_location LIKE %s
            ORDER BY id DESC
        """, (
            '%' + search + '%',
            '%' + search + '%',
            '%' + search + '%',
            '%' + search + '%'
        ))
    else:
        cursor.execute("""
            SELECT *
            FROM fish_batches
            ORDER BY id DESC
        """)

    batches = cursor.fetchall()

    conn.close()

    return render_template(
        'manage_batches.html',
        batches=batches,
        search=search
    )

@app.route('/admin_delete_batch/<batch_id>', methods=['POST'])
def admin_delete_batch(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM fish_batches
        WHERE batch_id=%s
    """, (batch_id,))

    cursor.execute("""
        DELETE FROM batch_history
        WHERE batch_id=%s
    """, (batch_id,))

    cursor.execute("""
        DELETE FROM iot_data
        WHERE batch_id=%s
    """, (batch_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('manage_batches'))

@app.route('/admin_edit_batch/<batch_id>', methods=['GET', 'POST'])
def admin_edit_batch(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':

        fish_type = request.form['fish_type']
        catch_date = request.form['catch_date']
        catch_location = request.form['catch_location']
        quantity = request.form['quantity']
        status = request.form['status']

        cursor.execute("""
            UPDATE fish_batches
            SET fish_type=%s,
                catch_date=%s,
                catch_location=%s,
                quantity=%s,
                status=%s
            WHERE batch_id=%s
        """, (
            fish_type,
            catch_date,
            catch_location,
            quantity,
            status,
            batch_id
        ))

        cursor.execute("""
            INSERT INTO batch_history
            (batch_id, action, old_status, new_status, changed_by, changed_at)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            batch_id,
            "Admin Edited Batch",
            "",
            status,
            "ADMIN",
            datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        ))

        cursor.execute("""
            UPDATE edit_requests
            SET used = 1
            WHERE batch_id = %s
              AND status = 'Approved'
              AND used = 0
        """, (batch_id,))

        conn.commit()
        conn.close()

        return redirect(url_for('manage_batches'))

    cursor.execute("""
        SELECT *
        FROM fish_batches
        WHERE batch_id=%s
    """, (batch_id,))

    batch = cursor.fetchone()

    conn.close()

    return render_template(
        'admin_edit_batch.html',
        batch=batch
    )

@app.route('/handover_to_processor/<batch_id>', methods=['POST'])
def handover_to_processor(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Fisherman':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE fish_batches
        SET handed_to_processor = 1,
            status = 'Processing'
        WHERE batch_id = %s
          AND created_by = %s
    """, (
        batch_id,
        session['username']
    ))

    cursor.execute("""
                   SELECT fisherman_id
                   FROM users
                   WHERE username=%s
                   """, (session['username'],))
    fisherman = cursor.fetchone()

    cursor.execute("""
        INSERT INTO batch_history
        (batch_id, action, old_status, new_status, changed_by, changed_at)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        batch_id,
        "Handed Over to Processor",
        "Caught",
        "Processing",
        fisherman[0],
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('my_batches'))

@app.route('/request_batch_edit/<batch_id>', methods=['POST'])
def request_batch_edit(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    reason = request.form.get('reason')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM edit_requests
        WHERE batch_id=%s
          AND requested_by=%s
          AND status='Pending'
          AND used=0
    """, (batch_id, session['username']))

    existing = cursor.fetchone()

    if existing:
        conn.close()
        return redirect(url_for('my_batches'))

    cursor.execute("""
        INSERT INTO edit_requests
        (batch_id, requested_by, role, reason, status, used, created_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """, (
        batch_id,
        session['username'],
        session['role'],
        reason,
        "Pending",
        0,
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('my_batches'))

@app.route('/edit_requests')
def edit_requests():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM edit_requests
        ORDER BY id DESC
    """)

    requests = cursor.fetchall()

    conn.close()

    return render_template(
        'edit_requests.html',
        requests=requests
    )

@app.route('/approve_edit_request/<int:request_id>', methods=['POST'])
def approve_edit_request(request_id):

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE edit_requests
        SET status='Approved'
        WHERE id=%s
    """, (request_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('edit_requests'))

@app.route('/edit_my_batch/<batch_id>', methods=['GET', 'POST'])
def edit_my_batch(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM edit_requests
        WHERE batch_id=%s
          AND requested_by=%s
          AND status='Approved'
          AND used=0
    """, (batch_id, session['username']))

    approved = cursor.fetchone()

    if not approved:
        conn.close()
        return "Access Denied"

    if request.method == 'POST':

        fish_type = request.form['fish_type']
        catch_date = request.form['catch_date']
        catch_location = request.form['catch_location']
        quantity = request.form['quantity']
        status = request.form['status']

        cursor.execute("""
            UPDATE fish_batches
            SET fish_type=%s,
                catch_date=%s,
                catch_location=%s,
                quantity=%s,
                status=%s
            WHERE batch_id=%s
              AND created_by=%s
        """, (
            fish_type,
            catch_date,
            catch_location,
            quantity,
            status,
            batch_id,
            session['username']
        ))

        cursor.execute("""
            UPDATE edit_requests
            SET used=1
            WHERE batch_id=%s
              AND requested_by=%s
              AND status='Approved'
              AND used=0
        """, (
            batch_id,
            session['username']
        ))

        conn.commit()
        conn.close()

        return redirect(url_for('my_batches'))

    cursor.execute("""
        SELECT *
        FROM fish_batches
        WHERE batch_id=%s
          AND created_by=%s
    """, (batch_id, session['username']))

    batch = cursor.fetchone()

    conn.close()

    return render_template(
        'admin_edit_batch.html',
        batch=batch
    )

@app.route('/my_batches')
def my_batches():
    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM fish_batches
        WHERE created_by = %s
        ORDER BY id DESC
    """, (session['username'],))

    batches = cursor.fetchall()
    conn.close()

    return render_template('my_batches.html', batches=batches)

@app.route('/admin_notifications')
def admin_notifications():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            'Blockchain Alert' AS notification_type,
            batch_id,
            '-' AS user_email,
            reason,
            status,
            created_at
        FROM blockchain_alerts
        WHERE status IN ('Unresolved', 'Restored')
        ORDER BY created_at DESC
    """)

    notifications = cursor.fetchall()

    conn.close()

    return render_template(
        'admin_notifications.html',
        notifications=notifications
    )

@app.route('/ready_for_transport/<batch_id>', methods=['POST'])
def ready_for_transport(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Processor':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE fish_batches
        SET handed_to_transporter = 1,
            status = 'In Transit'
        WHERE batch_id = %s
          AND handed_to_processor = 1
    """, (batch_id,))

    cursor.execute("""
                   SELECT processor_id
                   FROM users
                   WHERE username=%s
                   """, (session['username'],))
    processor = cursor.fetchone()

    cursor.execute("""
        INSERT INTO batch_history
        (batch_id, action, old_status, new_status, changed_by, changed_at)
        VALUES (%s, %s, %s, %s, %s, %s)
    """, (
        batch_id,
        "Ready for Transport",
        "Processing",
        "In Transit",
        processor[0],
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('processor_status'))

@app.route('/retailer_status')
def retailer_status():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Retailer':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
                   SELECT retailer_id, company, outlet_location
                   FROM users
                   WHERE username=%s
                   """, (session['username'],))
    
    profile = cursor.fetchone()
    cursor.fetchall()
    
    profile_incomplete = (
        not profile['retailer_id'] or
        not profile['company'] or
        not profile['outlet_location']
        )

    cursor.execute("""
        SELECT *
        FROM fish_batches
        WHERE status = 'Received at Retailer'
        ORDER BY id DESC
    """)

    batches = cursor.fetchall()

    conn.close()
    
    return render_template(
        'retailer_status.html',
        batches=batches,
        profile_incomplete=profile_incomplete
        )

@app.route('/retailer_sales_history')
def retailer_sales_history():

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Retailer':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT cp.id,
               cp.batch_id,
               cp.quantity,
               cp.purchase_time,
               cp.sold_by,
               fb.fish_type
        FROM customer_purchases cp
        JOIN fish_batches fb ON cp.batch_id = fb.batch_id
        WHERE cp.sold_by=%s
        ORDER BY cp.id DESC
    """, (session['username'],))

    sales = cursor.fetchall()

    conn.close()

    return render_template(
        'retailer_sales_history.html',
        sales=sales
    )


@app.route('/update_retailer_step/<batch_id>/<step>')
def update_retailer_step(batch_id, step):

    if 'username' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()

    if step == "Received from Transporter":

        cursor.execute("""
            UPDATE fish_batches
            SET retailer_step=%s
            WHERE batch_id=%s
        """, (step, batch_id))

    elif step == "Sold to Customer":

        cursor.execute("""
            UPDATE fish_batches
            SET retailer_step=%s,
                status='Sold'
            WHERE batch_id=%s
        """, (step, batch_id))

        cursor.execute("""
                       SELECT retailer_id
                       FROM users
                       WHERE username=%s
                       """, (session['username'],))
        retailer = cursor.fetchone()

        cursor.execute("""
            INSERT INTO batch_history
            (batch_id, action, old_status, new_status, changed_by, changed_at)
            VALUES (%s,%s,%s,%s,%s,NOW())
        """, (
            batch_id,
            'Sold to Customer',
            'Received at Retailer',
            'Sold',
            retailer[0]
        ))

    conn.commit()
    conn.close()

    return redirect(url_for('retailer_status'))

@app.route('/verify_blockchain/<batch_id>')
def verify_blockchain(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True, buffered=True)

    cursor.execute("""
        SELECT *
        FROM fish_batches
        WHERE batch_id=%s
    """, (batch_id,))

    batch = cursor.fetchone()

    if not batch:
        conn.close()
        return "Batch not found"

    current_hash = generate_hash(
        batch['batch_id'],
        batch['fish_type'],
        batch['catch_date'],
        batch['catch_location'],
        batch['quantity'],
        batch['status']
    )

    stored_hash = batch['blockchain_hash']

    if current_hash != stored_hash:

        cursor.execute("""
            SELECT *
            FROM blockchain_alerts
            WHERE batch_id=%s
              AND status='Unresolved'
        """, (batch_id,))

        existing_alert = cursor.fetchone()

        if not existing_alert:

            cursor.execute("""
                INSERT INTO blockchain_alerts
                (batch_id, reason, db_hash, blockchain_hash, status, created_at)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, (
                batch_id,
                f"Blockchain hash mismatch detected for {batch_id}",
                current_hash,
                stored_hash,
                "Unresolved",
                datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            ))

        conn.commit()
        conn.close()

        return redirect(url_for('blockchain_alert_details', batch_id=batch_id))

    conn.close()
    return redirect(url_for('blockchain_audit'))

@app.route('/sync_existing_batches')
def sync_existing_batches():

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT batch_id, blockchain_hash, status, latitude, longitude
        FROM fish_batches
    """)

    batches = cursor.fetchall()

    total_records = get_total_blockchain_records()

    existing_batch_ids = []

    for i in range(total_records):
        record = get_blockchain_record(i)
        existing_batch_ids.append(record[0])

    synced = 0
    skipped = 0

    for batch in batches:

        if batch['batch_id'] in existing_batch_ids:
            skipped += 1
            continue

        blockchain_data = {
            "batch_id": batch["batch_id"],
            "previous_hash": "GENESIS",
            "current_hash": batch["blockchain_hash"],
            "role": "Fisherman",
            "supply_chain_stage": "Fisherman",
            "product_status": batch["status"],
            "gps_coordinates": f"{batch['latitude']},{batch['longitude']}",
            "temperature": "N/A",
            "humidity": "N/A",
            "cold_chain_status": "N/A"
        }

        add_batch_to_blockchain(blockchain_data)

        synced += 1

    conn.close()

    return f"Synced: {synced}, Skipped existing: {skipped}"

@app.route('/restore_batch/<batch_id>', methods=['POST'])
def restore_batch(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM batch_snapshots
        WHERE batch_id=%s
        ORDER BY id DESC
        LIMIT 1
    """, (batch_id,))

    snapshot = cursor.fetchone()

    if not snapshot:
        conn.close()
        return "No snapshot found"

    cursor.execute("""
        UPDATE fish_batches
        SET fish_type=%s,
            catch_date=%s,
            catch_location=%s,
            quantity=%s,
            status=%s,
            blockchain_hash=%s
        WHERE batch_id=%s
    """, (
        snapshot['fish_type'],
        snapshot['catch_date'],
        snapshot['catch_location'],
        snapshot['quantity'],
        snapshot['status'],
        snapshot['blockchain_hash'],
        batch_id
    ))

    cursor.execute("""
        UPDATE blockchain_alerts
        SET status='Restored'
        WHERE batch_id=%s
          AND status='Unresolved'
    """, (batch_id,))

    conn.commit()
    conn.close()

    return redirect(url_for('blockchain_alert_details', batch_id=batch_id))

@app.route('/consumer_batch/<batch_id>')
def consumer_batch(batch_id):

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
                   SELECT 
                   *,
                   status AS batch_status
                   FROM fish_batches
                   WHERE batch_id=%s
                   """, (batch_id,))

    batch = cursor.fetchone()


    if not batch:
        conn.close()
        return "Batch not found"
    
    status = batch[cursor.column_names.index("batch_status")]
    
    print("BATCH STATUS:", status)
    allowed_statuses = [
        "Received at Retailer",
        "Sold",
        "Fully Sold",
        "Delivered"
        ]
    
    if status not in allowed_statuses:
        conn.close()
        return "This seafood batch is not available for consumer verification yet."

    cursor.execute("""
                   SELECT rating,
                   review,
                   created_at
                   FROM consumer_reviews
                   ORDER BY id DESC
                   LIMIT 20
                   """)
    reviews = cursor.fetchall()

    cursor.execute("""
                   SELECT action, old_status, new_status, changed_by, changed_at
                   FROM batch_history
                   WHERE batch_id=%s
                   ORDER BY id ASC
                   """, (batch_id,))
    
    history = cursor.fetchall()

    cursor.execute("""
                   SELECT temperature, humidity, timestamp
                   FROM iot_data
                   WHERE batch_id=%s
                   ORDER BY id ASC
                   """, (batch_id,))
    iot_rows = cursor.fetchall()

    trust_score = 0
    
    if batch and batch[8]:
        trust_score += 40
        
    if history and len(history) > 0:
        trust_score += 20
        
    latest_iot = None
    
    if iot_rows and len(iot_rows) > 0:
        latest_iot = iot_rows[-1]
        trust_score += 15
        
    cursor.execute("""
                   SELECT is_active
                   FROM tracking_sessions
                   WHERE batch_id=%s
                   LIMIT 1
                   """,(batch_id,))
    
    tracking = cursor.fetchone()
    if tracking and tracking[0] == 1:
        trust_score += 15
        
    temperature = None
    humidity = None
    
    if latest_iot:
        temperature = latest_iot[0]
        humidity = latest_iot[1]
        
    if temperature is not None and 0 <= float(temperature) <= 5:
        trust_score += 5
        
    if humidity is not None and 80 <= float(humidity) <= 95:
        trust_score += 5

        print("TRUST SCORE DEBUG")
        print("Blockchain:", batch[8])
        print("History rows:", len(history))
        print("IoT rows:", len(iot_rows))
        print("Tracking:", tracking)
        print("Temperature:", temperature)
        print("Humidity:", humidity)
        print("Final trust_score:", trust_score)

    needle_rotation = (trust_score * 1.8) - 90

    cursor.execute("""
                   SELECT quantity
                   FROM customer_purchases
                   WHERE batch_id=%s
                   ORDER BY id DESC
                   LIMIT 1
                   """, (batch_id,))
    
    purchase = cursor.fetchone()
    if purchase:
        bought_quantity = purchase[0]
            
    else:
        bought_quantity = 0
        
    conn.close()

    import json
    labels = [str(row[2]) for row in iot_rows]
    temperatures = [float(row[0]) for row in iot_rows]
    humidities = [float(row[1]) for row in iot_rows]
    
    return render_template(
        'consumer_batch.html',
        batch=batch,
        reviews=reviews,
        history=history,
        iot_rows=iot_rows,
        trust_score=trust_score,
        labels_json=json.dumps(labels),
        needle_rotation=needle_rotation,
        temperatures_json=json.dumps(temperatures),
        humidities_json=json.dumps(humidities)
        )

def generate_iot_every_8_hours(batch_id, start_time, end_time):
    conn = get_db_connection()
    cursor = conn.cursor()

    current_time = start_time

    while current_time <= end_time:
        temperature = round(random.uniform(1.5, 6.5), 1)
        humidity = round(random.uniform(78, 93), 1)

        if temperature <= 4 and humidity >= 85:
            status = "IDEAL"
            reason = "Cold chain maintained"
        elif temperature <= 5 and humidity >= 80:
            status = "ACCEPTABLE"
            reason = "Within acceptable range"
        elif temperature <= 8 and humidity >= 70:
            status = "WARNING"
            reason = "Cold chain condition slightly unstable"
        else:
            status = "CRITICAL"
            reason = "Cold chain failure detected"

        cursor.execute("""
            INSERT INTO iot_data
            (batch_id, temperature, humidity, gps_location, cold_chain_status, timestamp, reason)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            batch_id,
            temperature,
            humidity,
            "4.2105,101.9758",
            status,
            current_time.strftime('%Y-%m-%d %H:%M:%S'),
            reason
        ))

        current_time += timedelta(hours=8)

    conn.commit()
    conn.close()

@app.route('/submit_review/<batch_id>', methods=['POST'])
def submit_review(batch_id):

    rating = request.form.get('rating')
    review = request.form.get('review')

    if not rating:
        return redirect(url_for('consumer_batch', batch_id=batch_id))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO consumer_reviews
        (batch_id, rating, review, created_at)
        VALUES (%s, %s, %s, %s)
    """, (
        batch_id,
        rating,
        review,
        datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    ))

    conn.commit()
    conn.close()

    return redirect(url_for('consumer_batch', batch_id=batch_id))

@app.route('/blockchain_alert_details/<batch_id>')
def blockchain_alert_details(batch_id):

    if 'username' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'Admin':
        return "Access Denied"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM blockchain_alerts
        WHERE batch_id=%s
        ORDER BY id DESC
        LIMIT 1
    """, (batch_id,))

    alert = cursor.fetchone()

    conn.close()

    return render_template(
        'blockchain_alert_details.html',
        alert=alert
    )

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)