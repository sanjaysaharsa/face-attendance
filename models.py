from datetime import datetime
from main import db
from flask_login import UserMixin

# User model for authentication
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    
    def __repr__(self):
        return f'<User {self.username}>'

# Student model for storing student information and face embeddings
class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), db.ForeignKey('users.username'), nullable=False)
    rollNumber = db.Column(db.String(64), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    father_name = db.Column(db.String(255), nullable=False)
    mother_name = db.Column(db.String(255), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    class_name = db.Column(db.String(64), nullable=False)
    category = db.Column(db.String(64), nullable=False)
    gender = db.Column(db.String(64), nullable=False)
    academicYear = db.Column(db.String(64), nullable=False)
    
    # Store face embeddings as TEXT in MySQL with JSON
    faceEmbeddings = db.Column(db.Text, nullable=False)
    
    # Create a composite unique constraint for username+rollNumber
    __table_args__ = (
        db.UniqueConstraint('username', 'rollNumber', name='uix_username_rollNumber'),
    )
    
    def __repr__(self):
        return f'<Student {self.rollNumber}: {self.name}>'

# Attendance model for storing attendance records
class Attendance(db.Model):
    __tablename__ = 'attendance'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), db.ForeignKey('users.username'), nullable=False)
    rollNumber = db.Column(db.String(64), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)
    
    def __repr__(self):
        return f'<Attendance {self.rollNumber} on {self.date}>'