from rest_framework import serializers


class RoutePlanRequestSerializer(serializers.Serializer):
    start = serializers.CharField(max_length=255)
    finish = serializers.CharField(max_length=255)


class FuelStopSerializer(serializers.Serializer):
    station_id = serializers.IntegerField()
    name = serializers.CharField()
    address = serializers.CharField()
    city = serializers.CharField()
    state = serializers.CharField()
    retail_price = serializers.FloatField()
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    mile_marker = serializers.FloatField()
    gallons_to_next_stop = serializers.FloatField()
    cost_to_next_stop = serializers.FloatField()


class RoutePlanResponseSerializer(serializers.Serializer):
    start = serializers.DictField()
    finish = serializers.DictField()
    route = serializers.DictField()
    distance_miles = serializers.FloatField()
    fuel = serializers.DictField()
    fuel_stops = FuelStopSerializer(many=True)
    station_search = serializers.DictField()
