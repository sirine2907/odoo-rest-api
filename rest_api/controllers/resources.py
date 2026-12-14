"""Resources exposed by the API.

Only the models and fields listed here are reachable: adding a resource is a
conscious decision, never a side effect of installing a module.
"""

RESOURCES = {
    "partners": {
        "model": "res.partner",
        "fields": [
            "id",
            "name",
            "is_company",
            "email",
            "phone",
            "street",
            "city",
            "zip",
            "country_id",
            "parent_id",
        ],
        "writable": ["name", "is_company", "email", "phone", "street", "city", "zip", "country_id", "parent_id"],
        "search": ["name", "email", "phone"],
        "filters": ["is_company", "country_id", "parent_id"],
    },
    "projects": {
        "model": "project.project",
        "fields": ["id", "name", "partner_id", "user_id", "task_count", "date_start", "date"],
        "writable": ["name", "partner_id", "user_id", "date_start", "date"],
        "search": ["name"],
        "filters": ["partner_id", "user_id"],
    },
    "tasks": {
        "model": "project.task",
        "fields": [
            "id",
            "name",
            "description",
            "project_id",
            "stage_id",
            "user_ids",
            "partner_id",
            "priority",
            "date_deadline",
            "tag_ids",
            "create_date",
            "write_date",
        ],
        "writable": [
            "name",
            "description",
            "project_id",
            "stage_id",
            "user_ids",
            "partner_id",
            "priority",
            "date_deadline",
            "tag_ids",
        ],
        "search": ["name"],
        "filters": ["project_id", "stage_id", "partner_id", "priority"],
    },
}
