import json

from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestRestApi(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env,
            login="api_manager",
            groups="base.group_user,base.group_partner_manager,project.group_project_manager",
        )
        cls.basic_user = new_test_user(cls.env, login="api_basic", groups="base.group_user")
        cls.manager_key = cls.env["res.users.apikeys"].with_user(cls.manager)._generate("rpc", "tests")
        cls.basic_key = cls.env["res.users.apikeys"].with_user(cls.basic_user)._generate("rpc", "tests")

        cls.project = cls.env["project.project"].create({"name": "Mobile App"})
        cls.stage_todo, cls.stage_done = cls.env["project.task.type"].create(
            [
                {"name": "To Do", "sequence": 1, "project_ids": [(4, cls.project.id)]},
                {"name": "Done", "sequence": 2, "project_ids": [(4, cls.project.id)]},
            ]
        )
        cls.partners = cls.env["res.partner"].create(
            [{"name": f"API Customer {i:02d}", "is_company": True} for i in range(25)]
        )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _request(self, method, path, key=None, body=None):
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        return self.opener.request(
            method,
            self.base_url() + path,
            data=json.dumps(body) if body is not None else None,
            headers=headers,
            timeout=30,
        )

    # ------------------------------------------------------------------
    # authentication
    # ------------------------------------------------------------------
    def test_missing_key_is_rejected(self):
        response = self._request("GET", "/api/v1/partners")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "unauthorized")

    def test_invalid_key_is_rejected(self):
        response = self._request("GET", "/api/v1/partners", key="not-a-real-key")
        self.assertEqual(response.status_code, 401)

    def test_index_returns_current_user(self):
        response = self._request("GET", "/api/v1", key=self.manager_key)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["user"]["id"], self.manager.id)
        self.assertIn("tasks", body["resources"])

    def test_x_api_key_header_is_accepted(self):
        response = self.opener.get(self.base_url() + "/api/v1", headers={"X-API-Key": self.manager_key}, timeout=30)
        self.assertEqual(response.status_code, 200)

    # ------------------------------------------------------------------
    # read
    # ------------------------------------------------------------------
    def test_list_is_paginated_and_searchable(self):
        response = self._request("GET", "/api/v1/partners?q=API%20Customer&limit=10&offset=20", key=self.manager_key)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["meta"], {"total": 25, "limit": 10, "offset": 20})
        self.assertEqual(len(body["data"]), 5)
        self.assertEqual(
            set(body["data"][0]),
            {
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
            },
        )

    def test_list_rejects_invalid_parameters(self):
        for query in ("limit=500", "limit=abc", "order=password%20asc", "order=name%20sideways"):
            response = self._request("GET", f"/api/v1/partners?{query}", key=self.manager_key)
            self.assertEqual(response.status_code, 400, query)

    def test_get_one_and_missing_record(self):
        partner = self.partners[0]
        response = self._request("GET", f"/api/v1/partners/{partner.id}", key=self.manager_key)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["name"], partner.name)

        response = self._request("GET", "/api/v1/partners/999999999", key=self.manager_key)
        self.assertEqual(response.status_code, 404)

    def test_unknown_resource(self):
        response = self._request("GET", "/api/v1/invoices", key=self.manager_key)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "unknown_resource")

    # ------------------------------------------------------------------
    # write
    # ------------------------------------------------------------------
    def test_create_and_update_task(self):
        response = self._request(
            "POST",
            "/api/v1/tasks",
            key=self.manager_key,
            body={"name": "Fix login", "project_id": self.project.id, "user_ids": [self.manager.id]},
        )
        self.assertEqual(response.status_code, 201, response.text)
        task_data = response.json()["data"]
        self.assertEqual(task_data["project_id"]["id"], self.project.id)
        self.assertEqual(task_data["user_ids"], [{"id": self.manager.id, "name": self.manager.name}])

        response = self._request(
            "PATCH",
            f"/api/v1/tasks/{task_data['id']}",
            key=self.manager_key,
            body={"stage_id": self.stage_done.id, "priority": "1"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        task = self.env["project.task"].browse(task_data["id"])
        self.assertEqual(task.stage_id, self.stage_done)
        self.assertEqual(task.priority, "1")

    def test_filter_tasks_by_project(self):
        other = self.env["project.project"].create({"name": "Other"})
        self.env["project.task"].create(
            [
                {"name": "A", "project_id": self.project.id},
                {"name": "B", "project_id": other.id},
            ]
        )
        response = self._request("GET", f"/api/v1/tasks?project_id={other.id}", key=self.manager_key)
        names = [task["name"] for task in response.json()["data"]]
        self.assertEqual(names, ["B"])

    def test_readonly_field_is_rejected(self):
        response = self._request("POST", "/api/v1/partners", key=self.manager_key, body={"name": "X", "create_uid": 1})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["details"]["invalid_fields"], ["create_uid"])

    def test_invalid_json_body(self):
        response = self.opener.post(
            self.base_url() + "/api/v1/partners",
            data="{oops",
            headers={"Authorization": f"Bearer {self.manager_key}", "Content-Type": "application/json"},
            timeout=30,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_json")

    def test_orm_validation_error_returns_422_and_rolls_back(self):
        response = self._request(
            "POST",
            "/api/v1/partners",
            key=self.manager_key,
            body={"name": "Child", "parent_id": self.partners[0].id, "is_company": False},
        )
        self.assertEqual(response.status_code, 201, response.text)
        child_id = response.json()["data"]["id"]
        # A partner cannot be its own parent -> ValidationError (recursion)
        response = self._request(
            "PATCH", f"/api/v1/partners/{self.partners[0].id}", key=self.manager_key, body={"parent_id": child_id}
        )
        self.assertEqual(response.status_code, 422)
        self.assertFalse(self.partners[0].parent_id)

    def test_delete_task(self):
        task = self.env["project.task"].create({"name": "To delete", "project_id": self.project.id})
        response = self._request("DELETE", f"/api/v1/tasks/{task.id}", key=self.manager_key)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(task.exists())

    # ------------------------------------------------------------------
    # access rights
    # ------------------------------------------------------------------
    def test_access_rights_of_key_owner_apply(self):
        """Requests run as the key owner: ACLs are enforced (no 'Contact Creation' right)."""
        response = self._request("POST", "/api/v1/partners", key=self.basic_key, body={"name": "Intruder"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "forbidden")
        self.assertFalse(self.env["res.partner"].search([("name", "=", "Intruder")]))

    def test_record_rules_of_key_owner_apply(self):
        """Tasks of a followers-only project are hidden from users who do not follow it."""
        private = self.env["project.project"].create({"name": "Private", "privacy_visibility": "followers"})
        secret = self.env["project.task"].create({"name": "Secret", "project_id": private.id})
        response = self._request("GET", "/api/v1/tasks", key=self.basic_key)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Secret", [task["name"] for task in response.json()["data"]])

        response = self._request("GET", f"/api/v1/tasks/{secret.id}", key=self.basic_key)
        self.assertEqual(response.status_code, 403)
