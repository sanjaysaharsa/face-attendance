import os

from flask import Flask, request, jsonify, render_template,  session, redirect, url_for, flash
from flask import send_from_directory
from flask_cors import CORS
from datetime import datetime, date
import mysql.connector
from mysql.connector import pooling
import base64
import json
from io import BytesIO
import numpy as np
from PIL import Image
import hashlib  # For password hashing

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Set up app secret key for sessions
app.secret_key = os.environ.get("SESSION_SECRET", "my_secret_key")

# MySQL Database Configuration
DB_CONFIG = {
    'host': os.environ.get('MYSQL_HOST', 'BABY'),
    'user': os.environ.get('MYSQL_USER', 'chaitan5434v'),
    'password': os.environ.get('MYSQL_PASSWORD', 'master@123'),
    'database': os.environ.get('MYSQL_DATABASE', 'face_attendance'),
    'port': int(os.environ.get('MYSQL_PORT', '3306')),
    'charset': 'utf8mb4',
    'collation': 'utf8mb4_unicode_ci',
    'raise_on_warnings': True
}

# Create a connection pool - declare globally first
cnx_pool = None

try:
    cnx_pool = mysql.connector.pooling.MySQLConnectionPool(
        pool_name="mypool",
        pool_size=5,
        **DB_CONFIG
    )
    print("MySQL Connection Pool created successfully")
    
    # Test connection by getting one from the pool
    cnx = cnx_pool.get_connection()
    print("Successfully connected to MySQL database!")
    cnx.close()
except mysql.connector.Error as err:
    print(f"Error connecting to MySQL: {err}")

# Function to get a connection from the pool
def get_db_connection():
    global cnx_pool
    try:
        if cnx_pool is None:
            # Attempt to create the pool if it doesn't exist
            cnx_pool = mysql.connector.pooling.MySQLConnectionPool(
                pool_name="mypool",
                pool_size=5,
                **DB_CONFIG
            )
        return cnx_pool.get_connection()
    except mysql.connector.Error as err:
        print(f"Error getting connection from pool: {err}")
        # Attempt to recreate the pool if it failed
        cnx_pool = mysql.connector.pooling.MySQLConnectionPool(
            pool_name="mypool",
            pool_size=5,
            **DB_CONFIG
        )
        return cnx_pool.get_connection()

# Function to initialize database tables if they don't exist
def init_db():
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        
        # Create users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(64) NOT NULL UNIQUE,
                password VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        ''')
        
        # Create students table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(64) NOT NULL,
                rollNumber VARCHAR(64) NOT NULL,
                name VARCHAR(255) NOT NULL,
                father_name VARCHAR(255) NOT NULL,
                mother_name VARCHAR(255) NOT NULL,
                date_of_birth DATE NOT NULL,
                class_name VARCHAR(64) NOT NULL,
                category VARCHAR(64) NOT NULL,
                gender VARCHAR(64) NOT NULL,
                academicYear VARCHAR(64) NOT NULL,
                faceEmbeddings LONGTEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uix_username_rollNumber (username, rollNumber),
                FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        ''')
        
        # Create attendance table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(64) NOT NULL,
                rollNumber VARCHAR(64) NOT NULL,
                date DATE NOT NULL,
                time TIME NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (username) REFERENCES users(username) ON DELETE CASCADE,
                CONSTRAINT uix_attendance_date UNIQUE (username, rollNumber, date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        ''')
        
        connection.commit()
        print("Database tables created successfully")
    except mysql.connector.Error as err:
        print(f"Error creating tables: {err}")
    finally:
        cursor.close()
        connection.close()

# Call init_db function to ensure tables exist
init_db()

# Global variables for optional modules
cv2 = None
mp = None
mp_face_detection = None
mp_face_mesh = None
face_detection = None

# Try to import CV2
try:
    import cv2
    print("OpenCV loaded successfully")
except ImportError:
    print("Warning: OpenCV (cv2) not available. Some features may be limited.")

# Try to import mediapipe for face detection
try:
    import mediapipe as mp
    mp_face_detection = mp.solutions.face_detection
    mp_face_mesh = mp.solutions.face_mesh
    face_detection = mp_face_detection.FaceDetection(min_detection_confidence=0.5)
    print("MediaPipe loaded successfully")
except ImportError:
    print("Warning: MediaPipe not available. Some features may be limited.")

# Helper function for password hashing
def hash_password(password):
    # Create a new sha256 hash
    h = hashlib.sha256()
    # Update with the password
    h.update(password.encode('utf-8'))
    # Return the hexadecimal digest
    return h.hexdigest()

# Helper function to verify password
def verify_password(stored_password, provided_password):
    # Hash the provided password
    hashed_provided = hash_password(provided_password)
    # Compare with stored password
    return stored_password == hashed_provided

# Helper function for face detection when cascade fails
def has_face_simple_detection(gray_img):
    """Simple face detection based on image statistics - checks for variations in pixel values"""
    # Resize for faster processing
    resized = cv2.resize(gray_img, (100, 100)) if cv2 is not None else gray_img
    
    # Calculate image statistics
    if cv2 is not None:
        # Using OpenCV
        mean_val = cv2.mean(resized)[0]
        std_dev = cv2.meanStdDev(resized)[1][0][0]
        
        # Calculate histogram-based features (better for face vs no-face detection)
        hist = cv2.calcHist([resized], [0], None, [256], [0, 256])
        hist_norm = hist / hist.sum()  # Normalize histogram
        non_zero_bins = np.count_nonzero(hist_norm > 0.01)  # Number of significant bins
    else:
        # Using numpy as fallback
        mean_val = np.mean(resized)
        std_dev = np.std(resized)
        hist, _ = np.histogram(resized.ravel(), 256, [0, 256])
        hist_norm = hist / hist.sum()
        non_zero_bins = np.count_nonzero(hist_norm > 0.01)
    
    # Check if the image has enough variation to likely contain a face
    # Faces typically have higher contrast than empty backgrounds
    # and a more complex histogram distribution
    print(f"Image stats: mean={mean_val}, std_dev={std_dev}, significant_bins={non_zero_bins}")
    
    # Improved criteria for face detection:
    # 1. Standard deviation must be sufficiently high (detail/contrast)
    # 2. Mean value must be in reasonable range (not too dark or bright)
    # 3. Histogram must have sufficient complexity (not just a few values)
    has_face = (std_dev > 40 and  # Increased threshold for std_dev
               30 < mean_val < 220 and  # Narrowed acceptable mean range
               non_zero_bins > 20)  # Require complex histogram
    
    print(f"Improved simple face detection result: {has_face}")
    return has_face

# Function to calculate similarity between face embeddings
def calculate_face_similarity(embedding1, embedding2):
    """
    Calculate cosine similarity between two face embeddings.
    Returns a value between 0 and 1, where 1 means identical.
    """
    # Convert to numpy arrays if they're not already
    if not isinstance(embedding1, np.ndarray):
        embedding1 = np.array(embedding1)
    if not isinstance(embedding2, np.ndarray):
        embedding2 = np.array(embedding2)
    
    # Calculate dot product
    dot_product = np.dot(embedding1, embedding2)
    
    # Calculate magnitudes
    magnitude1 = np.sqrt(np.sum(np.square(embedding1)))
    magnitude2 = np.sqrt(np.sum(np.square(embedding2)))
    
    # Calculate cosine similarity
    if magnitude1 * magnitude2 == 0:
        return 0
    
    similarity = dot_product / (magnitude1 * magnitude2)
    return similarity

# Routes definition
@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory('static', filename)

# Serve the index.html file
@app.route('/')
def index():
    return send_from_directory('templates', 'index.html')

# Serve the registration.html file
@app.route('/registration')
def registration():
    return send_from_directory('templates', 'registration.html')

@app.route('/api/register', methods=['POST'])
def api_register():
    """API endpoint for user registration"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    
    # Check if user already exists
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        existing_user = cursor.fetchone()
        
        if existing_user:
            return jsonify({'error': 'Username already exists'}), 400
        
        # Hash the password
        hashed_password = hash_password(password)
        
        # Create a new user
        cursor.execute(
            "INSERT INTO users (username, password) VALUES (%s, %s)",
            (username, hashed_password)
        )
        connection.commit()
        
        return jsonify({'message': 'User registered successfully'}), 201
    except mysql.connector.Error as err:
        print(f"Database error during registration: {err}")
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/api/login', methods=['POST'])
def api_login():
    """API endpoint for user login"""
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    
    # Check if user exists
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        
        if not user or not verify_password(user['password'], password):
            return jsonify({'error': 'Invalid username or password'}), 401
        
        # Set session variables
        session['username'] = user['username']
        
        return jsonify({'message': 'Login successful'}), 200
    except mysql.connector.Error as err:
        print(f"Database error during login: {err}")
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/detect_face', methods=['POST'])
def detect_face():
    """Detect if a face is present in the uploaded image"""
    if 'image' not in request.json:
        return jsonify({'error': 'No image provided'}), 400
        
    try:
        # Get the base64 encoded image from the request
        image_data = request.json['image']
        
        # Remove data URL prefix if present
        if ',' in image_data:
            image_data = image_data.split(',')[1]
            
        # Decode the base64 image
        image_bytes = base64.b64decode(image_data)
        
        # Load image with OpenCV for face detection
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            return jsonify({'error': 'Failed to decode image', 'faceDetected': False}), 400
        
        # Convert to grayscale for face detection
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Apply histogram equalization to improve face detection in different lighting
        gray_equalized = cv2.equalizeHist(gray)
        
        face_detected = False
        faces = []
        mediapipe_detected = False
        
        # 1. Try MediaPipe first (if available) - more accurate for frontal faces
        if mp_face_detection is not None and face_detection is not None:
            try:
                # Convert to RGB for MediaPipe
                rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                # Run MediaPipe face detection
                results = face_detection.process(rgb_img)
                if results.detections:
                    mediapipe_detected = True
                    print(f"MediaPipe detected {len(results.detections)} faces")
                    # Validate the detection by checking confidence score
                    for detection in results.detections:
                        if detection.score[0] > 0.7:  # High confidence threshold
                            face_detected = True
                            break
            except Exception as e:
                print(f"Error using MediaPipe: {str(e)}")
                
        # 2. Try Haar Cascade if MediaPipe didn't detect a face
        if not face_detected:
            try:
                cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
                print(f"Loading cascade from: {cascade_path}")
                face_cascade = cv2.CascadeClassifier(cascade_path)
                
                if not face_cascade.empty():
                    # Use stricter parameters to avoid false positives:
                    # - Higher minNeighbors (10 instead of 5) requires more evidence
                    # - Larger minimum face size (50x50 instead of 30x30)
                    faces = face_cascade.detectMultiScale(
                        gray_equalized, 
                        scaleFactor=1.1, 
                        minNeighbors=8,  # Increased from 5 to 8 for more strict detection
                        minSize=(50, 50),  # Increased size for more reliable detection
                        flags=cv2.CASCADE_SCALE_IMAGE
                    )
                    
                    if len(faces) > 0:
                        # Verify face size is significant compared to image
                        img_height, img_width = gray.shape
                        img_area = img_height * img_width
                        
                        for (x, y, w, h) in faces:
                            face_area = w * h
                            face_ratio = face_area / img_area
                            # Face should be at least 5% of the image
                            if face_ratio > 0.05:  
                                face_detected = True
                                break
            except Exception as e:
                print(f"Error using cascade classifier: {str(e)}")
        
        # 3. Use simple detection as last resort
        if not face_detected and not mediapipe_detected:
            face_detected = has_face_simple_detection(gray)
        
        print(f"Final face detection result: {face_detected}, OpenCV faces: {len(faces)}, MediaPipe: {mediapipe_detected}")
        
        return jsonify({'faceDetected': face_detected}), 200
    except Exception as e:
        print(f"Error in face detection: {str(e)}")
        return jsonify({'error': str(e), 'faceDetected': False}), 500

@app.route('/extract_embeddings', methods=['POST'])
def extract_embeddings():
    """Extract face embeddings from the uploaded image"""
    if 'image' not in request.json:
        return jsonify({'error': 'No image provided'}), 400
        
    try:
        # Get the base64 encoded image from the request
        image_data = request.json['image']
        
        # Remove data URL prefix if present (e.g., "data:image/jpeg;base64,")
        if ',' in image_data:
            image_data = image_data.split(',')[1]
            
        # Decode the base64 image
        image_bytes = base64.b64decode(image_data)
        img = Image.open(BytesIO(image_bytes))
        
        # Convert to RGB if needed and to numpy array
        img = img.convert('RGB')
        img_np = np.array(img)

        # Create a simple embedding using basic image statistics
        # This is not as good as a real face embedding from a neural network model,
        # but it's a reasonable alternative that allows the app to run without dependencies
        print("Using simplified face embeddings generator")
        img_resized = img.resize((64, 64))
        img_array = np.array(img_resized)
        
        # Calculate simple statistical features of the image
        # Convert to grayscale for simplicity
        if img_array.shape[2] == 3:  # RGB
            gray = np.mean(img_array, axis=2)
        else:
            gray = img_array[:,:,0]  # Just use first channel
        
        # Create a simple 128-dimensional feature vector
        # This is not as good as FaceNet's embeddings but will allow the app to run
        mean_values = np.mean(gray, axis=1)
        std_values = np.std(gray, axis=1)
        min_values = np.min(gray, axis=1)
        max_values = np.max(gray, axis=1)
        
        # Combine features into a 128-dim vector (32x4)
        features = []
        for i in range(32):
            features.append(float(mean_values[i*2]))
            features.append(float(std_values[i*2]))
            features.append(float(min_values[i*2]))
            features.append(float(max_values[i*2]))
        
        embeddings = features
            
        return jsonify({'embedding': embeddings}), 200
    except Exception as e:
        print(f"Error extracting embeddings: {str(e)}")
        return jsonify({'error': str(e)}), 500

@app.route('/register_student', methods=['POST'])
def register_student():
    """Register a new student with face embeddings"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    required_fields = ['username', 'rollNumber', 'name', 'father_name', 
                      'mother_name', 'date_of_birth', 'category', 
                      'gender', 'class', 'academicYear', 'faceEmbeddings']
    
    # Check if all required fields are present
    for field in required_fields:
        if field not in data:
            return jsonify({'error': f'{field} is required'}), 400
    
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        # Check if user exists
        cursor.execute("SELECT * FROM users WHERE username = %s", (data['username'],))
        user = cursor.fetchone()
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Check if student already exists
        cursor.execute(
            "SELECT * FROM students WHERE username = %s AND rollNumber = %s",
            (data['username'], data['rollNumber'])
        )
        existing_student = cursor.fetchone()
        
        if existing_student:
            return jsonify({'error': 'Student with this roll number already exists'}), 400
        
        # Parse date of birth
        dob = datetime.strptime(data['date_of_birth'], '%Y-%m-%d').date()
        
        # Log registration data for debugging
        print(f"Registering student with username: {data['username']}")
        print(f"Face embeddings type: {type(data['faceEmbeddings'])}")
        print(f"Face embeddings length: {len(data['faceEmbeddings']) if isinstance(data['faceEmbeddings'], list) else 'Not a list'}")
        
        # Convert face embeddings to JSON string for MySQL
        face_embeddings_json = json.dumps(data['faceEmbeddings'])
        
        # Create a new student record
        cursor.execute("""
            INSERT INTO students (
                username, rollNumber, name, father_name, mother_name,
                date_of_birth, class_name, category, gender, academicYear, faceEmbeddings
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            data['username'],
            data['rollNumber'],
            data['name'],
            data['father_name'],
            data['mother_name'],
            dob,
            data['class'],  # Note the rename from 'class' to 'class_name' in DB schema
            data['category'],
            data['gender'],
            data['academicYear'],
            face_embeddings_json  # Store as JSON string
        ))
        
        connection.commit()
        return jsonify({'message': 'Student registered successfully'}), 201
    except mysql.connector.Error as err:
        print(f"Database error during student registration: {err}")
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    """Mark attendance for a student"""
    data = request.get_json()
    
    if not data or 'username' not in data or 'rollNumber' not in data:
        return jsonify({'error': 'Username and roll number are required'}), 400
    
    username = data['username']
    roll_number = data['rollNumber']
    
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        # Check if student exists
        cursor.execute(
            "SELECT * FROM students WHERE username = %s AND rollNumber = %s",
            (username, roll_number)
        )
        student = cursor.fetchone()
        
        if not student:
            return jsonify({'error': 'Student not found'}), 404
        
        # Get current date and time
        current_date = date.today()
        current_time = datetime.now().time()
        
        # Check if attendance for today already exists
        cursor.execute(
            "SELECT * FROM attendance WHERE username = %s AND rollNumber = %s AND date = %s",
            (username, roll_number, current_date)
        )
        existing_attendance = cursor.fetchone()
        
        if existing_attendance:
            return jsonify({'message': 'Attendance already marked for today'}), 200
        
        # Create new attendance record
        cursor.execute(
            "INSERT INTO attendance (username, rollNumber, date, time) VALUES (%s, %s, %s, %s)",
            (username, roll_number, current_date, current_time)
        )
        
        connection.commit()
        return jsonify({'message': 'Attendance marked successfully'}), 201
    except mysql.connector.Error as err:
        print(f"Database error during attendance marking: {err}")
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/get_students', methods=['GET'])
def get_students():
    """Get list of students for a user"""
    username = request.args.get('username')
    
    if not username:
        return jsonify({'error': 'Username parameter is required'}), 400
    
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        cursor.execute(
            "SELECT rollNumber, name, class_name, gender FROM students WHERE username = %s",
            (username,)
        )
        students = cursor.fetchall()
        
        student_list = []
        for student in students:
            student_list.append({
                'rollNumber': student['rollNumber'],
                'name': student['name'],
                'class': student['class_name'],  # Note: DB field is class_name but return as class
                'gender': student['gender']
            })
            
        return jsonify({'students': student_list}), 200
    except mysql.connector.Error as err:
        print(f"Database error retrieving students: {err}")
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        connection.close()

@app.route('/student_details', methods=['GET'])
def get_student_details():
    """Get detailed information for a specific student"""
    username = request.args.get('username')
    roll_number = request.args.get('rollNumber')
    
    if not username or not roll_number:
        return jsonify({'error': 'Username and roll number are required'}), 400
    
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    
    try:
        # Get student details
        cursor.execute(
            "SELECT * FROM students WHERE username = %s AND rollNumber = %s",
            (username, roll_number)
        )
        student = cursor.fetchone()
        
        if not student:
            return jsonify({'error': 'Student not found'}), 404
            
        # Get all attendance records for this student
        cursor.execute(
            "SELECT date, time FROM attendance WHERE username = %s AND rollNumber = %s ORDER BY date DESC",
            (username, roll_number)
        )
        attendance_records = cursor.fetchall()
        
        attendance_list = []
        for record in attendance_records:
            attendance_list.append({
                'date': record['date'].strftime('%Y-%m-%d'),
                'time': record['time'].strftime('%H:%M:%S')
            })
            
        student_details = {
            'rollNumber': student['rollNumber'],
            'name': student['name'],
            'father_name': student['father_name'],
            'mother_name': student['mother_name'],
            'date_of_birth': student['date_of_birth'].strftime('%Y-%m-%d'),
            'class': student['class_name'],  # Note: DB field is class_name but return as class
            'category': student['category'],
            'gender': student['gender'],
            'academicYear': student['academicYear'],
            'attendance': attendance_list
        }
        
        return jsonify({'student': student_details}), 200
    except mysql.connector.Error as err:
        print(f"Database error retrieving student details: {err}")
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        connection.close()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)