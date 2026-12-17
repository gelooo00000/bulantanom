"""
Tests for the LGU Detailed Reports API.

The point of most of these is that the numbers are real: a report is built by
querying MySQL, so each test writes known rows and then asserts the report
says exactly that. A report that quietly returned a plausible constant would
pass a smoke test and fail these.
"""

from datetime import timedelta

from decimal import Decimal

from django.db import connection
from django.test import SimpleTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import AccountStatus, User, UserRole

CATALOG_URL = "/api/lgu/reports/"
PW = "TestPass!2345"


def _summary_url(slug="risk-assessment", **params):
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"/api/lgu/reports/{slug}/" + (f"?{query}" if query else "")


class LguReportsTestBase(APITestCase):
    @classmethod
    def setUpTestData(cls):
        from plants.models import Assessment, Crop, Plant, RiskAssessment

        cls.officer = User.objects.create_user(
            email="officer@layuan.gov.ph",
            password=PW,
            first_name="Ofelia",
            last_name="Reyes",
            role=UserRole.LGU_OFFICER,
            account_status=AccountStatus.APPROVED,
        )
        cls.farmer = User.objects.create_user(
            email="farmer@example.com",
            password=PW,
            first_name="Juan",
            last_name="Dela Cruz",
            role=UserRole.FARMER,
            account_status=AccountStatus.APPROVED,
        )
        # Deliberately not approved: nothing belonging to this Farmer may
        # appear in any report.
        cls.pending_farmer = User.objects.create_user(
            email="pending@example.com",
            password=PW,
            first_name="Pending",
            last_name="Person",
            role=UserRole.FARMER,
            account_status=AccountStatus.PENDING,
        )

        cls.crop = Crop.objects.create(
            id="report-tomato",
            name="Report Tomato",
            category="vegetable",
            emoji="T",
            growing_duration_days=90,
            harvest_window_days=14,
        )

        today = timezone.localdate()
        cls.plant = Plant.objects.create(
            farmer=cls.farmer,
            crop=cls.crop,
            label="Plot A",
            planting_date=today - timedelta(days=30),
            expected_harvest_start=today + timedelta(days=60),
            expected_harvest_end=today + timedelta(days=74),
        )
        cls.hidden_plant = Plant.objects.create(
            farmer=cls.pending_farmer,
            crop=cls.crop,
            label="Hidden",
            planting_date=today - timedelta(days=10),
            expected_harvest_start=today + timedelta(days=80),
            expected_harvest_end=today + timedelta(days=94),
        )

        cls.assessment = Assessment.objects.create(
            plant=cls.plant,
            assessment_date=today,
            plant_age_days=30,
            growth_condition="on_track",
            health_condition="healthy",
            leaf_condition="normal",
            watering_frequency="daily",
            notes="Looking strong this week.",
        )
        RiskAssessment.objects.create(
            assessment=cls.assessment,
            risk_level="HIGH",
            status="completed",
            summary="Leaf spotting consistent with early blight.",
            risk_factors=[{"factor": "Leaf spotting", "severity": "high", "explanation": "x"}],
            recommended_actions=["Remove affected leaves"],
        )

    def auth(self, user=None):
        token = self.client.post(
            "/api/auth/lgu/login/",
            {"email": (user or self.officer).email, "password": PW},
            format="json",
        ).data["access"]
        return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


class ReportPermissionTests(LguReportsTestBase):
    def test_anonymous_cannot_list_reports(self):
        self.assertEqual(
            self.client.get(CATALOG_URL).status_code, status.HTTP_401_UNAUTHORIZED
        )

    def test_anonymous_cannot_read_a_report(self):
        self.assertEqual(
            self.client.get(_summary_url()).status_code, status.HTTP_401_UNAUTHORIZED
        )

    def test_anonymous_cannot_download_a_pdf(self):
        response = self.client.get("/api/lgu/reports/risk-assessment/pdf/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_farmer_is_rejected(self):
        """RBAC is enforced server-side, not by the frontend route guard."""
        token = self.client.post(
            "/api/auth/farmer/login/",
            {"email": self.farmer.email, "password": PW},
            format="json",
        ).data["access"]
        auth = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        for url in (CATALOG_URL, _summary_url(), "/api/lgu/reports/risk-assessment/pdf/"):
            self.assertEqual(
                self.client.get(url, **auth).status_code,
                status.HTTP_403_FORBIDDEN,
                msg=url,
            )

    def test_suspended_officer_is_rejected(self):
        auth = self.auth()
        self.officer.account_status = AccountStatus.SUSPENDED
        self.officer.save(update_fields=["account_status"])
        self.assertEqual(
            self.client.get(CATALOG_URL, **auth).status_code, status.HTTP_403_FORBIDDEN
        )

    def test_officer_can_list_reports(self):
        response = self.client.get(CATALOG_URL, **self.auth())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        slugs = {r["slug"] for r in response.data["reports"]}
        self.assertIn("risk-assessment", slugs)
        self.assertIn("harvest-outcomes", slugs)
        self.assertIn("farmer-registration", slugs)
        self.assertEqual(len(slugs), 3)
        periods = [p["label"] for p in response.data["filters"]["periods"]]
        self.assertEqual(periods, ["This Week", "This Month", "This Year", "All Time"])
        supports = {r["slug"]: r["supports"] for r in response.data["reports"]}
        self.assertEqual(supports["risk-assessment"], ["period", "farmer"])
        self.assertEqual(supports["harvest-outcomes"], ["period", "farmer"])
        self.assertEqual(supports["farmer-registration"], ["period"])
        # Removed at the owner's request.
        for gone in ("agricultural-summary", "harvest", "crop-recommendation", "plant-crop", "farm-monitoring"):
            self.assertNotIn(gone, slugs)
        self.assertNotIn("soil-assessment", slugs)


class ReportDataAccuracyTests(LguReportsTestBase):
    def _stats(self, slug, **params):
        response = self.client.get(_summary_url(slug, **params), **self.auth())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return {s["label"]: s["value"] for s in response.data["stats"]}, response.data

    def test_report_excludes_non_approved_farmers(self):
        _, data = self._stats("risk-assessment", period="all_time")
        farmers = {row["farmer"] for row in data["tables"][0]["rows"]}
        self.assertIn("Juan Dela Cruz", farmers)
        self.assertNotIn("Pending Person", farmers)

    def test_risk_rows_carry_real_ai_text(self):
        _, data = self._stats("risk-assessment", period="all_time")
        row = data["tables"][0]["rows"][0]
        self.assertEqual(row["level"], "High")
        self.assertEqual(row["summary"], "Leaf spotting consistent with early blight.")
        self.assertEqual(row["reason"], "Leaf spotting")

    def test_missing_ai_result_is_reported_not_invented(self):
        from plants.models import Assessment

        Assessment.objects.create(
            plant=self.plant,
            assessment_date=timezone.localdate() - timedelta(days=7),
            plant_age_days=23,
            growth_condition="on_track",
            health_condition="healthy",
            leaf_condition="normal",
            watering_frequency="daily",
        )
        _, data = self._stats("risk-assessment", period="all_time")
        rows = {r["date"]: r for r in data["tables"][0]["rows"]}
        unanalysed = rows[(timezone.localdate() - timedelta(days=7)).isoformat()]
        self.assertEqual(unanalysed["level"], "No reading")
        self.assertEqual(unanalysed["summary"], "AI recommendation not available")

    def test_missing_evidence_is_reported_not_invented(self):
        _, data = self._stats("risk-assessment", period="all_time")
        self.assertEqual(data["tables"][0]["rows"][0]["evidence"], "No evidence submitted")

    def test_empty_report_state(self):
        """A period with no rows returns zeroes and an empty table, not an error."""
        stats, data = self._stats(
            "risk-assessment", period="custom", date_from="2000-01-01", date_to="2000-01-31"
        )
        self.assertEqual(stats["Assessments"], 0)
        self.assertEqual(data["tables"][0]["rows"], [])


class ReportFilterTests(LguReportsTestBase):
    def _rows(self, slug, **params):
        response = self.client.get(_summary_url(slug, **params), **self.auth())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["tables"][0]["rows"]

    def test_period_filter_excludes_older_records(self):
        self.assertEqual(len(self._rows("risk-assessment", period="this_week")), 1)
        self.assertEqual(
            len(self._rows("risk-assessment", period="custom", date_to="2001-01-01")), 0
        )

    def test_risk_level_filter(self):
        self.assertEqual(len(self._rows("risk-assessment", risk_level="HIGH")), 1)
        self.assertEqual(len(self._rows("risk-assessment", risk_level="LOW")), 0)

    def test_farmer_filter(self):
        self.assertEqual(len(self._rows("risk-assessment", farmer=self.farmer.id)), 1)
        # Filtering to a Farmer outside the approved scope yields nothing
        # rather than leaking their rows.
        self.assertEqual(len(self._rows("risk-assessment", farmer=self.pending_farmer.id)), 0)

    def test_crop_filter(self):
        self.assertEqual(len(self._rows("risk-assessment", crop=self.crop.id)), 1)

    def test_invalid_inputs_are_rejected(self):
        auth = self.auth()
        for url in (
            _summary_url("risk-assessment", period="last_century"),
            _summary_url("risk-assessment", risk_level="CATASTROPHIC"),
            _summary_url("risk-assessment", farmer="not-a-number"),
            _summary_url(
                "risk-assessment", period="custom", date_from="2026-05-01", date_to="2026-01-01"
            ),
        ):
            self.assertEqual(
                self.client.get(url, **auth).status_code,
                status.HTTP_400_BAD_REQUEST,
                msg=url,
            )

    def test_unknown_report_is_a_400(self):
        response = self.client.get(_summary_url("does-not-exist"), **self.auth())
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ReportPdfTests(LguReportsTestBase):
    def _pdf(self, slug):
        response = self.client.get(f"/api/lgu/reports/{slug}/pdf/", **self.auth())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response

    def test_every_report_renders_a_pdf(self):
        for slug in (
            "risk-assessment",
            "farmer-registration",
            "harvest-outcomes",
        ):
            response = self._pdf(slug)
            self.assertEqual(response["Content-Type"], "application/pdf")
            body = b"".join(response.streaming_content) if response.streaming else response.content
            # A real PDF, not an HTML error page or a screenshot.
            self.assertTrue(body.startswith(b"%PDF-"), msg=slug)
            self.assertGreater(len(body), 1000, msg=slug)

    def test_pdf_is_sent_as_a_download(self):
        response = self._pdf("risk-assessment")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn(".pdf", response["Content-Disposition"])

    def test_pdf_is_not_cached_by_shared_caches(self):
        self.assertIn("no-store", self._pdf("risk-assessment")["Cache-Control"])

    def test_pdf_respects_filters(self):
        empty = self.client.get(
            "/api/lgu/reports/risk-assessment/pdf/?period=custom&date_to=2001-01-01",
            **self.auth(),
        )
        self.assertEqual(empty.status_code, status.HTTP_200_OK)
        self.assertTrue(empty.content.startswith(b"%PDF-"))

    def test_pdf_rejects_a_bad_filter(self):
        response = self.client.get(
            "/api/lgu/reports/risk-assessment/pdf/?period=nonsense", **self.auth()
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ReportScaleTests(LguReportsTestBase):
    def test_large_dataset_stays_bounded_and_queries_stay_flat(self):
        """
        A bigger table must not mean more queries. Without select_related the
        row loop would issue several per assessment, so this would climb with
        the row count instead of holding steady.
        """
        from plants.models import Assessment

        Assessment.objects.bulk_create(
            [
                Assessment(
                    plant=self.plant,
                    assessment_date=timezone.localdate() - timedelta(days=i + 1),
                    plant_age_days=30,
                    growth_condition="on_track",
                    health_condition="healthy",
                    leaf_condition="normal",
                    watering_frequency="daily",
                )
                for i in range(120)
            ]
        )
        auth = self.auth()

        def query_count():
            with CaptureQueriesContext(connection) as ctx:
                response = self.client.get(_summary_url("risk-assessment"), **auth)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            return len(ctx.captured_queries), len(response.data["tables"][0]["rows"])

        # Warm-up: the first authenticated request also stamps the officer's
        # `last_seen_at` (accounts.presence). That one-off write is not what
        # this test measures, so it happens before either count is taken.
        query_count()
        before_queries, before_rows = query_count()

        Assessment.objects.bulk_create(
            [
                Assessment(
                    plant=self.plant,
                    assessment_date=timezone.localdate() - timedelta(days=i + 200),
                    plant_age_days=30,
                    growth_condition="on_track",
                    health_condition="healthy",
                    leaf_condition="normal",
                    watering_frequency="daily",
                )
                for i in range(120)
            ]
        )
        after_queries, after_rows = query_count()

        # The row count more than doubles; the query count must not move at
        # all. A missing select_related would show up here immediately.
        self.assertGreater(after_rows, before_rows)
        self.assertEqual(after_queries, before_queries)


class RemovedReportsTests(LguReportsTestBase):
    def test_the_removed_reports_are_gone(self):
        auth = self.auth()
        for slug in ("agricultural-summary", "harvest", "crop-recommendation", "plant-crop", "farm-monitoring"):
            response = self.client.get(_summary_url(slug), **auth)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, msg=slug)


class PreparedByTests(LguReportsTestBase):
    def test_an_admin_report_is_prepared_by_an_administrator(self):
        from django.contrib.auth import get_user_model

        get_user_model().objects.create_user(
            email="admin@example.com", password="Str0ng!Passw0rd", first_name="Ada", last_name="Admin",
            role=UserRole.ADMIN, account_status=AccountStatus.APPROVED,
        )
        response = self.client.post(
            "/api/auth/admin/login/", {"email": "admin@example.com", "password": "Str0ng!Passw0rd"}, format="json"
        )
        auth = {"HTTP_AUTHORIZATION": f"Bearer {response.data['access']}"}
        data = self.client.get(_summary_url("risk-assessment"), **auth).data
        self.assertEqual(data["prepared_by_role"], "Administrator")
        csv = self.client.get("/api/lgu/reports/risk-assessment/csv/", **auth)
        text = csv.content.decode("utf-8-sig")
        self.assertIn("Administrator", text)


class RiskReportAccuracyTests(LguReportsTestBase):
    def _report(self):
        response = self.client.get(_summary_url("risk-assessment", period="all_time"), **self.auth())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return {s["label"]: s["value"] for s in response.data["stats"]}, response.data["tables"][0]["rows"]

    def _assessment(self, days_ago, level=None, status_="completed"):
        from plants.models import Assessment, RiskAssessment

        assessment = Assessment.objects.create(
            plant=self.plant,
            assessment_date=timezone.localdate() - timedelta(days=days_ago),
            plant_age_days=20,
            growth_condition="on_track",
            health_condition="healthy",
            leaf_condition="normal",
            watering_frequency="daily",
        )
        if status_ is not None:
            RiskAssessment.objects.create(assessment=assessment, risk_level=level, status=status_)

    def test_every_assessment_is_counted_once_and_the_boxes_add_up(self):
        self._assessment(8, "INCONCLUSIVE")
        self._assessment(9, None, "failed")
        self._assessment(10, None, "pending")
        self._assessment(11, None, None)
        stats, rows = self._report()
        self.assertEqual(stats["Assessments"], len(rows))
        self.assertEqual(stats["High Risk"], 1)
        self.assertEqual(stats["No AI Reading"], 3)
        boxes = ("High Risk", "Medium Risk", "Low Risk", "No AI Reading")
        self.assertEqual(sum(stats[b] for b in boxes), stats["Assessments"])
        # Each row is labelled the way it is counted; "Too early to tell" is left out.
        self.assertNotIn("Too Early to Tell", stats)
        levels = sorted(r["level"] for r in rows)
        self.assertEqual(levels, ["High", "No reading", "No reading", "No reading"])


class OutcomesReportAccuracyTests(LguReportsTestBase):
    def test_a_rate_with_nothing_to_measure_is_a_dash_not_zero(self):
        response = self.client.get(_summary_url("harvest-outcomes", period="all_time"), **self.auth())
        stats = {s["label"]: s["value"] for s in response.data["stats"]}
        self.assertEqual(stats["Harvest reports"], 0)
        self.assertEqual(stats["Healthy at harvest"], "-")
        self.assertEqual(stats["Harvested on time"], "-")
        self.assertEqual(stats["Survival rate"], "-")


class PdfBrandingTests(LguReportsTestBase):
    def test_every_pdf_has_the_bulantanom_logo_at_the_top(self):
        for slug in ("risk-assessment", "farmer-registration", "harvest-outcomes"):
            response = self.client.get(f"/api/lgu/reports/{slug}/pdf/", **self.auth())
            body = b"".join(response.streaming_content) if response.streaming else response.content
            self.assertIn(b"/Subtype /Image", body, msg=slug)

    def test_the_generated_time_is_local_not_utc(self):
        from .report_pdf import _local_time

        # 15:44 UTC is 23:44 in Manila.
        self.assertEqual(_local_time("2026-11-11T15:44:00+00:00"), "2026-11-11 23:44")


class CsvFormulaInjectionTests(SimpleTestCase):
    """A user-typed cell that starts like a formula is exported as plain text."""

    def test_formula_like_cells_are_quoted(self):
        import csv
        import io

        from accounts.lgu_views import _FormulaSafeWriter

        buffer = io.StringIO()
        _FormulaSafeWriter(csv.writer(buffer)).writerow(
            ['=HYPERLINK("http://x","y")', "+1", "-2", "@SUM(A1)", "\tTab", "Plain", 5, -3]
        )
        row = next(csv.reader(io.StringIO(buffer.getvalue())))
        self.assertEqual(
            row,
            ["'=HYPERLINK(\"http://x\",\"y\")", "'+1", "'-2", "'@SUM(A1)", "'\tTab", "Plain", "5", "-3"],
        )
