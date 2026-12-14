import functools
import json
import logging

from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import AccessDenied, AccessError, MissingError, UserError, ValidationError
from odoo.http import request

from .resources import RESOURCES
from .serializer import PayloadError, deserialize_values, serialize_record

_logger = logging.getLogger(__name__)

API_PREFIX = "/api/v1"
DEFAULT_LIMIT = 20
MAX_LIMIT = 100


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def _error_response(status, code, message, details=None):
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return request.make_json_response(body, status=status)


def api_endpoint(func):
    """Authenticate the API key, run ``func`` and turn exceptions into JSON errors.

    On any error the transaction is rolled back, so a failed request never
    leaves half-written data behind.
    """

    @functools.wraps(func)
    def wrapper(self, *args, **kwargs):
        try:
            _authenticate()
            return func(self, *args, **kwargs)
        except ApiError as error:
            response = _error_response(error.status, error.code, error.message, error.details)
        except PayloadError as error:
            response = _error_response(400, "bad_request", str(error), error.details)
        except (AccessError, AccessDenied):
            response = _error_response(403, "forbidden", "You are not allowed to access this resource.")
        except (MissingError, NotFound):
            response = _error_response(404, "not_found", "Record not found.")
        except (ValidationError, UserError) as error:
            response = _error_response(422, "validation_error", str(error))
        except ValueError as error:
            response = _error_response(400, "bad_request", str(error))
        except Exception:
            _logger.exception("Unexpected error in REST API")
            response = _error_response(500, "server_error", "Unexpected server error.")
        request.env.cr.rollback()
        return response

    return wrapper


def _authenticate():
    """Accept ``Authorization: Bearer <key>`` or ``X-API-Key: <key>``."""
    header = request.httprequest.headers.get("Authorization", "")
    key = header[7:].strip() if header.lower().startswith("bearer ") else ""
    key = key or request.httprequest.headers.get("X-API-Key", "").strip()
    if not key:
        raise ApiError(401, "unauthorized", "Missing API key.")
    uid = request.env["res.users.apikeys"]._check_credentials(scope="rpc", key=key)
    if not uid:
        raise ApiError(401, "unauthorized", "Invalid API key.")
    request.update_env(user=uid)


def _get_resource(name):
    resource = RESOURCES.get(name)
    if not resource:
        raise ApiError(404, "unknown_resource", f"Unknown resource '{name}'.", {"resources": sorted(RESOURCES)})
    return resource, request.env[resource["model"]]


def _read_body():
    try:
        return json.loads(request.httprequest.get_data() or b"{}")
    except ValueError:
        raise ApiError(400, "invalid_json", "The request body is not valid JSON.")


def _int_arg(name, default, minimum=0, maximum=None):
    raw = request.httprequest.args.get(name)
    if raw in (None, ""):
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ApiError(400, "bad_request", f"'{name}' must be an integer.")
    if value < minimum or (maximum is not None and value > maximum):
        raise ApiError(400, "bad_request", f"'{name}' must be between {minimum} and {maximum}.")
    return value


def _build_domain(resource, model):
    args = request.httprequest.args
    domain = []
    query = (args.get("q") or "").strip()
    if query:
        search_fields = resource["search"]
        domain += ["|"] * (len(search_fields) - 1) + [(f, "ilike", query) for f in search_fields]
    for name in resource["filters"]:
        if name not in args:
            continue
        raw = args[name]
        field = model._fields[name]
        if field.type == "boolean":
            value = raw.lower() in ("1", "true", "yes")
        elif field.type == "many2one":
            if raw.lower() in ("null", "false", ""):
                value = False
            elif raw.isdigit():
                value = int(raw)
            else:
                raise ApiError(400, "bad_request", f"Filter '{name}' expects an id.")
        else:
            value = raw
        domain.append((name, "=", value))
    return domain


def _build_order(resource):
    order = (request.httprequest.args.get("order") or "id asc").strip()
    parts = order.split()
    direction = parts[1].lower() if len(parts) > 1 else "asc"
    if len(parts) > 2 or parts[0] not in resource["fields"] or direction not in ("asc", "desc"):
        raise ApiError(400, "bad_request", "Invalid 'order'. Use e.g. 'name asc' or 'id desc'.")
    return f"{parts[0]} {direction}"


class RestApiController(http.Controller):
    @http.route(API_PREFIX, type="http", auth="public", methods=["GET"], csrf=False, save_session=False)
    @api_endpoint
    def index(self):
        return request.make_json_response(
            {
                "version": "1",
                "user": {"id": request.env.user.id, "name": request.env.user.name},
                "resources": sorted(RESOURCES),
            }
        )

    @http.route(
        f"{API_PREFIX}/<string:resource_name>",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    @api_endpoint
    def list_records(self, resource_name, **kwargs):
        resource, model = _get_resource(resource_name)
        limit = _int_arg("limit", DEFAULT_LIMIT, minimum=1, maximum=MAX_LIMIT)
        offset = _int_arg("offset", 0, minimum=0)
        domain = _build_domain(resource, model)
        records = model.search(domain, limit=limit, offset=offset, order=_build_order(resource))
        return request.make_json_response(
            {
                "data": [serialize_record(rec, resource["fields"]) for rec in records],
                "meta": {"total": model.search_count(domain), "limit": limit, "offset": offset},
            }
        )

    @http.route(
        f"{API_PREFIX}/<string:resource_name>/<int:record_id>",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        save_session=False,
    )
    @api_endpoint
    def get_record(self, resource_name, record_id, **kwargs):
        resource, model = _get_resource(resource_name)
        record = model.browse(record_id).exists()
        if not record:
            raise MissingError("not found")
        return request.make_json_response({"data": serialize_record(record, resource["fields"])})

    @http.route(
        f"{API_PREFIX}/<string:resource_name>",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    @api_endpoint
    def create_record(self, resource_name, **kwargs):
        resource, model = _get_resource(resource_name)
        vals = deserialize_values(model, _read_body(), resource["writable"])
        record = model.create(vals)
        return request.make_json_response({"data": serialize_record(record, resource["fields"])}, status=201)

    @http.route(
        f"{API_PREFIX}/<string:resource_name>/<int:record_id>",
        type="http",
        auth="public",
        methods=["PATCH", "PUT"],
        csrf=False,
        save_session=False,
    )
    @api_endpoint
    def update_record(self, resource_name, record_id, **kwargs):
        resource, model = _get_resource(resource_name)
        record = model.browse(record_id).exists()
        if not record:
            raise MissingError("not found")
        record.write(deserialize_values(model, _read_body(), resource["writable"]))
        return request.make_json_response({"data": serialize_record(record, resource["fields"])})

    @http.route(
        f"{API_PREFIX}/<string:resource_name>/<int:record_id>",
        type="http",
        auth="public",
        methods=["DELETE"],
        csrf=False,
        save_session=False,
    )
    @api_endpoint
    def delete_record(self, resource_name, record_id, **kwargs):
        _resource, model = _get_resource(resource_name)
        record = model.browse(record_id).exists()
        if not record:
            raise MissingError("not found")
        record.unlink()
        return request.make_response("", status=204)
