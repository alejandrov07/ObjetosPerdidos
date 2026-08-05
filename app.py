# app.py
#
# Application factory. Autenticación stateless vía JWT.

import os
from flask import Flask
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

from routers.auth_router import auth_bp
from routers.objetos_router import objetos_bp
from routers.reclamos_router import reclamos_bp
from routers.admin_router import admin_bp


def create_app():
    app = Flask(__name__)

    frontend_origin = os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")
    CORS(app, resources={r"/api/*": {"origins": frontend_origin}})

    app.register_blueprint(auth_bp)
    app.register_blueprint(objetos_bp)
    app.register_blueprint(reclamos_bp)
    app.register_blueprint(admin_bp)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)