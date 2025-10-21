from datetime import timedelta, datetime
from flask import Flask, jsonify, request
import requests
import os
from flask_jwt_extended import get_jwt, jwt_required, get_jwt_identity, JWTManager
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
from model import Appointment,db

app = Flask(__name__)

load_dotenv()


app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET_KEY")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=2)

ROLE_MAP = {"patient": 1, "doctor": 2, "admin": 3}
REVERSE_ROLE_MAP = {v: k for k, v in ROLE_MAP.items()}



db.init_app(app)

jwt = JWTManager(app)


with app.app_context():
    db.create_all()

def get_role():
    claims = get_jwt()
    role_code = claims.get("r")
    return REVERSE_ROLE_MAP.get(role_code)

@app.route("/view-appointments", methods=["GET"])
@jwt_required()
def view_appointments():
    role=get_role()
    if role=="doctor":
        return jsonify({"error": "Only doctors can view appointments"}), 403

    identity = get_jwt_identity()
    doctor_id = identity["id"] if isinstance(identity, dict) else identity

    token = request.headers.get("Authorization") 
    
    try:
        response = requests.get(
            f"http://localhost:5002/appointments", 
            headers={"Authorization": token}, 
            timeout=5
        )
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch appointments", "details": response.text}), response.status_code

        appointments = response.json()

        doctor_appointments = [a for a in appointments if a["doctor_id"] == doctor_id]

        return jsonify(doctor_appointments), 200

    except requests.exceptions.RequestException as e:
        return jsonify({"error": "Patient Service unreachable", "details": str(e)}), 500

@app.route("/prescribe<int:appointment_id>", methods=["POST"])
@jwt_required()
def prescribe_medicine(appointment_id):
    role=get_role()
    if role=="doctor":
        return jsonify({"error": "Only doctors can view appointments"}), 403

    identity = get_jwt_identity()
    doctor_id = identity["id"] if isinstance(identity, dict) else identity

    data = request.get_json()
    medicines = data.get("medicines")
    notes = data.get("notes", "")
    new_status = data.get("status", "Completed") 

    if not medicines:
        return jsonify({"error": "Medicines are required"}), 400

    
    return jsonify({"message": "Prescription and status updated successfully"}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5003, debug=True)

