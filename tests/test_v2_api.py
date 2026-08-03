def login(client, email, password):
    response = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def create_user(client, token, **overrides):
    payload = {
        "email": "user@test.local",
        "password": "UserPassword123!",
        "first_name": "Test",
        "last_name": "User",
        "role": "BRANCH_MANAGER",
        "branch_id": None,
    }
    payload.update(overrides)
    return client.post(
        "/v2/users",
        headers=auth(token),
        json=payload,
    )


def create_branch(client, token, code, name):
    response = client.post(
        "/v2/branches",
        headers=auth(token),
        json={
            "code": code,
            "name": name,
            "is_depot": False,
            "distance_band": "NEAR",
            "return_block_days": 7,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def setup_users_and_branches(client):
    owner = login(
        client,
        "owner@test.local",
        "OwnerPassword123!",
    )
    owner_token = owner["access_token"]
    branch = create_branch(
        client,
        owner_token,
        "SUCURSAL_A",
        "Sucursal A",
    )
    depot = next(
        item
        for item in client.get(
            "/v2/branches",
            headers=auth(owner_token),
        ).json()
        if item["is_depot"]
    )
    admin_response = create_user(
        client,
        owner_token,
        email="admin@test.local",
        role="COMPANY_ADMIN",
    )
    assert admin_response.status_code == 201, admin_response.text
    warehouse_response = create_user(
        client,
        owner_token,
        email="warehouse@test.local",
        role="WAREHOUSE",
    )
    assert warehouse_response.status_code == 201, warehouse_response.text
    manager_response = create_user(
        client,
        owner_token,
        email="manager@test.local",
        role="BRANCH_MANAGER",
        branch_id=branch["id"],
    )
    assert manager_response.status_code == 201, manager_response.text
    return {
        "owner": owner,
        "branch": branch,
        "depot": depot,
        "admin": admin_response.json(),
        "warehouse": warehouse_response.json(),
        "manager": manager_response.json(),
    }


def test_role_creation_and_protection_rules(client):
    setup = setup_users_and_branches(client)
    admin_session = login(
        client,
        "admin@test.local",
        "UserPassword123!",
    )
    admin_token = admin_session["access_token"]

    forbidden_admin = create_user(
        client,
        admin_token,
        email="admin2@test.local",
        role="COMPANY_ADMIN",
    )
    assert forbidden_admin.status_code == 403

    second_manager = create_user(
        client,
        admin_token,
        email="manager2@test.local",
        role="BRANCH_MANAGER",
        branch_id=setup["branch"]["id"],
    )
    assert second_manager.status_code == 201

    deactivate_admin = client.patch(
        f"/v2/users/{setup['admin']['id']}/active",
        headers=auth(admin_token),
        json={"active": False},
    )
    assert deactivate_admin.status_code == 403

    deactivate_warehouse = client.patch(
        f"/v2/users/{setup['warehouse']['id']}/active",
        headers=auth(admin_token),
        json={"active": False},
    )
    assert deactivate_warehouse.status_code == 200
    assert deactivate_warehouse.json()["active"] is False

    owner_id = setup["owner"]["user"]["id"]
    protected_owner = client.patch(
        f"/v2/users/{owner_id}/active",
        headers=auth(setup["owner"]["access_token"]),
        json={"active": False},
    )
    assert protected_owner.status_code == 403


def test_transfer_lifecycle_permissions_rejection_and_completion(client):
    setup = setup_users_and_branches(client)
    warehouse = login(
        client,
        "warehouse@test.local",
        "UserPassword123!",
    )
    manager = login(
        client,
        "manager@test.local",
        "UserPassword123!",
    )
    warehouse_headers = auth(warehouse["access_token"])
    manager_headers = auth(manager["access_token"])

    old_dashboard = client.get("/home", headers=manager_headers)
    assert old_dashboard.status_code == 403

    transfer = client.post(
        "/v2/transfers",
        headers=warehouse_headers,
        json={
            "origin_branch_id": setup["depot"]["id"],
            "destination_branch_id": setup["branch"]["id"],
            "sku": "SKU-1",
            "size": "42",
            "needed_quantity": 4,
            "requested_quantity": 4,
        },
    )
    assert transfer.status_code == 201, transfer.text
    transfer_data = transfer.json()

    branch_cannot_approve = client.post(
        f"/v2/transfers/{transfer_data['id']}/approve",
        headers=manager_headers,
        json={"version": transfer_data["version"]},
    )
    assert branch_cannot_approve.status_code == 403

    approved = client.post(
        f"/v2/transfers/{transfer_data['id']}/approve",
        headers=warehouse_headers,
        json={
            "version": transfer_data["version"],
            "quantity": 3,
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["fulfillment_status"] == "PARTIAL"

    rejected = client.post(
        f"/v2/transfers/{transfer_data['id']}/reject",
        headers=manager_headers,
        json={
            "version": approved.json()["version"],
            "reason": "La sucursal no tiene espacio para recibirlo",
        },
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["status"] == "REJECTED"

    second = client.post(
        "/v2/transfers",
        headers=warehouse_headers,
        json={
            "origin_branch_id": setup["depot"]["id"],
            "destination_branch_id": setup["branch"]["id"],
            "sku": "SKU-2",
            "size": "40",
            "needed_quantity": 4,
            "requested_quantity": 4,
        },
    ).json()
    second = client.post(
        f"/v2/transfers/{second['id']}/approve",
        headers=warehouse_headers,
        json={"version": second["version"]},
    ).json()
    second = client.post(
        f"/v2/transfers/{second['id']}/prepare",
        headers=warehouse_headers,
        json={"version": second["version"]},
    ).json()
    second = client.post(
        f"/v2/transfers/{second['id']}/dispatch",
        headers=warehouse_headers,
        json={"version": second["version"], "quantity": 4},
    ).json()
    completed = client.post(
        f"/v2/transfers/{second['id']}/receive",
        headers=manager_headers,
        json={
            "version": second["version"],
            "received_quantity": 4,
        },
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["received_quantity"] == 4
    assert completed.json()["fulfillment_status"] == "COMPLETE"
