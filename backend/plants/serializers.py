from decimal import Decimal

from django.conf import settings
from rest_framework import serializers

from accounts.text_validation import clean_notes, notes_problem

from . import crop_calendar
from .assessment_questions import FLOWERING, FRUITING, HEIGHT, LEAF, MUSHROOM, not_applicable
from .models import (
    Assessment,
    Crop,
    CropIntelligence,
    CropVariant,
    Plant,
    RiskAssessment,
    SoilRecommendation,
    HarvestReport,
    LossReport,
)


def validate_evidence_file(image):
    """
    Content-based validation of an uploaded evidence photo.

    The filename extension is never trusted: Pillow must actually decode the
    file and the detected format must be JPEG or PNG, which blocks e.g. an
    SVG or GIF renamed to .jpg. Shared by the assessment serializer and the
    standalone evidence-validation endpoint so both apply identical rules.
    """
    if image is None:
        return image

    if image.size > settings.MAX_EVIDENCE_IMAGE_BYTES:
        limit_mb = settings.MAX_EVIDENCE_IMAGE_BYTES // (1024 * 1024)
        raise serializers.ValidationError(
            f"Image is too large. Please upload a photo under {limit_mb}MB."
        )

    content_type = getattr(image, "content_type", "") or ""
    if content_type not in settings.ALLOWED_EVIDENCE_CONTENT_TYPES:
        raise serializers.ValidationError("Only JPEG and PNG photos are accepted.")

    try:
        from PIL import Image

        image.seek(0)
        probe = Image.open(image)
        probe.verify()  # raises if the file is not a real, intact image
        detected = (probe.format or "").upper()
    except Exception as exc:
        raise serializers.ValidationError(
            "That file could not be read as a valid image."
        ) from exc
    finally:
        image.seek(0)

    if detected not in ("JPEG", "PNG"):
        raise serializers.ValidationError("Only JPEG and PNG photos are accepted.")

    return image


class CropVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = CropVariant
        fields = [
            "id",
            "name",
            "description",
            "growing_duration_days",
            "harvest_window_days",
            "search_terms",
        ]
        read_only_fields = fields


class CropSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    variants = serializers.SerializerMethodField()
    planting_window = serializers.SerializerMethodField()
    # Weekly-assessment questions the form hides for this crop.
    not_applicable_questions = serializers.SerializerMethodField()

    class Meta:
        model = Crop
        fields = [
            "id",
            "name",
            "category",
            "category_label",
            "emoji",
            "growing_duration_days",
            "harvest_window_days",
            "description",
            "search_terms",
            "variants",
            "planting_window",
            "not_applicable_questions",
        ]
        read_only_fields = fields

    def get_not_applicable_questions(self, crop):
        return list(not_applicable(crop))

    def get_variants(self, crop):
        return CropVariantSerializer(
            [v for v in crop.variants.all() if v.is_active], many=True
        ).data

    def get_planting_window(self, crop):
        """
        The crop's season, sent once so the picker can react to the farmer
        changing the planting date without another round trip.

        Only the month lists travel as data the client tests against; every
        line of wording comes from here, so the agronomic text has exactly
        one home. Null when no window is on record, which is the signal to
        render nothing rather than guess.
        """
        preferred = list(crop.planting_months or [])
        caution = list(crop.planting_caution_months or [])
        if not preferred and not caution:
            return None
        return {
            "preferred_months": preferred,
            "caution_months": caution,
            "preferred_label": crop_calendar.month_range_label(preferred),
            "reason": crop.planting_reason,
            "risk": crop.planting_risk,
            "caution_note": crop.planting_caution_note,
        }


class CropIntelligenceSerializer(serializers.ModelSerializer):
    crop_overview = serializers.CharField(source="overview", read_only=True)

    class Meta:
        model = CropIntelligence
        fields = [
            "crop_overview",
            "growing_notes",
            "care_guidance",
            "harvest_guidance",
            "important_factors",
            "model_name",
            "generated_at",
        ]
        read_only_fields = fields


class PlantSerializer(serializers.ModelSerializer):
    """
    Read/write serializer for a Farmer's own plant.

    `farmer` is deliberately absent — ownership is taken from
    `request.user` in the view, never from the request body, so a client
    cannot create or reassign a plant to another Farmer.
    """

    crop = CropSerializer(read_only=True)
    crop_id = serializers.PrimaryKeyRelatedField(
        source="crop", queryset=Crop.objects.filter(is_active=True), write_only=True
    )
    variant = CropVariantSerializer(read_only=True)
    variant_id = serializers.PrimaryKeyRelatedField(
        source="variant",
        queryset=CropVariant.objects.filter(is_active=True),
        write_only=True,
        required=False,
        allow_null=True,
    )
    planting_advice = serializers.SerializerMethodField()
    display_name = serializers.CharField(read_only=True)
    age_days = serializers.IntegerField(read_only=True)
    is_planned = serializers.BooleanField(read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    assessment_eligibility = serializers.SerializerMethodField()
    # The final assessment, once the plant is harvested (None before, and
    # for plants harvested before reports existed).
    harvest_report = serializers.SerializerMethodField()
    # The loss report, once the plant was reported dead (status LOST).
    loss_report = serializers.SerializerMethodField()

    class Meta:
        model = Plant
        fields = [
            "id",
            "crop",
            "crop_id",
            "variant",
            "variant_id",
            "planting_advice",
            "label",
            "display_name",
            "planting_date",
            "expected_harvest_start",
            "expected_harvest_end",
            "status",
            "status_label",
            # When it was marked harvested; drives the Harvest page archive.
            "harvested_at",
            "age_days",
            "is_planned",
            "assessment_eligibility",
            "harvest_report",
            "loss_report",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "crop",
            "variant",
            "planting_advice",
            "display_name",
            "expected_harvest_start",
            "expected_harvest_end",
            "status_label",
            "harvested_at",
            "age_days",
            "is_planned",
            "assessment_eligibility",
            "created_at",
            "updated_at",
        ]

    def get_harvest_report(self, obj):
        report = getattr(obj, "harvest_report", None)
        if report is None:
            return None
        return HarvestReportSerializer(report, context=self.context).data

    def get_loss_report(self, obj):
        report = getattr(obj, "loss_report", None)
        if report is None:
            return None
        return LossReportSerializer(report, context=self.context).data

    def validate_status(self, value):
        """
        Harvesting goes through the harvest report (POST .../harvest/), so a
        plant is never harvested without one. Undoing a reported harvest is
        allowed for 24 hours (see harvest_report.restore_problem).
        """
        current = getattr(self.instance, "status", None)
        if value == "HARVESTED" and current != "HARVESTED":
            raise serializers.ValidationError(
                "Please fill in the harvest report to mark this plant harvested."
            )
        if value == "LOST" and current != "LOST":
            raise serializers.ValidationError(
                "Please fill in the loss report to mark this plant lost."
            )
        if current in ("HARVESTED", "LOST") and value != current:
            from .harvest_report import restore_problem

            problem = restore_problem(self.instance)
            if problem:
                raise serializers.ValidationError(problem)
        return value

    def get_assessment_eligibility(self, obj):
        """
        The 7-day weekly-assessment state, computed server-side. The UI
        renders this; it never decides eligibility from the browser clock.
        """
        from .assessment_schedule import eligibility

        return eligibility(obj)

    def get_planting_advice(self, obj):
        """
        Whether this plant went into the ground in its crop's season. Read
        from the stored planting date, so it stays true for the life of the
        record instead of drifting with the current month.
        """
        return obj.crop.planting_advice(obj.planting_date.month)

    def validate_crop_id(self, value):
        if value is None:
            raise serializers.ValidationError("Please select a valid crop.")
        return value

    def validate_planting_date(self, value):
        if value is None:
            raise serializers.ValidationError("Please select a valid planting date.")
        # A future date is a planned planting: the plant is "planned" until
        # that day, and cannot be assessed before it (see
        # assessment_schedule.eligibility). DRF already rejects malformed and
        # impossible calendar dates such as 2026-02-31.
        # Guard against obvious typos like year 1900.
        if value.year < 1980:
            raise serializers.ValidationError("Please enter a more recent planting date.")
        return value

    def validate(self, attrs):
        """
        A variety belongs to exactly one crop. Rejecting the mismatch here
        stops a Sweet Corn plant being filed under Eggplant and then having
        its harvest window computed from the wrong durations.
        """
        crop = attrs.get("crop") or getattr(self.instance, "crop", None)
        variant = attrs.get("variant", serializers.empty)
        if variant is serializers.empty:
            variant = getattr(self.instance, "variant", None)
        if variant is not None and crop is not None and variant.crop_id != crop.id:
            raise serializers.ValidationError(
                {"variant_id": "That variety does not belong to the selected crop."}
            )
        return attrs

    def create(self, validated_data):
        crop = validated_data["crop"]
        variant = validated_data.get("variant")
        planting_date = validated_data["planting_date"]
        start, end = Plant.calculate_harvest_window(crop, planting_date, variant)
        validated_data["expected_harvest_start"] = start
        validated_data["expected_harvest_end"] = end
        return super().create(validated_data)

    def update(self, instance, validated_data):
        crop = validated_data.get("crop", instance.crop)
        variant = validated_data.get("variant", instance.variant)
        planting_date = validated_data.get("planting_date", instance.planting_date)
        start, end = Plant.calculate_harvest_window(crop, planting_date, variant)
        validated_data["expected_harvest_start"] = start
        validated_data["expected_harvest_end"] = end
        return super().update(instance, validated_data)


class RiskAssessmentSerializer(serializers.ModelSerializer):
    risk_level_label = serializers.SerializerMethodField()
    # Always the weekly interval, so older readings that stored a shorter
    # AI-suggested gap (e.g. 3 days for High) agree with the schedule.
    next_assessment_days = serializers.SerializerMethodField()

    class Meta:
        model = RiskAssessment
        fields = [
            "risk_level",
            "risk_level_label",
            "status",
            "summary",
            "reality_vs_expectation",
            "visual_observations",
            "risk_factors",
            "possible_causes",
            "recommended_actions",
            "fertilizer",
            "monitoring_advice",
            "limitations",
            "next_assessment_days",
            "image_analyzed",
            "date_mismatch",
            "model_name",
            "language",
            "failure_reason",
            "generated_at",
        ]
        read_only_fields = fields

    def get_risk_level_label(self, obj):
        return obj.get_risk_level_display() if obj.risk_level else None

    def get_next_assessment_days(self, obj):
        from .assessment_schedule import ASSESSMENT_INTERVAL_DAYS

        return ASSESSMENT_INTERVAL_DAYS if obj.next_assessment_days is not None else None


class AssessmentSerializer(serializers.ModelSerializer):
    """
    Read/write serializer for a weekly assessment.

    `plant`, `plant_age_days` and the owning farmer are all set server-side.
    A client cannot submit a plant age or attach an assessment to a plant it
    does not own (the view scopes the plant queryset to request.user).
    """

    risk = RiskAssessmentSerializer(read_only=True)
    evidence_image_url = serializers.SerializerMethodField()
    plant_id = serializers.IntegerField(source="plant.id", read_only=True)
    plant_display_name = serializers.CharField(source="plant.display_name", read_only=True)
    crop_name = serializers.CharField(source="plant.crop.name", read_only=True)
    crop_emoji = serializers.CharField(source="plant.crop.emoji", read_only=True)

    class Meta:
        model = Assessment
        fields = [
            "id",
            "plant_id",
            "plant_display_name",
            "crop_name",
            "crop_emoji",
            "assessment_date",
            "plant_age_days",
            "plant_height_cm",
            "growth_condition",
            "health_condition",
            "leaf_condition",
            "mushroom_condition",
            "flowering_status",
            "fruiting_status",
            "watering_frequency",
            "soil_moisture",
            "pest_observation",
            "disease_observation",
            "environmental_observations",
            "notes",
            "weather",
            "evidence_image",
            "evidence_image_url",
            "evidence_validated",
            "evidence_validation",
            "created_at",
            "risk",
        ]
        read_only_fields = [
            "id",
            "plant_id",
            "plant_display_name",
            "crop_name",
            "crop_emoji",
            "assessment_date",
            "plant_age_days",
            "evidence_image_url",
            # Set by the server from the Gemini check — never client-supplied.
            "evidence_validated",
            "evidence_validation",
            # Measured at the farm by the server — never client-supplied.
            "weather",
            "created_at",
            "risk",
        ]
        extra_kwargs = {"evidence_image": {"write_only": True, "required": False}}

    def get_evidence_image_url(self, obj):
        """
        URL of the *authorized* evidence endpoint, never the raw media path.

        The role prefix is taken from the requesting user so each caller gets
        a link their own role can actually open. Authorization is enforced by
        the view regardless of which prefix is used — the prefix is only a
        naming convention.
        """
        if not obj.evidence_image:
            return None

        request = self.context.get("request")
        user = getattr(request, "user", None)
        prefix = "lgu" if getattr(user, "role", None) in ("LGU_OFFICER", "ADMIN") else "farmer"
        path = f"/api/{prefix}/assessments/{obj.pk}/evidence/"
        return request.build_absolute_uri(path) if request else path

    def validate_evidence_image(self, image):
        return validate_evidence_file(image)

    def validate_notes(self, value):
        problem = notes_problem(value, "Notes", 1000)
        if problem:
            raise serializers.ValidationError(problem)
        return clean_notes(value)

    def validate_plant_height_cm(self, value):
        if value is not None and (value < 0 or value > 5000):
            raise serializers.ValidationError("Please enter a realistic plant height in cm.")
        return value

    # Blank-able in the database (old assessments, and crops these questions
    # don't fit), but required on a new assessment wherever they apply - the
    # same questions the farmer's form marks Required. "Not flowering" and
    # "Not fruiting" are answers, so there is always one to give.
    REQUIRED_WHERE_ASKED = (LEAF, MUSHROOM, FLOWERING, FRUITING)
    ALWAYS_REQUIRED = ("soil_moisture",)

    def validate(self, attrs):
        """
        Questions that don't fit the plant's crop are stored blank, whatever
        the client sent; the rest of the blank-able questions are required.
        The view passes the plant in the context.
        """
        plant = self.context.get("plant")
        if plant is None:
            return attrs
        skip = not_applicable(plant.crop_id)
        for field in skip:
            attrs[field] = None if field == HEIGHT else ""
        required = [f for f in self.REQUIRED_WHERE_ASKED if f not in skip]
        missing = [f for f in (*required, *self.ALWAYS_REQUIRED) if not attrs.get(f)]
        if missing:
            raise serializers.ValidationError(
                {field: "This field is required." for field in missing}
            )
        return attrs


class SoilRecommendationSerializer(serializers.ModelSerializer):
    """
    Read/write serializer for one soil assessment and its AI result.

    Only the soil inputs are writable — every AI field is read-only, so a
    client can never inject or edit recommendation content. `farmer` is set
    by the view from `request.user`, never from the payload.
    """

    ai_available = serializers.SerializerMethodField()
    has_sensor_readings = serializers.BooleanField(read_only=True)
    # The fixed-rule soil check (plants/soil_check.py): an overall verdict
    # and one graded finding per reading. Computed, not stored, so it always
    # reflects the current rules - including for rows saved before them.
    soil_check = serializers.SerializerMethodField()

    # Every reading the detector produces is required on a new assessment.
    # The columns are nullable so the ten pre-detector rows survive, which
    # means required-ness has to be asserted here rather than by the
    # database - see SENSOR_RANGES below for the bounds, which are the
    # device's own and are enforced again on the model.
    SENSOR_RANGES = {
        "soil_temperature": (Decimal("-40"), Decimal("80"), "°C"),
        "soil_moisture": (Decimal("0"), Decimal("100"), "%"),
        "soil_conductivity": (0, 20000, "µS/cm"),
        "soil_ph": (Decimal("3"), Decimal("10"), "pH"),
        # A 0 is inside the range but is still refused below: it is what the
        # Arduino sends when the probe is not in the soil, and no crop
        # recommendation can be made from it.
        "nitrogen": (0, 1999, "mg/kg"),
        "phosphorus": (0, 1999, "mg/kg"),
        "potassium": (0, 1999, "mg/kg"),
    }

    class Meta:
        model = SoilRecommendation
        fields = [
            "id",
            # Soil detector readings (writable)
            "soil_temperature",
            "soil_moisture",
            "soil_conductivity",
            "soil_ph",
            "nitrogen",
            "phosphorus",
            "potassium",
            # No longer collected; read-only so older rows still return it.
            "soil_fertility",
            "notes",
            # Pre-detector categorical answers, read-only so the LGU report
            # and the farmer's own history can still render old assessments.
            "legacy_soil_type",
            "legacy_soil_texture",
            "legacy_drainage",
            "legacy_soil_moisture",
            "legacy_nitrogen",
            "legacy_phosphorus",
            "legacy_potassium",
            "legacy_organic_matter",
            "has_sensor_readings",
            "soil_check",
            # Gemini result — exactly six sections (read-only)
            "suitable_fruits",
            "suitable_vegetables",
            "suitable_crops",
            "fertilizer_recommendations",
            "soil_improvement_watering",
            "important_warnings",
            "ai_generated",
            "ai_available",
            "language",
            "failure_reason",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "legacy_soil_type",
            "legacy_soil_texture",
            "legacy_drainage",
            "legacy_soil_moisture",
            "legacy_nitrogen",
            "legacy_phosphorus",
            "legacy_potassium",
            "legacy_organic_matter",
            "has_sensor_readings",
            "soil_fertility",
            "suitable_fruits",
            "suitable_vegetables",
            "suitable_crops",
            "fertilizer_recommendations",
            "soil_improvement_watering",
            "important_warnings",
            "ai_generated",
            "ai_available",
            "language",
            "failure_reason",
            "created_at",
            "updated_at",
        ]

    def get_soil_check(self, obj) -> dict:
        from .soil_check import check_soil

        return check_soil(obj).as_dict()

    def get_ai_available(self, obj) -> bool:
        return bool(obj.ai_generated)

    def validate(self, attrs):
        """
        Range-check every reading, and require all seven on a new assessment.

        Reported per field rather than as one combined message, so the form
        can mark the offending input instead of the farmer hunting for which
        of seven numbers was wrong.
        """
        errors = {}
        creating = self.instance is None

        for field, (low, high, unit) in self.SENSOR_RANGES.items():
            value = attrs.get(field, serializers.empty)
            if value is serializers.empty:
                value = None if creating else getattr(self.instance, field, None)

            if value is None:
                if creating:
                    errors[field] = "This reading is required."
                continue

            # Only a value being written now: older rows that hold a 0 can
            # still be opened and re-analysed.
            if field in attrs and value == 0:
                errors[field] = "Invalid reading: 0 cannot give a crop recommendation."
                continue

            if not (low <= value <= high):
                errors[field] = (
                    f"Must be between {low} and {high} {unit} - "
                    "outside what the soil detector can report."
                )

        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def validate_notes(self, value):
        problem = notes_problem(value, "Additional soil information", 2000)
        if problem:
            raise serializers.ValidationError(problem)
        return clean_notes(value)


class HarvestReportSerializer(serializers.ModelSerializer):
    """
    The Farmer's harvest report. Only the answers are writable; the system
    facts (timing, assessments, risk history) are filled in by the server.
    """

    quality_label = serializers.CharField(source="get_quality_display", read_only=True)
    final_health_label = serializers.CharField(source="get_final_health_display", read_only=True)
    advice_helped_label = serializers.CharField(
        source="get_advice_helped_display", read_only=True
    )
    yield_unit_label = serializers.CharField(source="get_yield_unit_display", read_only=True)
    timing_label = serializers.CharField(source="get_timing_display", read_only=True)
    photo = serializers.ImageField(write_only=True, required=False, allow_null=True)
    photo_url = serializers.SerializerMethodField()
    yield_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        required=False,
        allow_null=True,
        min_value=Decimal("0.01"),
        max_value=Decimal("99999999"),
    )

    class Meta:
        model = HarvestReport
        fields = [
            "id",
            "quality",
            "quality_label",
            "final_health",
            "final_health_label",
            "advice_helped",
            "advice_helped_label",
            "yield_amount",
            "yield_unit",
            "yield_unit_label",
            "photo",
            "photo_url",
            "notes",
            "harvested_on",
            "days_to_harvest",
            "expected_days",
            "timing",
            "timing_label",
            "assessments_count",
            "highest_risk",
            "high_risk_count",
            "recovered_from_high",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "harvested_on",
            "days_to_harvest",
            "expected_days",
            "timing",
            "assessments_count",
            "highest_risk",
            "high_risk_count",
            "recovered_from_high",
            "created_at",
        ]
        extra_kwargs = {
            "quality": {"error_messages": {"required": "Please choose the quality of the harvest."}},
            "final_health": {
                "error_messages": {"required": "Please choose how healthy the plant was."}
            },
            "advice_helped": {
                "error_messages": {"required": "Please say whether the advice helped."}
            },
        }

    def get_photo_url(self, obj):
        """The authorized photo endpoint, never the raw media path."""
        if not obj.photo:
            return None
        request = self.context.get("request")
        user = getattr(request, "user", None)
        prefix = "lgu" if getattr(user, "role", None) in ("LGU_OFFICER", "ADMIN") else "farmer"
        path = f"/api/{prefix}/harvest-reports/{obj.pk}/photo/"
        return request.build_absolute_uri(path) if request else path

    def validate_photo(self, image):
        return validate_evidence_file(image)

    def validate_notes(self, value):
        problem = notes_problem(value, "Notes", 1000)
        if problem:
            raise serializers.ValidationError(problem)
        return clean_notes(value)

    def validate(self, attrs):
        amount = attrs.get("yield_amount")
        unit = attrs.get("yield_unit", "")
        if amount is not None and not unit:
            raise serializers.ValidationError({"yield_unit": "Please choose kg, pieces or sacks."})
        if amount is None:
            attrs["yield_unit"] = ""
        return attrs


class HarvestOutcomeReportSerializer(HarvestReportSerializer):
    """A report as LGU and Admin see it: with whose plant it was."""

    farmer_name = serializers.CharField(source="plant.farmer.get_full_name", read_only=True)
    plant_name = serializers.CharField(source="plant.display_name", read_only=True)
    crop_name = serializers.CharField(source="plant.crop.name", read_only=True)
    crop_emoji = serializers.CharField(source="plant.crop.emoji", read_only=True)

    class Meta(HarvestReportSerializer.Meta):
        fields = HarvestReportSerializer.Meta.fields + [
            "farmer_name",
            "plant_name",
            "crop_name",
            "crop_emoji",
        ]



class LossReportSerializer(serializers.ModelSerializer):
    """A Farmer's report that a plant died; the system facts are read-only."""

    cause_label = serializers.CharField(source="get_cause_display", read_only=True)
    noticed_label = serializers.CharField(source="get_noticed_display", read_only=True)
    photo = serializers.ImageField(write_only=True, required=False, allow_null=True)
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = LossReport
        fields = [
            "id",
            "cause",
            "cause_label",
            "noticed",
            "noticed_label",
            "photo",
            "photo_url",
            "notes",
            "lost_at",
            "age_days",
            "assessments_count",
            "last_risk",
            "highest_risk",
            "high_risk_count",
            "warned_before",
        ]
        read_only_fields = [
            "id",
            "lost_at",
            "age_days",
            "assessments_count",
            "last_risk",
            "highest_risk",
            "high_risk_count",
            "warned_before",
        ]
        extra_kwargs = {
            "cause": {"error_messages": {"required": "Please choose what happened."}},
            "noticed": {"error_messages": {"required": "Please choose when you noticed."}},
        }

    def get_photo_url(self, obj):
        if not obj.photo:
            return None
        request = self.context.get("request")
        user = getattr(request, "user", None)
        prefix = "lgu" if getattr(user, "role", None) in ("LGU_OFFICER", "ADMIN") else "farmer"
        path = f"/api/{prefix}/loss-reports/{obj.pk}/photo/"
        return request.build_absolute_uri(path) if request else path

    def validate_photo(self, image):
        return validate_evidence_file(image)

    def validate_notes(self, value):
        problem = notes_problem(value, "Notes", 1000)
        if problem:
            raise serializers.ValidationError(problem)
        return clean_notes(value)


class LossOutcomeReportSerializer(LossReportSerializer):
    """A loss as LGU and Admin see it: with whose plant it was."""

    farmer_name = serializers.CharField(source="plant.farmer.get_full_name", read_only=True)
    plant_name = serializers.CharField(source="plant.display_name", read_only=True)
    crop_name = serializers.CharField(source="plant.crop.name", read_only=True)
    crop_emoji = serializers.CharField(source="plant.crop.emoji", read_only=True)

    class Meta(LossReportSerializer.Meta):
        fields = LossReportSerializer.Meta.fields + [
            "farmer_name",
            "plant_name",
            "crop_name",
            "crop_emoji",
        ]


class PlantLossSerializer(LossOutcomeReportSerializer):
    """A loss on the LGU Plant Loss page: which group it falls in, and when it was planted."""

    plant_id = serializers.IntegerField(source="plant.pk", read_only=True)
    farmer_id = serializers.IntegerField(source="plant.farmer_id", read_only=True)
    planting_date = serializers.DateField(source="plant.planting_date", read_only=True)
    cause_group = serializers.SerializerMethodField()
    calamity = serializers.SerializerMethodField()
    high_risk_not_saved = serializers.SerializerMethodField()

    class Meta(LossOutcomeReportSerializer.Meta):
        fields = LossOutcomeReportSerializer.Meta.fields + [
            "plant_id",
            "farmer_id",
            "planting_date",
            "cause_group",
            "calamity",
            "high_risk_not_saved",
        ]

    def get_cause_group(self, obj):
        from .loss_report import cause_group

        return cause_group(obj)

    def get_calamity(self, obj):
        from .loss_report import is_calamity

        return is_calamity(obj)

    def get_high_risk_not_saved(self, obj):
        from .loss_report import is_high_risk_not_saved

        return is_high_risk_not_saved(obj)
