{
    "name": "REST API",
    "version": "17.0.1.0.0",
    "summary": "JSON REST API for contacts, projects and tasks, secured with Odoo API keys",
    "description": """
REST API
========
A small, explicit REST layer on top of the Odoo ORM:

* ``GET/POST /api/v1/<resource>`` and ``GET/PATCH/DELETE /api/v1/<resource>/<id>``
* resources: partners, projects, tasks (white-listed fields only)
* authentication with the standard Odoo API keys (``Authorization: Bearer <key>``)
* requests run as the key owner, so access rights and record rules apply
* pagination, search, filters and JSON error responses with proper HTTP codes
""",
    "category": "Technical",
    "author": "Sirine Ayadi",
    "website": "https://github.com/sirine2907/odoo-rest-api",
    "license": "LGPL-3",
    "depends": ["project"],
    "data": [],
    "installable": True,
    "application": False,
}
