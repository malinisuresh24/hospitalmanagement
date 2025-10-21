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



DOCTOR_SERVICE_URL = "http://localhost:5001/doctors" 

def is_patient():
    claims = get_jwt()
    role_code = claims.get("r")
    return role_code == ROLE_MAP["patient"]

def get_role():
    
    claims = get_jwt()
    role_code = claims.get("r")
    return REVERSE_ROLE_MAP.get(role_code)

@app.route("/get-doctors", methods=["GET"])
@jwt_required()
def get_doctors_from_doctor_service():
    token = request.headers.get("Authorization")

    try:
        
        response = requests.get(
            DOCTOR_SERVICE_URL,
            headers={"Authorization": token}, 
            timeout=5
        )

        if response.status_code == 200:
            return jsonify(response.json()), 200
        else:
            return jsonify({"error": "Doctor Service error", "details": response.text}), response.status_code

    except requests.exceptions.RequestException as e:
        return jsonify({"error": "Unable to reach Doctor Service", "details": str(e)}), 500

@app.route("/book-appointment", methods=["POST"])
@jwt_required()
def book_appointment():
    user = get_jwt_identity()
    if not is_patient():
        return jsonify({"error": "Only patients can book appointments"}), 403

    data = request.get_json()
    doctor_id = data.get("doctor_id")
    date_str = data.get("date")
    time_str = data.get("time")
    reason = data.get("reason", "")

    if not all([doctor_id, date_str, time_str]):
        return jsonify({"error": "Missing required fields"}), 400

    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
    time_obj = datetime.strptime(time_str, "%H:%M").time()

    
    appointment = Appointment(
        doctor_id=doctor_id,
        patient_id=user,
        date=date_obj,
        time=time_obj,
        reason=reason
    )
    db.session.add(appointment)
    db.session.commit()

    return jsonify({
        "message": "Appointment booked successfully",
        "appointment_id": appointment.id
    }), 201

@app.route("/appointments", methods=["GET"])
@jwt_required()
def view_appointments():
    identity = get_jwt_identity()
    role = get_role()

    if role == "doctor":
        doctor_id = identity["id"] if isinstance(identity, dict) else identity
        appointments = Appointment.query.filter_by(doctor_id=doctor_id).all()

    elif role == "patient":
        patient_id = identity["id"] if isinstance(identity, dict) else identity
        appointments = Appointment.query.filter_by(patient_id=patient_id).all()

    elif role == "admin":
        appointments = Appointment.query.all()

    else:
        return jsonify({"error": "Invalid role"}), 403

    result = [
        {
            "id": a.id,
            "doctor_id": a.doctor_id,
            "patient_id": a.patient_id,
            "date": a.date.strftime("%Y-%m-%d"),
            "time": a.time.strftime("%H:%M"),
            "status": a.status,
            "reason": a.reason
        }
        for a in appointments
    ]

    return jsonify(result), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002, debug=True)

