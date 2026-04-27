import pytest

from ihatemoney.tests.common.ihatemoney_testcase import IhatemoneyTestCase
from ihatemoney.utils import list_of_dicts2csv


class TestSimpleCSVImport(IhatemoneyTestCase):

    def create_members(self, project_name, members):
        """Create members for a project"""
        for name in members:
            self.client.post(f"/{project_name}/members/add", data={"name": name})

    def generate_simple_csv_data(self, rows):
        """Generate CSV data with simplified format"""
        return list_of_dicts2csv(rows)

    def import_project(self, project_id, data, expect_success=True, follow_redirects=False):
        """Import bills and check the result.

        Args:
            project_id: Project ID
            data: Form data containing the file
            expect_success: Whether to expect the import to succeed completely
            follow_redirects: Whether to follow redirects (to check flash messages)
        """
        resp = self.client.post(
            f"/{project_id}/import",
            data=data,
            follow_redirects=follow_redirects,
        )
        if not follow_redirects:
            if expect_success:
                assert resp.status_code in [302, 303]
                assert "/edit" not in resp.headers.get("Location", "")
            else:
                assert resp.status_code in [302, 303]
                assert "/edit" in resp.headers.get("Location", "") or "error" in resp.headers.get("Location", "").lower()
        return resp

    def test_import_simple_csv_success(self):
        """Test successful import of multiple bills via simplified CSV"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob", "Charlie"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.50",
                "what": "Groceries",
                "owers": "Alice, Bob, Charlie",
            },
            {
                "date": "2024-01-16",
                "payer": "Bob",
                "amount": "50.25",
                "what": "Gas",
                "owers": "Bob, Charlie",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 2

        what_list = sorted([b["what"] for b in bills])
        assert what_list == ["Gas", "Groceries"]

        groceries_bill = [b for b in bills if b["what"] == "Groceries"][0]
        assert groceries_bill["payer_name"] == "Alice"
        assert groceries_bill["amount"] == 100.50
        assert len(groceries_bill["owers"]) == 3

    def test_import_simple_csv_with_external_id(self):
        """Test import with external_id for deduplication"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "First bill",
                "owers": "Alice, Bob",
                "external_id": "ext_001",
            },
            {
                "date": "2024-01-16",
                "payer": "Bob",
                "amount": "50.00",
                "what": "Second bill",
                "owers": "Alice, Bob",
                "external_id": "ext_002",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 2

        for bill in bills:
            if bill["what"] == "First bill":
                assert bill.get("external_id") == "ext_001"
            else:
                assert bill.get("external_id") == "ext_002"

    def test_import_simple_csv_duplicate_external_id_in_db(self):
        """Test that bills with external_id already in DB are skipped"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows_1 = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Original bill",
                "owers": "Alice, Bob",
                "external_id": "ext_001",
            },
        ]

        csv_data_1 = self.generate_simple_csv_data(csv_rows_1)
        self.import_project("testimport", {"file": (csv_data_1, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 1

        csv_rows_2 = [
            {
                "date": "2024-01-16",
                "payer": "Alice",
                "amount": "999.00",
                "what": "Duplicate external_id",
                "owers": "Alice",
                "external_id": "ext_001",
            },
            {
                "date": "2024-01-17",
                "payer": "Bob",
                "amount": "50.00",
                "what": "New bill",
                "owers": "Alice, Bob",
                "external_id": "ext_002",
            },
        ]

        csv_data_2 = self.generate_simple_csv_data(csv_rows_2)
        self.import_project("testimport", {"file": (csv_data_2, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 2

        what_list = sorted([b["what"] for b in bills])
        assert what_list == ["New bill", "Original bill"]

    def test_import_simple_csv_duplicate_external_id_in_csv(self):
        """Test that bills with duplicate external_id within the same CSV are skipped"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "First occurrence",
                "owers": "Alice, Bob",
                "external_id": "ext_001",
            },
            {
                "date": "2024-01-16",
                "payer": "Bob",
                "amount": "200.00",
                "what": "Second occurrence (duplicate)",
                "owers": "Bob",
                "external_id": "ext_001",
            },
            {
                "date": "2024-01-17",
                "payer": "Alice",
                "amount": "50.00",
                "what": "Different id",
                "owers": "Alice, Bob",
                "external_id": "ext_002",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 2

        what_list = sorted([b["what"] for b in bills])
        assert what_list == ["Different id", "First occurrence"]

    def test_import_simple_csv_payer_not_found(self):
        """Test import fails when payer doesn't exist in project members"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "NotAMember",
                "amount": "100.00",
                "what": "Should fail",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_simple_csv_owers_not_found(self):
        """Test import fails when owers contain non-existent members"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Should fail",
                "owers": "Alice, NotAMember, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_simple_csv_invalid_date_format(self):
        """Test import fails with invalid date format"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "not-a-date",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Should fail",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_simple_csv_invalid_amount(self):
        """Test import fails with invalid amount"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "not-a-number",
                "what": "Should fail",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_simple_csv_negative_amount(self):
        """Test import fails with negative amount"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "-50.00",
                "what": "Should fail",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_simple_csv_partial_success(self):
        """Test partial success: some bills fail, others succeed"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob", "Charlie"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Valid bill 1",
                "owers": "Alice, Bob",
            },
            {
                "date": "not-a-date",
                "payer": "Bob",
                "amount": "50.00",
                "what": "Invalid date",
                "owers": "Bob, Charlie",
            },
            {
                "date": "2024-01-16",
                "payer": "Charlie",
                "amount": "75.00",
                "what": "Valid bill 2",
                "owers": "Alice, Bob, Charlie",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 2

        what_list = sorted([b["what"] for b in bills])
        assert what_list == ["Valid bill 1", "Valid bill 2"]

    def test_import_simple_csv_comma_decimal(self):
        """Test that amounts with comma as decimal separator work"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "123,45",
                "what": "Comma decimal",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")})

        bills = project.get_pretty_bills()
        assert len(bills) == 1
        assert bills[0]["amount"] == 123.45

    def test_import_simple_csv_empty_what(self):
        """Test import fails when 'what' is empty"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_simple_csv_empty_owers(self):
        """Test import fails when 'owers' is empty"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        project = self.get_project("testimport")

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Test",
                "owers": "",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        self.import_project("testimport", {"file": (csv_data, "bills.csv")}, expect_success=False)

        bills = project.get_pretty_bills()
        assert len(bills) == 0

    def test_import_flash_messages_contains_row_numbers(self):
        """Test that flash messages contain row numbers for errors"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        csv_rows = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Valid bill",
                "owers": "Alice, Bob",
            },
            {
                "date": "invalid-date",
                "payer": "Bob",
                "amount": "50.00",
                "what": "Invalid date",
                "owers": "Alice, Bob",
            },
            {
                "date": "2024-01-17",
                "payer": "NonExistent",
                "amount": "75.00",
                "what": "Invalid payer",
                "owers": "Alice, Bob",
            },
        ]

        csv_data = self.generate_simple_csv_data(csv_rows)
        resp = self.import_project(
            "testimport",
            {"file": (csv_data, "bills.csv")},
            follow_redirects=True
        )

        resp_content = resp.data.decode("utf-8")

        assert "Row 3" in resp_content
        assert "Row 4" in resp_content

        assert "invalid date format" in resp_content.lower()
        assert "payer" in resp_content.lower()
        assert "Nonexistent" in resp_content or "not found" in resp_content.lower()

    def test_import_flash_messages_distinguish_duplicate_types(self):
        """Test that flash messages distinguish between DB duplicate and CSV duplicate"""
        self.post_project("testimport", default_currency="EUR")
        self.login("testimport")
        self.create_members("testimport", ["Alice", "Bob"])

        csv_rows_1 = [
            {
                "date": "2024-01-15",
                "payer": "Alice",
                "amount": "100.00",
                "what": "Original bill",
                "owers": "Alice, Bob",
                "external_id": "ext_db_001",
            },
        ]

        csv_data_1 = self.generate_simple_csv_data(csv_rows_1)
        self.import_project("testimport", {"file": (csv_data_1, "bills.csv")})

        csv_rows_2 = [
            {
                "date": "2024-01-16",
                "payer": "Alice",
                "amount": "100.00",
                "what": "New bill 1",
                "owers": "Alice, Bob",
                "external_id": "ext_csv_001",
            },
            {
                "date": "2024-01-17",
                "payer": "Alice",
                "amount": "200.00",
                "what": "DB duplicate",
                "owers": "Alice, Bob",
                "external_id": "ext_db_001",
            },
            {
                "date": "2024-01-18",
                "payer": "Alice",
                "amount": "300.00",
                "what": "CSV duplicate",
                "owers": "Alice, Bob",
                "external_id": "ext_csv_001",
            },
        ]

        csv_data_2 = self.generate_simple_csv_data(csv_rows_2)
        resp = self.import_project(
            "testimport",
            {"file": (csv_data_2, "bills.csv")},
            follow_redirects=True
        )

        resp_content = resp.data.decode("utf-8")

        assert "already exists in project" in resp_content
        assert "in this CSV" in resp_content

        assert "ext_db_001" in resp_content
        assert "ext_csv_001" in resp_content
