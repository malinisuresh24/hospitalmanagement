from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
import requests
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta
from models import db, User
import os
from dotenv import load_dotenv


load_dotenv()

app = Flask(__name__)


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

@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    full_name = data.get("full_name")
    email = data.get("email")
    password = data.get("password")
    

    if not all([full_name, email, password]):
        return jsonify({"error": "Missing required fields"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already registered"}), 409

    new_user = User(full_name=full_name, email=email, role='patient')
    new_user.set_password(password)

    db.session.add(new_user)
    db.session.commit()

    return jsonify({"message": "User registered successfully "}), 201



ADMIN_SERVICE_URL = "http://localhost:5001/doctors"  


@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    email = data.get("email")
    role = data.get("role")
    password = data.get("password")

    
    if role.lower() == "doctor":
      
        try:
            response = requests.get(f"{ADMIN_SERVICE_URL}/{email}")
        except requests.exceptions.ConnectionError:
            return jsonify({"error": "Admin service not reachable"}), 503

        if response.status_code != 200:
            return jsonify({"error": "Invalid email or password"}), 401

        doctor = response.json()
        if not check_password_hash(doctor["password"], password):
            return None, "Invalid email or password", 401

       
        role_code = ROLE_MAP.get(doctor["role"].lower(), 0)

        token = create_access_token(
            identity=str(doctor["id"]),
            additional_claims={"r": role_code}
        )

        return jsonify({
            "message": "Doctor login successful",
            "token": token,
            "user": {
                "id": doctor["id"],
                "email": doctor["email"],
                "role": doctor["role"]
            }
        }), 200

    
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password"}), 401

    role_code = ROLE_MAP.get(user.role.lower(), "U")
    token = create_access_token(
        identity=str(user.id),
        additional_claims={"r": role_code}
    )

    return jsonify({
        "message": f"{user.role.capitalize()} login successful",
        "token": token,
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role
        }
    }), 200




@app.route("/validate-token", methods=["GET"])
@jwt_required()
def validate_token():
    user = get_jwt_identity()
    return jsonify({"valid": True, "user": user}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
