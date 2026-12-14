# Odoo REST API

[![tests](https://github.com/sirine2907/odoo-rest-api/actions/workflows/tests.yml/badge.svg)](https://github.com/sirine2907/odoo-rest-api/actions/workflows/tests.yml)
![Odoo 17.0](https://img.shields.io/badge/Odoo-17.0-714B67)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![License: LGPL-3](https://img.shields.io/badge/License-LGPL--3-blue)

Odoo 17 module that exposes **contacts, projects and tasks as a clean JSON REST API**, secured with standard
**Odoo API keys**. It comes with an OpenAPI spec and a **Flutter/Dart client**, so a mobile app can read and update
Odoo data without XML-RPC.

```bash
curl -s "http://localhost:8069/api/v1/tasks?project_id=5&limit=1" -H "Authorization: Bearer $KEY"
```

```json
{
  "data": [
    {
      "id": 41,
      "name": "Crash au lancement sur Android 14",
      "description": "<p>Reported by the customer.<br>Steps to reproduce attached in Jira.</p>",
      "project_id": {"id": 5, "name": "Maintenance – Mobile App"},
      "stage_id": {"id": 20, "name": "WIP"},
      "user_ids": [{"id": 8, "name": "Wassef Hassine"}],
      "partner_id": {"id": 51, "name": "Le Parrain"},
      "priority": "1",
      "date_deadline": null,
      "tag_ids": [],
      "create_date": "2026-12-14T11:16:10.546902Z",
      "write_date": "2026-12-14T11:16:11.073534Z"
    }
  ],
  "meta": {"total": 5, "limit": 1, "offset": 0}
}
```

## Endpoints

| Method | URL | Description |
|---|---|---|
| `GET` | `/api/v1` | Current user and available resources |
| `GET` | `/api/v1/{resource}` | List: `q`, `limit` (≤100), `offset`, `order`, filters (`project_id`, `stage_id`, `is_company`…) |
| `GET` | `/api/v1/{resource}/{id}` | Read one record |
| `POST` | `/api/v1/{resource}` | Create (201) |
| `PATCH` / `PUT` | `/api/v1/{resource}/{id}` | Update the given fields |
| `DELETE` | `/api/v1/{resource}/{id}` | Delete (204) |

Resources: `partners`, `projects`, `tasks`. Full spec in [`docs/openapi.yaml`](docs/openapi.yaml), more examples in
[`examples/curl.md`](examples/curl.md).

### Errors

Every error has the same shape: `{"error": {"code", "message", "details?"}}`.

| HTTP | code | When |
|---|---|---|
| 400 | `bad_request` / `invalid_json` | Bad parameter, unknown or read-only field, malformed body |
| 401 | `unauthorized` | Missing or invalid API key |
| 403 | `forbidden` | The key owner has no access (access rights / record rules) |
| 404 | `not_found` / `unknown_resource` | Record or resource does not exist |
| 422 | `validation_error` | Rejected by Odoo business rules (`ValidationError`, `UserError`) |

## Security design

- **Odoo API keys** (*Preferences → Account Security → New API Key*), sent as `Authorization: Bearer <key>`
  or `X-API-Key`. Keys are hashed in the database by Odoo; nothing custom to store.
- Each request **runs as the key owner** (`request.update_env(user=uid)`), so **access rights and record rules
  apply**. A user without "Contact Creation" gets a 403, and tasks of a followers-only project stay hidden.
- **Explicit whitelist** of models, readable fields, writable fields and filters (`controllers/resources.py`).
  Installing another module never exposes new data by accident.
- **Transaction rollback** on any error, so a failed request never leaves half-written data.
- Input validation: types of relational fields, pagination bounds, `order` restricted to known fields
  (no SQL injection through ordering).

## Flutter client

[`examples/flutter_client/lib/odoo_api_client.dart`](examples/flutter_client/lib/odoo_api_client.dart) is a small
typed client (pagination, error mapping to `OdooApiException`):

```dart
final api = OdooApiClient(baseUrl: 'https://my-odoo.com', apiKey: key);
final page = await api.listTasks(projectId: 5);
await api.moveTask(page.items.first.id, stageId: 21);
```

## Installation

```bash
git clone https://github.com/sirine2907/odoo-rest-api.git
cd odoo-rest-api
docker compose up -d   # Odoo 17 + PostgreSQL on http://localhost:8069
```

Install **REST API** from Apps (after *Update Apps List* in developer mode), then create an API key in your user
preferences.

## Tests

16 `HttpCase` tests call the real HTTP endpoints: authentication (missing/invalid key, Bearer and X-API-Key),
pagination and search, invalid parameters, create/update/delete, relational fields, read-only fields, invalid JSON,
ORM validation errors with rollback, access rights and record rules of the key owner.

```bash
odoo -d test_db -i rest_api --test-enable --test-tags /rest_api --stop-after-init
```

They also run on every push with GitHub Actions.

## Project structure

```
rest_api/
├── controllers/
│   ├── main.py          # routes, authentication, error handling
│   ├── resources.py     # whitelist of models / fields / filters
│   └── serializer.py    # record <-> JSON conversion and input validation
└── tests/test_rest_api.py
docs/openapi.yaml
examples/curl.md
examples/flutter_client/
```

## Roadmap

- `?fields=` to choose returned fields, `include=` for related records
- Rate limiting and CORS configuration
- Webhooks (outgoing) on record changes

## En bref (FR)

Module Odoo 17 qui expose les contacts, projets et tâches sous forme d'API REST JSON sécurisée par les clés API
Odoo : pagination, recherche, filtres, codes HTTP corrects, droits d'accès appliqués, spécification OpenAPI,
client Flutter et tests automatisés.

---

Author: **Sirine Ayadi** · License: LGPL-3
