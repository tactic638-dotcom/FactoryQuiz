import os
import secrets
from uuid import uuid4

import httpx

base = os.environ.get("PIPELINE_BACKEND_URL", "http://127.0.0.1:8000")
tag = uuid4().hex[:12]
created: list[str] = []
with httpx.Client(base_url=base, timeout=10) as client:
    admin = client.post("/auth/login", json={
        "username": os.environ["PIPELINE_ADMIN_USER"], "password": os.environ["PIPELINE_ADMIN_PASSWORD"],
    })
    admin.raise_for_status()
    headers = {"Authorization": f"Bearer {admin.json()['access_token']}"}

    def call(method, path, status, body=None):
        response = client.request(method, path, headers=headers, json=body)
        assert response.status_code == status, (method, path, response.status_code, response.text)
        if response.content:
            return response.json()

    def crud(resource, body, field, changed):
        row = call("POST", "/" + resource, 201, body)
        path = "/" + resource + "/" + row["id"]
        created.append(path)
        assert call("GET", path, 200) == row
        assert any(record["id"] == row["id"] for record in call("GET", "/" + resource, 200))
        assert call("PUT", path, 200, {**body, field:changed})[field] == changed
        return row["id"]

    try:
        account = {"username":"integration_" + tag,"password":secrets.token_urlsafe(24)}
        registration = client.post("/auth/register",json=account)
        assert registration.status_code==201
        created.append("/users/" + registration.json()["id"])
        assert client.post("/auth/register",json=account).status_code==409
        member = client.post("/auth/login",json=account).json()
        member_headers={"Authorization":"Bearer " + member["access_token"]}
        assert client.get("/quizzes",headers=member_headers).status_code==200

        quiz=crud("quizzes",{"title":"Test " + tag},"title","Edited " + tag)
        poll=crud("polls",{"title":"Test " + tag},"title","Edited " + tag)
        question=crud("questions",{"quiz_id":quiz,"text":"Question"},"text","Edited")
        poll_question=crud("poll-questions",{"poll_id":poll,"text":"Question"},"text","Edited")
        perm=crud("permissions",{"code":"testing.read." + tag},"code","testing.write." + tag)
        role=crud("roles",{"name":"testing_" + tag,"permission_ids":[perm]},"name","testing_edit_" + tag)
        user=crud("users",{"username":"fixture_" + tag,"role_ids":[role]},"username","fixture_edit_" + tag)
        assert call("GET",f"/users/{user}/effective-permissions",200)==[perm]
        assert call("GET",f"/quizzes/{quiz}/questions",200)[0]["id"]==question
        assert call("GET",f"/polls/{poll}/questions",200)[0]["id"]==poll_question
    finally:
        for path in reversed(created):
            call("DELETE",path,204)
            call("GET",path,404)
    print("Registration, duplicate account, delegated permissions, CRUD, and child queries passed")
