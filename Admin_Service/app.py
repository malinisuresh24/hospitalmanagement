from flask import Flask, request, jsonify
from flask_jwt_extended import JWTManager, get_jwt, jwt_required, get_jwt_identity
from model import db, Doctor
from werkzeug.security import generate_password_hash
import os
import requests
from dotenv import load_dotenv


load_dotenv()

app = Flask(__name__) 
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")

ADMIN_SERVICE_URL = "http://localhost:5001/doctors" 

db.init_app(app)
jwt = JWTManager(app)

with app.app_context():
    db.create_all()



ROLE_MAP = {"patient": 1, "doctor": 2, "admin": 3}



def is_admin():
    
    claims = get_jwt()
    role_code = claims.get("r")
    return role_code == ROLE_MAP["admin"]

@app.route("/add-doctor", methods=["POST"])
@jwt_required()
def add_doctor():
    if not is_admin():
        return jsonify({"error": "Admin privileges required"}), 403

    data = request.get_json()
    name = data.get("name")
    role = data.get("role")
    specialization = data.get("specialization")
    email = data.get("email")
    phone = data.get("phone")

    if not all([name, specialization, email]):
        return jsonify({"error": "Missing required fields"}), 400

    raw_password = f"{name}{phone[:4]}"
    hashed_password = generate_password_hash(raw_password)

    
    new_doc = Doctor(
        name=name,
        role=role,
        specialization=specialization,
        email=email,
        phone=phone,
        password=hashed_password
    )

    db.session.add(new_doc)
    db.session.commit()
    return jsonify({"message": "Doctor added successfully"}), 201

@app.route("/update-doctor/<int:doctor_id>", methods=["PUT"])
@jwt_required()
def update_doctor(doctor_id):

    if not is_admin:
        return jsonify({"error": "Admin privileges required"}), 403

    doctor = Doctor.query.get(doctor_id)
    if not doctor:
        return jsonify({"error": "Doctor not found"}), 404

    data = request.get_json()
    doctor.name = data.get("name", doctor.name)
    doctor.specialization = data.get("specialization", doctor.specialization)
    doctor.email = data.get("email", doctor.email)
    doctor.phone = data.get("phone", doctor.phone)

    db.session.commit()
    return jsonify({"message": "Doctor updated successfully"}), 200



@app.route("/delete-doctor/<int:doctor_id>", methods=["DELETE"])
@jwt_required()
def delete_doctor(doctor_id):
    
    if not is_admin:
        return jsonify({"error": "Admin privileges required"}), 403

    doctor = Doctor.query.get(doctor_id)
    if not doctor:
        return jsonify({"error": "Doctor not found"}), 404

    db.session.delete(doctor)
    db.session.commit()
    return jsonify({"message": "Doctor deleted successfully"}), 200

@app.route("/doctors", methods=["GET"])
@jwt_required()
def get_doctors():
    
    if not is_admin:
        return jsonify({"error": "Admin privileges required"}), 403

    doctors = Doctor.query.all()
    doctor_list = [
        {"id": d.id, "name": d.name, "specialization": d.specialization, "email": d.email}
        for d in doctors
    ]
    return jsonify(doctor_list), 200

@app.route("/doctors/<email>", methods=["GET"])
def get_doctor_by_email(email):
    doctor = Doctor.query.filter_by(email=email).first()
    if not doctor:
        return jsonify({"error": "Doctor not found"}), 404

    return jsonify({
        "id": doctor.id,
        "email": doctor.email,
        "password": doctor.password,
        "role": doctor.role
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)
