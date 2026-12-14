# API examples with curl

```bash
export ODOO=http://localhost:8069
export KEY=your_api_key   # Preferences > Account Security > New API Key
```

**Who am I?**
```bash
curl -s $ODOO/api/v1 -H "Authorization: Bearer $KEY"
```

**Search companies, page 2**
```bash
curl -s "$ODOO/api/v1/partners?is_company=true&q=sarl&limit=10&offset=10&order=name%20asc" \
     -H "Authorization: Bearer $KEY"
```

**Tasks of a project**
```bash
curl -s "$ODOO/api/v1/tasks?project_id=3" -H "Authorization: Bearer $KEY"
```

**Create a task**
```bash
curl -s -X POST $ODOO/api/v1/tasks \
     -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
     -d '{"name": "Fix login on Android", "project_id": 3, "user_ids": [2], "priority": "1"}'
```

**Move a task to another stage**
```bash
curl -s -X PATCH $ODOO/api/v1/tasks/42 \
     -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
     -d '{"stage_id": 5}'
```

**Delete a task**
```bash
curl -s -X DELETE $ODOO/api/v1/tasks/42 -H "Authorization: Bearer $KEY" -o /dev/null -w "%{http_code}\n"
# 204
```

**Error format**
```json
{"error": {"code": "bad_request", "message": "Some fields cannot be written.",
           "details": {"invalid_fields": ["create_uid"], "writable_fields": ["description", "name", "..."]}}}
```
