"""DRF serializers for validating POST /api/routes/analyze/ inputs."""

from datetime import timedelta, timezone

from django.utils import timezone as django_timezone
from rest_framework import serializers


class CoordinatesField(serializers.DictField):
    """Accepts either a {label, lat, lng} dict or a string place query."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            cleaned = data.strip()
            if len(cleaned) < 2:
                raise serializers.ValidationError(
                    "Location query must contain at least 2 characters."
                )
            return {"query": cleaned}

        if isinstance(data, dict):
            lat = data.get("lat")
            lng = data.get("lng")
            label = str(data.get("label") or "").strip()
            if lat is None or lng is None:
                raise serializers.ValidationError(
                    "Location object must include numeric 'lat' and 'lng'."
                )
            try:
                lat_val = float(lat)
                lng_val = float(lng)
            except (TypeError, ValueError) as exc:
                raise serializers.ValidationError(
                    "'lat' and 'lng' must be valid numbers."
                ) from exc

            if not (-90.0 <= lat_val <= 90.0) or not (-180.0 <= lng_val <= 180.0):
                raise serializers.ValidationError(
                    "Coordinates out of range (lat in [-90, 90], lng in [-180, 180])."
                )

            return {
                "label": label or f"{lat_val:.4f}, {lng_val:.4f}",
                "lat": lat_val,
                "lng": lng_val,
            }

        raise serializers.ValidationError(
            "Location must be a place name string or a {label, lat, lng} object."
        )


class RouteAnalyzeRequestSerializer(serializers.Serializer):
    """Validates origin, destination, departure time, cargo load weight, and interval."""

    origin = CoordinatesField()
    destination = CoordinatesField()
    departure_time = serializers.DateTimeField()
    load_weight_lbs = serializers.FloatField(min_value=0.0, max_value=200000.0)
    checkpoint_interval_miles = serializers.ChoiceField(
        choices=[10, 25, 50],
        default=25,
    )

    def validate_departure_time(self, value):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        else:
            value = value.astimezone(timezone.utc)

        now_utc = django_timezone.now().astimezone(timezone.utc)
        if value < now_utc - timedelta(hours=1):
            raise serializers.ValidationError(
                "departure_time cannot be more than 1 hour in the past."
            )
        if value > now_utc + timedelta(days=15):
            raise serializers.ValidationError(
                "departure_time cannot be more than 15 days ahead (Open-Meteo max horizon is 16 days)."
            )
        return value
