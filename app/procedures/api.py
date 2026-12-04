from flask import Blueprint, request, jsonify
from app.models.user import db
from app.models.enums import Status_variable as statuses

api_bp = Blueprint('api', __name__, url_prefix='/api')

@api_bp.route('/')
def api_index():
    return "Fuck. This is start page of api\n"

from app.procedures.repos import repos
from app.procedures.issues import issues
from app.procedures.contributors import contributors