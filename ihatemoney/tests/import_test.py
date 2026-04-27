import copy
import csv
import json
from io import BytesIO, StringIO

import pytest

from ihatemoney.models import BillType
from ihatemoney.tests.common.ihatemoney_testcase import IhatemoneyTestCase
from ihatemoney.utils import list_of_dicts2csv, list_of_dicts2json


# Data exported with Ihatemoney 6.0
# Currencies are added manually in the tests, with several cases.
# DO NOT MODIFY, this is used to check backwards compatibility.
@pytest.fixture
def import_data_6_0(request: pytest.FixtureRequest):
    data = [
        {
            "date": "2017-01-01",
            "what": "refund",
            "amount": 13.33,
            "payer_name": "tata",
            "payer_weight": 1.0,
            "owers": ["jeanne"],
        },
        {
            "date": "2016-12-31",
            "what": "red wine",
            "amount": 200.0,
            "payer_name": "jeanne",
            "payer_weight": 1.0,
            "owers": ["zorglub", "tata"],
        },
        {
            "date": "2016-12-31",
            "what": "fromage a raclette",
            "amount": 10.0,
            "payer_name": "zorglub",
            "payer_weight": 2.0,
            "owers": ["zorglub", "jeanne", "tata", "pepe"],
        },
    ]
    request.cls.data = data
    yield data


# Data exported with Ihatemoney 7.0, which added bill_type.
# Currencies are added manually in the tests, with several cases.
# DO NOT MODIFY, this is used to check backwards compatibility.
@pytest.fixture
def import_data_7_0(request: pytest.FixtureRequest):
    data = [
        {
            "date": "2017-01-01",
            "what": "refund",
            "amount": 13.33,
            "payer_name": "tata",
            "payer_weight": 1.0,
            "bill_type": "Expense",
            "owers": ["jeanne"],
        },
        {
            "date": "2016-12-31",
            "what": "red wine",
            "bill_type": "Expense",
            "amount": 200.0,
            "payer_name": "jeanne",
            "payer_weight": 1.0,
            "owers": ["zorglub", "tata"],
        },
        {
            "date": "2016-12-31",
            "bill_type": "Expense",
            "what": "fromage a raclette",
            "amount": 10.0,
            "payer_name": "zorglub",
            "payer_weight": 2.0,
            "owers": ["zorglub", "jeanne", "tata", "pepe"],
        },
    ]
    request.cls.data = data
    yield data


class CommonTestCase(object):

    class Import(IhatemoneyTestCase):

        def populate_data_with_currencies(self, currencies):
            for d in range(len(self.data)):
                self.data[d]["currency"] = currencies[d]

        def test_import_currencies_in_empty_project_with_currency(self):
            # Import JSON with currencies in an empty project with a default currency

            self.post_project("raclette", default_currency="EUR")
            self.login("raclette")

            project = self.get_project("raclette")

            self.populate_data_with_currencies(["EUR", "CAD", "EUR"])
            self.import_project("raclette", self.generate_form_data(self.data))

            bills = project.get_pretty_bills()

            # Check if all bills have been added
            assert len(bills) == len(self.data)

            # Check if name of bills are ok
            b = [e["what"] for e in bills]
            b.sort()
            ref = [e["what"] for e in self.data]
            ref.sort()

            assert b == ref

            # Check if other informations in bill are ok
            for d in self.data:
                for b in bills:
                    if b["what"] == d["what"]:
                        assert b["payer_name"] == d["payer_name"]
                        assert b["amount"] == d["amount"]
                        assert b["currency"] == d["currency"]
                        assert b["payer_weight"] == d["payer_weight"]
                        assert b["date"] == d["date"]
                        assert b["bill_type"] == d.get("bill_type", BillType.default_value())
                        list_project = [ower for ower in b["owers"]]
                        list_project.sort()
                        list_json = [ower for ower in d["owers"]]
                        list_json.sort()
                        assert list_project == list_json

        def test_import_single_currency_in_empty_project_without_currency(self):
            # Import JSON with a single currency in an empty project with no
            # default currency. It should work by stripping the currency from
            # bills.

            self.post_project("raclette")
            self.login("raclette")

            project = self.get_project("raclette")

            self.populate_data_with_currencies(["EUR", "EUR", "EUR"])
            self.import_project("raclette", self.generate_form_data(self.data))

            bills = project.get_pretty_bills()

            # Check if all bills have been added
            assert len(bills) == len(self.data)

            # Check if name of bills are ok
            b = [e["what"] for e in bills]
            b.sort()
            ref = [e["what"] for e in self.data]
            ref.sort()

            assert b == ref

            # Check if other informations in bill are ok
            for d in self.data:
                for b in bills:
                    if b["what"] == d["what"]:
                        assert b["payer_name"] == d["payer_name"]
                        assert b["amount"] == d["amount"]
                        # Currency should have been stripped
                        assert b["currency"] == "XXX"
                        assert b["payer_weight"] == d["payer_weight"]
                        assert b["date"] == d["date"]
                        assert b["bill_type"] == d.get("bill_type", BillType.default_value())
                        list_project = [ower for ower in b["owers"]]
                        list_project.sort()
                        list_json = [ower for ower in d["owers"]]
                        list_json.sort()
                        assert list_project == list_json

        def test_import_multiple_currencies_in_empty_project_without_currency(self):
            # Import JSON with multiple currencies in an empty project with no
            # default currency. It should fail.

            self.post_project("raclette")
            self.login("raclette")

            project = self.get_project("raclette")

            self.populate_data_with_currencies(["EUR", "CAD", "EUR"])
            # Import should fail
            self.import_project("raclette", self.generate_form_data(self.data), 400)

            bills = project.get_pretty_bills()

            # Check that there are no bills
            assert len(bills) == 0

        def test_import_no_currency_in_empty_project_with_currency(self):
            # Import JSON without currencies (from ihatemoney < 5) in an empty
            # project with a default currency.

            self.post_project("raclette", default_currency="EUR")
            self.login("raclette")

            project = self.get_project("raclette")

            self.import_project("raclette", self.generate_form_data(self.data))

            bills = project.get_pretty_bills()

            # Check if all bills have been added
            assert len(bills) == len(self.data)

            # Check if name of bills are ok
            b = [e["what"] for e in bills]
            b.sort()
            ref = [e["what"] for e in self.data]
            ref.sort()

            assert b == ref

            # Check if other informations in bill are ok
            for d in self.data:
                for b in bills:
                    if b["what"] == d["what"]:
                        assert b["payer_name"] == d["payer_name"]
                        assert b["amount"] == d["amount"]
                        # All bills are converted to default project currency
                        assert b["currency"] == "EUR"
                        assert b["payer_weight"] == d["payer_weight"]
                        assert b["date"] == d["date"]
                        assert b["bill_type"] == d.get("bill_type", BillType.default_value())
                        list_project = [ower for ower in b["owers"]]
                        list_project.sort()
                        list_json = [ower for ower in d["owers"]]
                        list_json.sort()
                        assert list_project == list_json

        def test_import_no_currency_in_empty_project_without_currency(self):
            # Import JSON without currencies (from ihatemoney < 5) in an empty
            # project with no default currency.

            self.post_project("raclette")
            self.login("raclette")

            project = self.get_project("raclette")

            self.import_project("raclette", self.generate_form_data(self.data))

            bills = project.get_pretty_bills()

            # Check if all bills have been added
            assert len(bills) == len(self.data)

            # Check if name of bills are ok
            b = [e["what"] for e in bills]
            b.sort()
            ref = [e["what"] for e in self.data]
            ref.sort()

            assert b == ref

            # Check if other informations in bill are ok
            for d in self.data:
                for b in bills:
                    if b["what"] == d["what"]:
                        assert b["payer_name"] == d["payer_name"]
                        assert b["amount"] == d["amount"]
                        assert b["currency"] == "XXX"
                        assert b["payer_weight"] == d["payer_weight"]
                        assert b["date"] == d["date"]
                        assert b["bill_type"] == d.get("bill_type", BillType.default_value())
                        list_project = [ower for ower in b["owers"]]
                        list_project.sort()
                        list_json = [ower for ower in d["owers"]]
                        list_json.sort()
                        assert list_project == list_json

        def test_import_partial_project(self):
            # Import a JSON in a project with already existing data

            self.post_project("raclette")
            self.login("raclette")

            project = self.get_project("raclette")

            self.client.post(
                "/raclette/members/add", data={"name": "zorglub", "weight": 2}
            )
            self.client.post("/raclette/members/add", data={"name": "jeanne"})
            self.client.post("/raclette/members/add", data={"name": "tata"})
            self.client.post(
                "/raclette/add",
                data={
                    "date": "2016-12-31",
                    "what": "red wine",
                    "bill_type": "Expense",
                    "payer": 2,
                    "payed_for": [1, 3],
                    "amount": "200",
                },
            )

            self.populate_data_with_currencies(["XXX", "XXX", "XXX"])

            self.import_project("raclette", self.generate_form_data(self.data))

            bills = project.get_pretty_bills()

            # Check if all bills have been added
            assert len(bills) == len(self.data)

            # Check if name of bills are ok
            b = [e["what"] for e in bills]
            b.sort()
            ref = [e["what"] for e in self.data]
            ref.sort()

            assert b == ref

            # Check if other informations in bill are ok
            for d in self.data:
                for b in bills:
                    if b["what"] == d["what"]:
                        assert b["payer_name"] == d["payer_name"]
                        assert b["amount"] == d["amount"]
                        assert b["currency"] == d["currency"]
                        assert b["payer_weight"] == d["payer_weight"]
                        assert b["date"] == d["date"]
                        assert b["bill_type"] == d.get("bill_type", BillType.default_value())
                        list_project = [ower for ower in b["owers"]]
                        list_project.sort()
                        list_json = [ower for ower in d["owers"]]
                        list_json.sort()
                        assert list_project == list_json

        def test_import_wrong_data(self):
            self.post_project("raclette")
            self.login("raclette")
            data_wrong_keys = [
                {
                    "checked": False,
                    "dimensions": {"width": 5, "height": 10},
                    "id": 1,
                    "name": "A green door",
                    "price": 12.5,
                    "tags": ["home", "green"],
                }
            ]
            data_amount_missing = [
                {
                    "date": "2017-01-01",
                    "what": "refund",
                    "bill_type": "Reimbursement",
                    "payer_name": "tata",
                    "payer_weight": 1.0,
                    "owers": ["jeanne"],
                }
            ]
            for data in [data_wrong_keys, data_amount_missing]:
                # Import should fail
                self.import_project("raclette", self.generate_form_data(data), 400)


class TestExport(IhatemoneyTestCase):
    def test_export(self):
        # Export a simple project without currencies

        self.post_project("raclette")

        # add participants
        self.client.post("/raclette/members/add", data={"name": "zorglub", "weight": 2})
        self.client.post("/raclette/members/add", data={"name": "jeanne"})
        self.client.post("/raclette/members/add", data={"name": "tata"})
        self.client.post("/raclette/members/add", data={"name": "pépé"})

        # create bills
        self.client.post(
            "/raclette/add",
            data={
                "date": "2016-12-31",
                "bill_type": "Expense",
                "what": "à raclette",
                "payer": 1,
                "payed_for": [1, 2, 3, 4],
                "amount": "10.0",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2016-12-31",
                "bill_type": "Expense",
                "what": "red wine",
                "payer": 2,
                "payed_for": [1, 3],
                "amount": "200",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2017-01-01",
                "bill_type": "Reimbursement",
                "what": "refund",
                "payer": 3,
                "payed_for": [2],
                "amount": "13.33",
            },
        )

        # generate json export of bills
        resp = self.client.get("/raclette/export/bills.json")
        expected = [
            {
                "date": "2017-01-01",
                "bill_type": "Reimbursement",
                "what": "refund",
                "amount": 13.33,
                "currency": "XXX",
                "payer_name": "tata",
                "payer_weight": 1.0,
                "owers": ["jeanne"],
            },
            {
                "date": "2016-12-31",
                "bill_type": "Expense",
                "what": "red wine",
                "amount": 200.0,
                "currency": "XXX",
                "payer_name": "jeanne",
                "payer_weight": 1.0,
                "owers": ["tata", "zorglub"],
            },
            {
                "date": "2016-12-31",
                "bill_type": "Expense",
                "what": "\xe0 raclette",
                "amount": 10.0,
                "currency": "XXX",
                "payer_name": "zorglub",
                "payer_weight": 2.0,
                "owers": ["jeanne", "p\xe9p\xe9", "tata", "zorglub"],
            },
        ]
        assert json.loads(resp.data.decode("utf-8")) == expected

        # generate csv export of bills
        resp = self.client.get("/raclette/export/bills.csv")
        csv_content = StringIO(resp.data.decode("utf-8"))
        reader = csv.DictReader(csv_content)
        rows = list(reader)

        assert len(rows) == 3

        assert rows[0]["date"] == "2017-01-01"
        assert rows[0]["what"] == "refund"
        assert rows[0]["bill_type"] == "Reimbursement"
        assert float(rows[0]["amount"]) == 13.33
        assert rows[0]["currency"] == "XXX"
        assert rows[0]["payer_name"] == "tata"
        assert float(rows[0]["payer_weight"]) == 1.0
        assert rows[0]["owers"] == "jeanne"

        assert rows[1]["date"] == "2016-12-31"
        assert rows[1]["what"] == "red wine"
        assert rows[1]["bill_type"] == "Expense"
        assert float(rows[1]["amount"]) == 200.0
        assert rows[1]["currency"] == "XXX"
        assert rows[1]["payer_name"] == "jeanne"
        assert float(rows[1]["payer_weight"]) == 1.0
        assert sorted([o.strip() for o in rows[1]["owers"].split(",")]) == ["tata", "zorglub"]

        assert rows[2]["date"] == "2016-12-31"
        assert rows[2]["what"] == "à raclette"
        assert rows[2]["bill_type"] == "Expense"
        assert float(rows[2]["amount"]) == 10.0
        assert rows[2]["currency"] == "XXX"
        assert rows[2]["payer_name"] == "zorglub"
        assert float(rows[2]["payer_weight"]) == 2.0
        assert sorted([o.strip() for o in rows[2]["owers"].split(",")]) == ["jeanne", "pépé", "tata", "zorglub"]

        # generate json export of transactions
        resp = self.client.get("/raclette/export/transactions.json")
        expected = [
            {
                "amount": 2.00,
                "currency": "XXX",
                "receiver": "jeanne",
                "ower": "p\xe9p\xe9",
            },
            {"amount": 55.34, "currency": "XXX", "receiver": "jeanne", "ower": "tata"},
            {
                "amount": 127.33,
                "currency": "XXX",
                "receiver": "jeanne",
                "ower": "zorglub",
            },
        ]

        assert json.loads(resp.data.decode("utf-8")) == expected

        # generate csv export of transactions
        resp = self.client.get("/raclette/export/transactions.csv")
        csv_content = StringIO(resp.data.decode("utf-8"))
        reader = csv.DictReader(csv_content)
        rows = list(reader)

        assert len(rows) == 3

        assert float(rows[0]["amount"]) == 2.0
        assert rows[0]["currency"] == "XXX"
        assert rows[0]["receiver"] == "jeanne"
        assert rows[0]["ower"] == "pépé"

        assert float(rows[1]["amount"]) == 55.34
        assert rows[1]["currency"] == "XXX"
        assert rows[1]["receiver"] == "jeanne"
        assert rows[1]["ower"] == "tata"

        assert float(rows[2]["amount"]) == 127.33
        assert rows[2]["currency"] == "XXX"
        assert rows[2]["receiver"] == "jeanne"
        assert rows[2]["ower"] == "zorglub"

        # wrong export_format should return a 404
        resp = self.client.get("/raclette/export/transactions.wrong")
        assert resp.status_code == 404

    @pytest.mark.skip(reason="Currency conversion is broken")
    def test_export_with_currencies(self):
        self.post_project("raclette", default_currency="EUR")

        # add participants
        self.client.post("/raclette/members/add", data={"name": "zorglub", "weight": 2})
        self.client.post("/raclette/members/add", data={"name": "jeanne"})
        self.client.post("/raclette/members/add", data={"name": "tata"})
        self.client.post("/raclette/members/add", data={"name": "pépé"})

        # create bills
        self.client.post(
            "/raclette/add",
            data={
                "date": "2016-12-31",
                "what": "à raclette",
                "bill_type": "Expense",
                "payer": 1,
                "payed_for": [1, 2, 3, 4],
                "amount": "10.0",
                "original_currency": "EUR",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2016-12-31",
                "what": "poutine from Québec",
                "bill_type": "Expense",
                "payer": 2,
                "payed_for": [1, 3],
                "amount": "100",
                "original_currency": "CAD",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2017-01-01",
                "what": "refund",
                "bill_type": "Reimbursement",
                "payer": 3,
                "payed_for": [2],
                "amount": "13.33",
                "original_currency": "EUR",
            },
        )

        # generate json export of bills
        resp = self.client.get("/raclette/export/bills.json")
        expected = [
            {
                "date": "2017-01-01",
                "what": "refund",
                "bill_type": "Reimbursement",
                "amount": 13.33,
                "currency": "EUR",
                "payer_name": "tata",
                "payer_weight": 1.0,
                "owers": ["jeanne"],
            },
            {
                "date": "2016-12-31",
                "what": "poutine from Qu\xe9bec",
                "bill_type": "Expense",
                "amount": 100.0,
                "currency": "CAD",
                "payer_name": "jeanne",
                "payer_weight": 1.0,
                "owers": ["zorglub", "tata"],
            },
            {
                "date": "2016-12-31",
                "what": "fromage \xe0 raclette",
                "bill_type": "Expense",
                "amount": 10.0,
                "currency": "EUR",
                "payer_name": "zorglub",
                "payer_weight": 2.0,
                "owers": ["zorglub", "jeanne", "tata", "p\xe9p\xe9"],
            },
        ]
        assert json.loads(resp.data.decode("utf-8")) == expected

        # generate csv export of bills
        resp = self.client.get("/raclette/export/bills.csv")
        expected = [
            "date,what,bill_type,amount,currency,payer_name,payer_weight,owers",
            "2017-01-01,refund,Reimbursement,13.33,EUR,tata,1.0,jeanne",
            '2016-12-31,poutine from Québec,Expense,100.0,CAD,jeanne,1.0,"zorglub, tata"',
            '2016-12-31,à raclette,Expense,10.0,EUR,zorglub,2.0,"zorglub, jeanne, tata, pépé"',
        ]
        received_lines = resp.data.decode("utf-8").split("\n")

        for i, line in enumerate(expected):
            assert set(line.split(",")) == set(received_lines[i].strip("\r").split(","))

        # generate json export of transactions (in EUR!)
        resp = self.client.get("/raclette/export/transactions.json")
        expected = [
            {
                "amount": 2.00,
                "currency": "EUR",
                "receiver": "jeanne",
                "ower": "p\xe9p\xe9",
            },
            {"amount": 10.89, "currency": "EUR", "receiver": "jeanne", "ower": "tata"},
            {
                "amount": 38.45,
                "currency": "EUR",
                "receiver": "jeanne",
                "ower": "zorglub",
            },
        ]

        assert json.loads(resp.data.decode("utf-8")) == expected

        # generate csv export of transactions
        resp = self.client.get("/raclette/export/transactions.csv")

        expected = [
            "amount,currency,receiver,ower",
            "2.0,EUR,jeanne,pépé",
            "10.89,EUR,jeanne,tata",
            "38.45,EUR,jeanne,zorglub",
        ]
        received_lines = resp.data.decode("utf-8").split("\n")

        for i, line in enumerate(expected):
            assert set(line.split(",")) == set(received_lines[i].strip("\r").split(","))

        # Change project currency to CAD
        project = self.get_project("raclette")
        project.switch_currency("CAD")

        # generate json export of transactions (now in CAD!)
        resp = self.client.get("/raclette/export/transactions.json")
        expected = [
            {
                "amount": 3.00,
                "currency": "CAD",
                "receiver": "jeanne",
                "ower": "p\xe9p\xe9",
            },
            {"amount": 16.34, "currency": "CAD", "receiver": "jeanne", "ower": "tata"},
            {
                "amount": 57.67,
                "currency": "CAD",
                "receiver": "jeanne",
                "ower": "zorglub",
            },
        ]

        assert json.loads(resp.data.decode("utf-8")) == expected

        # generate csv export of transactions
        resp = self.client.get("/raclette/export/transactions.csv")

        expected = [
            "amount,currency,receiver,ower",
            "3.0,CAD,jeanne,pépé",
            "16.34,CAD,jeanne,tata",
            "57.67,CAD,jeanne,zorglub",
        ]
        received_lines = resp.data.decode("utf-8").split("\n")

        for i, line in enumerate(expected):
            assert set(line.split(",")) == set(received_lines[i].strip("\r").split(","))

    def test_export_escape_formulae(self):
        self.post_project("raclette", default_currency="EUR")

        # add participants
        self.client.post("/raclette/members/add", data={"name": "zorglub"})

        # create bills
        self.client.post(
            "/raclette/add",
            data={
                "date": "2016-12-31",
                "what": "=COS(36)",
                "bill_type": "Expense",
                "payer": 1,
                "payed_for": [1],
                "amount": "10.0",
                "original_currency": "EUR",
            },
        )

        # generate csv export of bills
        resp = self.client.get("/raclette/export/bills.csv")
        expected = [
            "date,what,bill_type,amount,currency,payer_name,payer_weight,owers",
            "2016-12-31,'=COS(36),Expense,10.0,EUR,zorglub,1.0,zorglub",
        ]
        received_lines = resp.data.decode("utf-8").split("\n")

        for i, line in enumerate(expected):
            assert set(line.split(",")) == set(received_lines[i].strip("\r").split(","))


@pytest.mark.usefixtures("import_data_6_0")
class TestImportJSON60(CommonTestCase.Import):
    def generate_form_data(self, data):
        return {"file": (list_of_dicts2json(data), "test.json")}


@pytest.mark.usefixtures("import_data_7_0")
class TestImportJSON70(CommonTestCase.Import):
    def generate_form_data(self, data):
        return {"file": (list_of_dicts2json(data), "test.json")}


@pytest.mark.usefixtures("import_data_6_0")
class TestImportCSV60(CommonTestCase.Import):
    def generate_form_data(self, data):
        formatted_data = copy.deepcopy(data)
        for d in formatted_data:
            d["owers"] = ", ".join([o for o in d.get("owers", [])])
        return {"file": (list_of_dicts2csv(formatted_data), "test.csv", "text/csv")}


@pytest.mark.usefixtures("import_data_7_0")
class TestImportCSV70(CommonTestCase.Import):
    def generate_form_data(self, data):
        formatted_data = copy.deepcopy(data)
        for d in formatted_data:
            d["owers"] = ", ".join([o for o in d.get("owers", [])])
        return {"file": (list_of_dicts2csv(formatted_data), "test.csv", "text/csv")}


class TestExportImportRoundTrip(IhatemoneyTestCase):
    def _create_project_with_bills(self, project_id, currency="XXX"):
        self.post_project(project_id, default_currency=currency)
        self.client.post(f"/{project_id}/members/add", data={"name": "alice", "weight": 1})
        self.client.post(f"/{project_id}/members/add", data={"name": "bob", "weight": 1})
        self.client.post(f"/{project_id}/members/add", data={"name": "charlie", "weight": 2})

        self.client.post(
            f"/{project_id}/add",
            data={
                "date": "2024-01-15",
                "bill_type": "Expense",
                "what": "Dinner",
                "payer": 1,
                "payed_for": [1, 2, 3],
                "amount": "120.50",
                "original_currency": currency,
            },
        )

        self.client.post(
            f"/{project_id}/add",
            data={
                "date": "2024-01-16",
                "bill_type": "Reimbursement",
                "what": "Money transfer",
                "payer": 2,
                "payed_for": [1],
                "amount": "50.25",
                "original_currency": currency,
            },
        )

        self.client.post(
            f"/{project_id}/add",
            data={
                "date": "2024-01-17",
                "bill_type": "Expense",
                "what": "Groceries",
                "payer": 3,
                "payed_for": [2, 3],
                "amount": "80.75",
                "original_currency": currency,
            },
        )
        return self.get_project(project_id)

    def _compare_bills(self, bills1, bills2):
        assert len(bills1) == len(bills2)
        bills1_sorted = sorted(bills1, key=lambda x: (x["date"], x["what"]))
        bills2_sorted = sorted(bills2, key=lambda x: (x["date"], x["what"]))
        for b1, b2 in zip(bills1_sorted, bills2_sorted):
            assert b1["what"] == b2["what"]
            assert b1["bill_type"] == b2["bill_type"]
            assert round(b1["amount"], 2) == round(b2["amount"], 2)
            assert b1["currency"] == b2["currency"]
            assert b1["date"] == b2["date"]
            assert b1["payer_name"] == b2["payer_name"]
            assert b1["payer_weight"] == b2["payer_weight"]
            assert sorted(b1["owers"]) == sorted(b2["owers"])

    def test_json_export_import_roundtrip(self):
        project_a = self._create_project_with_bills("project_a", currency="EUR")
        bills_a = project_a.get_pretty_bills(export_format="json")

        resp = self.client.get("/project_a/export/bills.json")
        exported_data = resp.data

        self.post_project("project_b", default_currency="EUR")
        self.login("project_b")

        self.client.post(
            "/project_b/import",
            data={"file": (BytesIO(exported_data), "bills.json")},
        )

        project_b = self.get_project("project_b")
        bills_b = project_b.get_pretty_bills(export_format="json")

        self._compare_bills(bills_a, bills_b)

    def test_csv_export_import_roundtrip(self):
        project_a = self._create_project_with_bills("project_a", currency="USD")
        bills_a = project_a.get_pretty_bills(export_format="json")

        resp = self.client.get("/project_a/export/bills.csv")
        exported_data = resp.data

        self.post_project("project_b", default_currency="USD")
        self.login("project_b")

        self.client.post(
            "/project_b/import",
            data={"file": (BytesIO(exported_data), "bills.csv", "text/csv")},
            content_type="multipart/form-data",
        )

        project_b = self.get_project("project_b")
        bills_b = project_b.get_pretty_bills(export_format="json")

        self._compare_bills(bills_a, bills_b)

    def test_multi_member_split_export_import(self):
        self.post_project("split_test", default_currency="EUR")
        self.client.post("/split_test/members/add", data={"name": "a", "weight": 1})
        self.client.post("/split_test/members/add", data={"name": "b", "weight": 1})
        self.client.post("/split_test/members/add", data={"name": "c", "weight": 1})
        self.client.post("/split_test/members/add", data={"name": "d", "weight": 1})

        self.client.post(
            "/split_test/add",
            data={
                "date": "2024-01-20",
                "bill_type": "Expense",
                "what": "Trip expenses",
                "payer": 1,
                "payed_for": [1, 2, 3, 4],
                "amount": "400.00",
                "original_currency": "EUR",
            },
        )

        project_a = self.get_project("split_test")
        bills_a = project_a.get_pretty_bills(export_format="json")
        assert sorted(bills_a[0]["owers"]) == ["a", "b", "c", "d"]

        resp = self.client.get("/split_test/export/bills.json")
        exported_data = resp.data

        self.post_project("split_test_b", default_currency="EUR")
        self.login("split_test_b")

        self.client.post(
            "/split_test_b/import",
            data={"file": (BytesIO(exported_data), "bills.json")},
        )

        project_b = self.get_project("split_test_b")
        bills_b = project_b.get_pretty_bills(export_format="json")

        assert sorted(bills_b[0]["owers"]) == ["a", "b", "c", "d"]
        self._compare_bills(bills_a, bills_b)

    def test_reimbursement_export_import(self):
        self.post_project("reimburse_test", default_currency="GBP")
        self.client.post("/reimburse_test/members/add", data={"name": "payer1", "weight": 1})
        self.client.post("/reimburse_test/members/add", data={"name": "receiver1", "weight": 1})
        self.client.post("/reimburse_test/members/add", data={"name": "receiver2", "weight": 1})

        self.client.post(
            "/reimburse_test/add",
            data={
                "date": "2024-02-01",
                "bill_type": "Reimbursement",
                "what": "Rent reimbursement",
                "payer": 1,
                "payed_for": [2, 3],
                "amount": "1000.00",
                "original_currency": "GBP",
            },
        )

        project_a = self.get_project("reimburse_test")
        bills_a = project_a.get_pretty_bills(export_format="json")
        assert bills_a[0]["bill_type"] == "Reimbursement"
        assert sorted(bills_a[0]["owers"]) == ["receiver1", "receiver2"]

        resp = self.client.get("/reimburse_test/export/bills.json")
        exported_data = resp.data

        self.post_project("reimburse_test_b", default_currency="GBP")
        self.login("reimburse_test_b")

        self.client.post(
            "/reimburse_test_b/import",
            data={"file": (BytesIO(exported_data), "bills.json")},
        )

        project_b = self.get_project("reimburse_test_b")
        bills_b = project_b.get_pretty_bills(export_format="json")

        assert bills_b[0]["bill_type"] == "Reimbursement"
        self._compare_bills(bills_a, bills_b)

    def test_amount_precision_export_import(self):
        self.post_project("precision_test", default_currency="EUR")
        self.client.post("/precision_test/members/add", data={"name": "test", "weight": 1})

        self.client.post(
            "/precision_test/add",
            data={
                "date": "2024-03-01",
                "bill_type": "Expense",
                "what": "Precision test",
                "payer": 1,
                "payed_for": [1],
                "amount": "123.456",
                "original_currency": "EUR",
            },
        )

        project_a = self.get_project("precision_test")
        bills_a = project_a.get_pretty_bills(export_format="json")

        assert round(bills_a[0]["amount"], 2) == 123.46

        resp = self.client.get("/precision_test/export/bills.json")
        exported_data = resp.data
        exported_json = json.loads(exported_data)

        assert round(exported_json[0]["amount"], 2) == 123.46

        self.post_project("precision_test_b", default_currency="EUR")
        self.login("precision_test_b")

        self.client.post(
            "/precision_test_b/import",
            data={"file": (BytesIO(exported_data), "bills.json")},
        )

        project_b = self.get_project("precision_test_b")
        bills_b = project_b.get_pretty_bills(export_format="json")

        assert round(bills_b[0]["amount"], 2) == 123.46
        self._compare_bills(bills_a, bills_b)
