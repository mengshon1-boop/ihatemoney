import os
import smtplib
import socket
from unittest.mock import MagicMock, patch

from sqlalchemy import orm
from werkzeug.security import check_password_hash
import pytest

from ihatemoney import models
from ihatemoney.currency_convertor import CurrencyConverter
from ihatemoney.manage import (
    delete_project,
    generate_config,
    get_project_count,
    password_hash,
)
from ihatemoney.utils import (
    eval_arithmetic_expression,
    get_owers_label,
)
from ihatemoney.run import load_configuration
from ihatemoney.tests.common.ihatemoney_testcase import BaseTestCase, IhatemoneyTestCase

# Unset configuration file env var if previously set
os.environ.pop("IHATEMONEY_SETTINGS_FILE_PATH", None)

__HERE__ = os.path.dirname(os.path.abspath(__file__))


class TestConfiguration(BaseTestCase):
    def test_default_configuration(self):
        """Test that default settings are loaded when no other configuration file is specified"""
        assert not self.app.config["DEBUG"]
        assert not self.app.config["SQLALCHEMY_TRACK_MODIFICATIONS"]
        assert self.app.config["MAIL_DEFAULT_SENDER"] == (
            "Budget manager <admin@example.com>"
        )
        assert self.app.config["ACTIVATE_DEMO_PROJECT"]
        assert self.app.config["ALLOW_PUBLIC_PROJECT_CREATION"]
        assert not self.app.config["ACTIVATE_ADMIN_DASHBOARD"]
        assert not self.app.config["ENABLE_CAPTCHA"]

    def test_env_var_configuration_file(self):
        """Test that settings are loaded from a configuration file specified
        with an environment variable."""
        os.environ["IHATEMONEY_SETTINGS_FILE_PATH"] = os.path.join(
            __HERE__, "ihatemoney_envvar.cfg"
        )
        load_configuration(self.app)
        assert self.app.config["SECRET_KEY"] == "lalatra"

        # Test that the specified configuration file is loaded
        # even if the default configuration file ihatemoney.cfg exists
        # in the current directory.
        os.environ["IHATEMONEY_SETTINGS_FILE_PATH"] = os.path.join(
            __HERE__, "ihatemoney_envvar.cfg"
        )
        self.app.config.root_path = __HERE__
        load_configuration(self.app)
        assert self.app.config["SECRET_KEY"] == "lalatra"

        os.environ.pop("IHATEMONEY_SETTINGS_FILE_PATH", None)

    def test_default_configuration_file(self):
        """Test that settings are loaded from a configuration file if one is found
        in the current directory."""
        self.app.config.root_path = __HERE__
        load_configuration(self.app)
        assert self.app.config["SECRET_KEY"] == "supersecret"


class TestServer(IhatemoneyTestCase):
    def test_homepage(self):
        # See https://github.com/spiral-project/ihatemoney/pull/358
        self.app.config["APPLICATION_ROOT"] = "/"
        req = self.client.get("/")
        self.assertStatus(200, req)

    def test_unprefixed(self):
        self.app.config["APPLICATION_ROOT"] = "/"
        req = self.client.get("/foo/")
        self.assertStatus(303, req)

    def test_prefixed(self):
        self.app.config["APPLICATION_ROOT"] = "/foo"
        req = self.client.get("/foo/")
        self.assertStatus(200, req)


class TestCommand(BaseTestCase):
    def test_generate_config(self):
        """Simply checks that all config file generation
        - raise no exception
        - produce something non-empty
        """
        runner = self.app.test_cli_runner()
        for config_file in generate_config.params[0].type.choices:
            result = runner.invoke(generate_config, config_file)
            assert len(result.output.strip()) != 0

    def test_generate_password_hash(self):
        runner = self.app.test_cli_runner()
        with patch("getpass.getpass", new=lambda prompt: "secret"):
            result = runner.invoke(password_hash)
            assert check_password_hash(result.output.strip(), "secret")

    def test_demo_project_deletion(self):
        self.create_project("demo")
        assert self.get_project("demo").name == "demo"

        runner = self.app.test_cli_runner()
        runner.invoke(delete_project, "demo")

        assert len(models.Project.query.all()) == 0


class TestModels(IhatemoneyTestCase):
    def test_weighted_bills(self):
        """Test the SQL request that fetch all bills and weights"""
        self.post_project("raclette")

        # add members
        self.client.post("/raclette/members/add", data={"name": "zorglub", "weight": 2})
        self.client.post("/raclette/members/add", data={"name": "jeanne"})
        self.client.post("/raclette/members/add", data={"name": "tata"})
        # Add a member with a balance=0 :
        self.client.post("/raclette/members/add", data={"name": "pépé"})

        # create bills
        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "fromage à raclette",
                "payer": 1,
                "payed_for": [1, 2, 3],
                "bill_type": "Expense",
                "amount": "10.0",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "red wine",
                "payer": 2,
                "payed_for": [1],
                "bill_type": "Expense",
                "amount": "20",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "delicatessen",
                "payer": 1,
                "payed_for": [1, 2],
                "bill_type": "Expense",
                "amount": "10",
            },
        )
        project = models.Project.query.get_by_name(name="raclette")
        for weight, bill in project.get_bill_weights().all():
            if bill.what == "red wine":
                pay_each_expected = 20 / 2
                assert bill.amount / weight == pay_each_expected
            if bill.what == "fromage à raclette":
                pay_each_expected = 10 / 4
                assert bill.amount / weight == pay_each_expected
            if bill.what == "delicatessen":
                pay_each_expected = 10 / 3
                assert bill.amount / weight == pay_each_expected

    def test_bill_pay_each(self):
        self.post_project("raclette")

        # add members
        self.client.post("/raclette/members/add", data={"name": "zorglub", "weight": 2})
        self.client.post("/raclette/members/add", data={"name": "jeanne"})
        self.client.post("/raclette/members/add", data={"name": "tata"})
        # Add a member with a balance=0 :
        self.client.post("/raclette/members/add", data={"name": "pépé"})

        # create bills
        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "fromage à raclette",
                "payer": 1,
                "payed_for": [1, 2, 3],
                "bill_type": "Expense",
                "amount": "10.0",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "red wine",
                "payer": 2,
                "payed_for": [1],
                "bill_type": "Expense",
                "amount": "20",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "delicatessen",
                "payer": 1,
                "payed_for": [1, 2],
                "bill_type": "Expense",
                "amount": "10",
            },
        )

        project = models.Project.query.get_by_name(name="raclette")
        zorglub = models.Person.query.get_by_name(name="zorglub", project=project)
        zorglub_bills = models.Bill.query.options(
            orm.subqueryload(models.Bill.owers)
        ).filter(models.Bill.owers.contains(zorglub))
        for bill in zorglub_bills.all():
            if bill.what == "red wine":
                pay_each_expected = 20 / 2
                assert bill.pay_each() == pay_each_expected
            if bill.what == "fromage à raclette":
                pay_each_expected = 10 / 4
                assert bill.pay_each() == pay_each_expected
            if bill.what == "delicatessen":
                pay_each_expected = 10 / 3
                assert bill.pay_each() == pay_each_expected

    def test_demo_project_count(self):
        """Test command the get-project-count"""
        self.post_project("raclette")

        # add members
        self.client.post("/raclette/members/add", data={"name": "zorglub", "weight": 2})
        self.client.post("/raclette/members/add", data={"name": "fred"})
        self.client.post("/raclette/members/add", data={"name": "tata"})
        self.client.post("/raclette/members/add", data={"name": "pépé"})

        # create bills
        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "fromage à raclette",
                "payer": 1,
                "payed_for": [1, 2, 3],
                "amount": "10.0",
            },
        )

        self.client.post(
            "/raclette/add",
            data={
                "date": "2011-08-10",
                "what": "red wine",
                "payer": 2,
                "payed_for": [1],
                "amount": "20",
            },
        )

        assert self.get_project("raclette").has_bills()

        # Now check the different parameters
        runner = self.app.test_cli_runner()
        result0 = runner.invoke(get_project_count)
        assert result0.output.strip() == "Number of projects: 1"

        # With more than 1 bill, without printing emails
        result1 = runner.invoke(get_project_count, "False 1")
        assert result1.output.strip() == "Number of projects: 1"

        # With more than 2 bill, without printing emails
        result2 = runner.invoke(get_project_count, "False 2")
        assert result2.output.strip() == "Number of projects: 0"

        # With more than 0 days old
        result3 = runner.invoke(get_project_count, "False 0 0")
        assert result3.output.strip() == "Number of projects: 0"

        result4 = runner.invoke(get_project_count, "False 0 20000")
        assert result4.output.strip() == "Number of projects: 1"

        # Print emails
        result5 = runner.invoke(get_project_count, "True")
        assert "raclette@notmyidea.org" in result5.output


class TestEmailFailure(IhatemoneyTestCase):
    def test_creation_email_failure_smtp(self):
        self.login("raclette")
        with patch.object(
            self.app.mail, "send", MagicMock(side_effect=smtplib.SMTPException)
        ):
            resp = self.post_project("raclette")
        # Check that an error message is displayed
        assert (
            "We tried to send you an reminder email, but there was an error"
            in resp.data.decode("utf-8")
        )
        # Check that we were redirected to the home page anyway
        assert (
            '<a href="/raclette/members/add">Add the first participant'
            in resp.data.decode("utf-8")
        )

    def test_creation_email_failure_socket(self):
        self.login("raclette")
        with patch.object(self.app.mail, "send", MagicMock(side_effect=socket.error)):
            resp = self.post_project("raclette")
        # Check that an error message is displayed
        assert (
            "We tried to send you an reminder email, but there was an error"
            in resp.data.decode("utf-8")
        )
        # Check that we were redirected to the home page anyway
        assert (
            '<a href="/raclette/members/add">Add the first participant'
            in resp.data.decode("utf-8")
        )

    def test_password_reset_email_failure(self):
        self.create_project("raclette")
        for exception in (smtplib.SMTPException, socket.error):
            with patch.object(self.app.mail, "send", MagicMock(side_effect=exception)):
                resp = self.client.post(
                    "/password-reminder", data={"id": "raclette"}, follow_redirects=True
                )
            # Check that an error message is displayed
            assert "there was an error while sending you an email" in resp.data.decode(
                "utf-8"
            )
            # Check that we were not redirected to the success page
            assert (
                "A link to reset your password has been sent to you"
                not in resp.data.decode("utf-8")
            )

    def test_invitation_email_failure(self):
        self.login("raclette")
        self.post_project("raclette")
        for exception in (smtplib.SMTPException, socket.error):
            with patch.object(self.app.mail, "send", MagicMock(side_effect=exception)):
                resp = self.client.post(
                    "/raclette/invite",
                    data={"emails": "toto@notmyidea.org"},
                    follow_redirects=True,
                )
            # Check that an error message is displayed
            assert (
                "there was an error while trying to send the invitation emails"
                in resp.data.decode("utf-8")
            )
            # Check that we are still on the same page (no redirection)
            assert "Invite people to join this project" in resp.data.decode("utf-8")


class TestDefaultHashMethod(IhatemoneyTestCase):
    PASSWORD_HASH_METHOD = None
    PASSWORD_HASH_SALT_LENGTH = None

    def test_project_creation(self):
        self.create_project("raclette")
        resp = self.login("raclette")
        assert (
            "<title>I Hate Money — Account manager - raclette</title>"
            in resp.data.decode("utf-8")
        )

    def test_project_creation_post(self):
        self.post_project("raclette")
        resp = self.login("raclette")
        assert (
            "<title>I Hate Money — Account manager - raclette</title>"
            in resp.data.decode("utf-8")
        )


class TestCaptcha(IhatemoneyTestCase):
    ENABLE_CAPTCHA = True

    def test_project_creation_with_captcha_case_insensitive(self):
        # Test that case doesn't matter
        # Patch the lazy_gettext as it is imported as '_' in forms for captcha value check
        with patch("ihatemoney.forms._", new=lambda x: "ÉÙÜẞ"), self.client as c:
            c.post(
                "/create",
                data={
                    "name": "raclette party",
                    "id": "raclette",
                    "password": "party",
                    "contact_email": "raclette@notmyidea.org",
                    "default_currency": "USD",
                    "captcha": "éùüß",
                },
            )
            assert len(models.Project.query.all()) == 1

    def test_project_creation_with_captcha(self):
        with self.client as c:
            c.post(
                "/create",
                data={
                    "name": "raclette party",
                    "id": "raclette",
                    "password": "party",
                    "contact_email": "raclette@notmyidea.org",
                    "default_currency": "USD",
                },
            )
            assert len(models.Project.query.all()) == 0

            c.post(
                "/create",
                data={
                    "name": "raclette party",
                    "id": "raclette",
                    "password": "party",
                    "contact_email": "raclette@notmyidea.org",
                    "default_currency": "USD",
                    "captcha": "nope",
                },
            )
            assert len(models.Project.query.all()) == 0

            c.post(
                "/create",
                data={
                    "name": "raclette party",
                    "id": "raclette",
                    "password": "party",
                    "contact_email": "raclette@notmyidea.org",
                    "default_currency": "USD",
                    "captcha": "euro",
                },
            )
            assert len(models.Project.query.all()) == 1

    def test_api_project_creation_does_not_need_captcha(self):
        self.client.get("/")
        resp = self.client.post(
            "/api/projects",
            data={
                "name": "raclette",
                "id": "raclette",
                "password": "raclette",
                "contact_email": "raclette@notmyidea.org",
            },
        )
        assert resp.status_code == 201
        assert len(models.Project.query.all()) == 1


class TestCurrencyConverter:
    converter = CurrencyConverter()
    mock_data = {
        "USD": 1,
        "EUR": 0.8,
        "CAD": 1.2,
        "PLN": 4,
        CurrencyConverter.no_currency: 1,
    }
    converter.get_rates = MagicMock(return_value=mock_data)

    def test_only_one_instance(self):
        one = id(CurrencyConverter())
        two = id(CurrencyConverter())
        assert one == two

    def test_get_currencies(self):
        currencies = self.converter.get_currencies()
        for currency in ["USD", "EUR", "CAD", "PLN", CurrencyConverter.no_currency]:
            assert currency in currencies

    def test_exchange_currency(self):
        result = self.converter.exchange_currency(100, "USD", "EUR")
        assert result == 80.0

    def test_failing_remote(self):
        rates = {}
        with patch("requests.Response.json", new=lambda _: {}):
            # we need a non-patched converter, but it seems that MagickMock
            # is mocking EVERY instance of the class method. Too bad.
            rates = CurrencyConverter.get_rates(self.converter)
        assert rates == {CurrencyConverter.no_currency: 1}


class TestUtils:
    def test_eval_arithmetic_expression(self):
        assert eval_arithmetic_expression("32.3") == 32.3
        assert eval_arithmetic_expression("-(3+2/4*5-2)") == -3.5
        with pytest.raises(ValueError):
            eval_arithmetic_expression("32.3/")
        with pytest.raises(ValueError):
            eval_arithmetic_expression("coucouc")

    def test_get_owers_label(self):
        assert get_owers_label(['A', 'B'], ['A', 'B']) == ('everyone', None)
        assert get_owers_label(['A', 'B'], ['A', 'B', 'C']) == ('list', ['A', 'B', 'C'])
        assert get_owers_label(['A', 'B'], ['C']) == ('list', ['C'])
        assert get_owers_label(['A', 'B', 'C'], ['A', 'B']) == ('list', ['A', 'B'])
        assert get_owers_label(['A', 'B', 'C', 'D'], ['A', 'B']) == ('list', ['A', 'B'])


class TestMemberDeactivation(IhatemoneyTestCase):
    def test_member_with_bills_is_deactivated_not_deleted(self):
        """Test that a member with bills is deactivated, not deleted."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "test bill",
                "payer": 1,
                "payed_for": [1, 2],
                "bill_type": "Expense",
                "amount": "10.0",
            },
        )

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        assert bob.activated is True

        self.client.post(f"/test_project/members/{bob.id}/delete")

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        assert bob.activated is False

        members_count = len(project.members)
        assert members_count == 2

    def test_member_without_bills_is_deleted(self):
        """Test that a member without bills is deleted."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        assert bob.activated is True
        assert len(project.members) == 2

        self.client.post(f"/test_project/members/{bob.id}/delete")

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        assert bob is None
        assert len(project.members) == 1

    def test_deactivated_member_not_in_add_bill_page_form(self):
        """Test that deactivated members do not appear in GET /add bill form."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Charlie", "weight": 1})

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "test bill",
                "payer": 1,
                "payed_for": [1, 2, 3],
                "bill_type": "Expense",
                "amount": "10.0",
            },
        )

        project = models.Project.query.get_by_name(name="test_project")
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)
        charlie_id = charlie.id
        self.client.post(f"/test_project/members/{charlie_id}/delete")

        resp = self.client.get("/test_project/add")
        content = resp.data.decode("utf-8")

        assert "Alice" in content
        assert "Bob" in content
        assert "Charlie" not in content

    def test_deactivated_member_not_in_homepage_bill_form(self):
        """Test that deactivated members do not appear in homepage bill form."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Charlie", "weight": 1})

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "test bill",
                "payer": 1,
                "payed_for": [1, 2, 3],
                "bill_type": "Expense",
                "amount": "10.0",
            },
        )

        project = models.Project.query.get_by_name(name="test_project")
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)
        charlie_id = charlie.id
        self.client.post(f"/test_project/members/{charlie_id}/delete")

        resp = self.client.get("/test_project/")
        content = resp.data.decode("utf-8")

        assert "Alice" in content
        assert "Bob" in content
        assert "Charlie" not in content

    def test_session_old_payer_not_bring_back_deactivated_member(self):
        """Test that session-stored old payer does not bring back deactivated member in homepage form."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Charlie", "weight": 1})

        project = models.Project.query.get_by_name(name="test_project")
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)
        charlie_id = charlie.id

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "bill with charlie as payer",
                "payer": charlie_id,
                "payed_for": [1, 2, 3],
                "bill_type": "Expense",
                "amount": "20.0",
            },
        )

        self.client.post(f"/test_project/members/{charlie_id}/delete")

        with self.client.session_transaction() as sess:
            sess["last_selected_payer_per_project"] = {"test_project": charlie_id}
            sess["last_selected_payed_for"] = {"test_project": [charlie_id, 1, 2]}

        resp = self.client.get("/test_project/")
        content = resp.data.decode("utf-8")

        assert "Alice" in content
        assert "Bob" in content
        assert "Charlie" not in content

        project = models.Project.query.get_by_name(name="test_project")
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)
        assert charlie.activated is False

    def test_session_old_payed_for_not_bring_back_deactivated_member(self):
        """Test that session-stored old payed_for does not bring back deactivated member in homepage form."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Charlie", "weight": 1})

        project = models.Project.query.get_by_name(name="test_project")
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)
        charlie_id = charlie.id
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        bob_id = bob.id
        alice = models.Person.query.get_by_name(name="Alice", project=project)
        alice_id = alice.id

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "bill with charlie in payed_for",
                "payer": alice_id,
                "payed_for": [alice_id, bob_id, charlie_id],
                "bill_type": "Expense",
                "amount": "30.0",
            },
        )

        self.client.post(f"/test_project/members/{charlie_id}/delete")

        with self.client.session_transaction() as sess:
            sess["last_selected_payed_for"] = {"test_project": [alice_id, bob_id, charlie_id]}

        resp = self.client.get("/test_project/")
        content = resp.data.decode("utf-8")

        assert "Alice" in content
        assert "Bob" in content
        assert "Charlie" not in content

    def test_deactivated_member_balance_included_in_calculations(self):
        """Test that deactivated member balances are included in calculations."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "lunch",
                "payer": 1,
                "payed_for": [1, 2],
                "bill_type": "Expense",
                "amount": "20.0",
            },
        )

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        self.client.post(f"/test_project/members/{bob.id}/delete")

        project = models.Project.query.get_by_name(name="test_project")
        balance = project.balance

        alice = models.Person.query.get_by_name(name="Alice", project=project)
        bob = models.Person.query.get_by_name(name="Bob", project=project)

        assert balance[alice.id] == 10.0
        assert balance[bob.id] == -10.0

        stats = project.members_stats
        stat_member_names = [s["member"].name for s in stats]
        assert "Alice" in stat_member_names
        assert "Bob" in stat_member_names

    def test_historical_bill_shows_correct_payer_and_owers_in_row(self):
        """Test that historical bill shows correct payer and owers in specific bill row."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Charlie", "weight": 1})

        project = models.Project.query.get_by_name(name="test_project")
        alice = models.Person.query.get_by_name(name="Alice", project=project)
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "dinner paid by Bob",
                "payer": bob.id,
                "payed_for": [alice.id, bob.id, charlie.id],
                "bill_type": "Expense",
                "amount": "30.0",
            },
        )

        self.client.post(f"/test_project/members/{charlie.id}/delete")

        resp = self.client.get("/test_project/")
        content = resp.data.decode("utf-8")

        project = models.Project.query.get_by_name(name="test_project")
        bill = project.get_bills().first()
        assert bill.what == "dinner paid by Bob"
        assert bill.payer.name == "Bob"
        ower_names = [o.name for o in bill.owers]
        assert "Alice" in ower_names
        assert "Bob" in ower_names
        assert "Charlie" in ower_names

        lines = content.split("\n")
        bill_row_found = False
        for i, line in enumerate(lines):
            if "dinner paid by Bob" in line:
                bill_row_found = True
                context_start = max(0, i - 5)
                context_end = min(len(lines), i + 10)
                context_lines = lines[context_start:context_end]
                context = "\n".join(context_lines)

                assert "Bob" in context
                assert "Alice" in context
                assert "Charlie" in context

                assert "<td>Bob</td>" in context or ">Bob<" in context or "Bob" in context

        assert bill_row_found, "Bill row 'dinner paid by Bob' not found in response"

    def test_deactivated_member_owers_shown_as_list_not_everyone(self):
        """Test that bills with deactivated member owers show as list, not 'Everyone'."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Charlie", "weight": 1})

        project = models.Project.query.get_by_name(name="test_project")
        alice = models.Person.query.get_by_name(name="Alice", project=project)
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        charlie = models.Person.query.get_by_name(name="Charlie", project=project)

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "shared expense",
                "payer": alice.id,
                "payed_for": [alice.id, bob.id, charlie.id],
                "bill_type": "Expense",
                "amount": "30.0",
            },
        )

        self.client.post(f"/test_project/members/{charlie.id}/delete")

        resp = self.client.get("/test_project/")
        content = resp.data.decode("utf-8")

        everyone_text = "Everyone"
        if everyone_text in content:
            assert "Charlie" in content, "If 'Everyone' is shown, Charlie should be visible but he is deactivated"

        bill = project.get_bills().first()
        active_members = project.active_members
        from ihatemoney.utils import get_owers_label

        label = get_owers_label(active_members, bill.owers)
        assert label[0] == "list"
        assert charlie in label[1]

    def test_reactivate_deactivated_member(self):
        """Test that a deactivated member can be reactivated."""
        self.post_project("test_project")

        self.client.post("/test_project/members/add", data={"name": "Alice", "weight": 1})
        self.client.post("/test_project/members/add", data={"name": "Bob", "weight": 1})

        self.client.post(
            "/test_project/add",
            data={
                "date": "2024-01-10",
                "what": "test bill",
                "payer": 1,
                "payed_for": [1, 2],
                "bill_type": "Expense",
                "amount": "10.0",
            },
        )

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        self.client.post(f"/test_project/members/{bob.id}/delete")

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        assert bob.activated is False

        self.client.post(f"/test_project/members/{bob.id}/reactivate")

        project = models.Project.query.get_by_name(name="test_project")
        bob = models.Person.query.get_by_name(name="Bob", project=project)
        assert bob.activated is True

        resp = self.client.get("/test_project/add")
        content = resp.data.decode("utf-8")
        assert "Bob" in content
