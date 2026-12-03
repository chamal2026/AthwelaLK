"""SCRUM-23 initial routes: services, checklist, departments, offices."""


def _ids(body, key="service_id"):
    return [item[key] for item in body["items"]]


def test_list_services_shape_and_filter(client, sample):
    dept_id = sample["department"].department_id
    r = client.get("/api/v1/services", params={"department_id": dept_id})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert [s["service_name"] for s in body["items"]] == ["ZZ Test Licence", "ZZ Test Passport"]
    first = body["items"][1]
    assert first["department"]["department_name"] == "ZZ Test Department"
    assert first["processing_days"] == 14


def test_search_services(client, sample):
    r = client.get("/api/v1/services", params={"q": "passport"})
    assert sample["service"].service_id in _ids(r.json())
    assert sample["other"].service_id not in _ids(r.json())


def test_search_treats_percent_as_text(client, sample):
    r = client.get("/api/v1/services", params={"q": "%"})
    assert r.json()["total"] == 0


def test_paging(client, sample):
    dept_id = sample["department"].department_id
    r = client.get("/api/v1/services", params={"department_id": dept_id, "limit": 1, "offset": 1})
    body = r.json()
    assert body["total"] == 2
    assert len(body["items"]) == 1


def test_sinhala_with_english_fallback(client, sample):
    dept_id = sample["department"].department_id
    items = client.get("/api/v1/services", params={"department_id": dept_id, "lang": "si"}).json()["items"]
    names = {i["service_id"]: i["service_name"] for i in items}
    assert names[sample["service"].service_id] == "ZZ පරීක්ෂණ ගමන් බලපත්‍රය"
    assert names[sample["other"].service_id] == "ZZ Test Licence"        # no Sinhala yet -> English


def test_bad_language_is_rejected(client):
    assert client.get("/api/v1/services", params={"lang": "fr"}).status_code == 422


def test_service_detail(client, sample):
    sid = sample["service"].service_id
    r = client.get(f"/api/v1/services/{sid}")
    assert r.status_code == 200
    body = r.json()
    assert body["scenarios"] == ["first_time", "renewal"]
    assert body["forms"][0]["form_name"] == "ZZ Application form"


def test_service_not_found(client):
    r = client.get("/api/v1/services/99999999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "service_not_found"


def test_checklist(client, sample):
    sid = sample["service"].service_id
    r = client.get(f"/api/v1/services/{sid}/checklist", params={"scenario": "first_time"})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    assert body["scenario"] == "first_time"
    assert body["items"][0]["title"] == "ZZ Birth certificate"
    assert body["items"][0]["is_mandatory"] is True
    assert body["items"][1]["is_mandatory"] is False


def test_checklist_in_sinhala(client, sample):
    sid = sample["service"].service_id
    r = client.get(f"/api/v1/services/{sid}/checklist", params={"scenario": "first_time", "lang": "si"})
    assert r.json()["items"][0]["title"] == "ZZ උප්පැන්න සහතිකය"
    assert r.json()["items"][1]["title"] == "ZZ Photograph"


def test_checklist_unknown_scenario(client, sample):
    sid = sample["service"].service_id
    r = client.get(f"/api/v1/services/{sid}/checklist", params={"scenario": "lost_or_damaged"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "scenario_not_found"


def test_checklist_unknown_service(client):
    r = client.get("/api/v1/services/99999999/checklist")
    assert r.json()["error"]["code"] == "service_not_found"


def test_checklist_bad_scenario_text(client, sample):
    sid = sample["service"].service_id
    r = client.get(f"/api/v1/services/{sid}/checklist", params={"scenario": "Bad Scenario!"})
    assert r.status_code == 422


def test_departments(client, sample):
    dept = sample["department"]
    r = client.get(f"/api/v1/departments/{dept.department_id}", params={"lang": "si"})
    assert r.status_code == 200
    assert r.json()["department_name"] == "ZZ පරීක්ෂණ දෙපාර්තමේන්තුව"
    listing = client.get("/api/v1/departments").json()
    assert dept.department_id in _ids(listing, "department_id")


def test_department_not_found(client):
    r = client.get("/api/v1/departments/99999999")
    assert r.json()["error"]["code"] == "department_not_found"


def test_offices_filters(client, sample):
    r = client.get("/api/v1/offices", params={"district": "zzdistrict"})
    assert r.json()["total"] == 2
    r = client.get("/api/v1/offices", params={"district": "ZZDistrict", "service_id": sample["service"].service_id})
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["office_name"] == "ZZ Test Office"


def test_office_map_link(client, sample):
    with_map = client.get(f"/api/v1/offices/{sample['office'].office_id}").json()
    assert with_map["maps_url"] == "https://www.google.com/maps?q=6.9271,79.8612"
    without = client.get(f"/api/v1/offices/{sample['no_map'].office_id}").json()
    assert without["maps_url"] is None


def test_office_not_found(client):
    r = client.get("/api/v1/offices/99999999")
    assert r.json()["error"]["code"] == "office_not_found"
