import requests
from django.conf import settings


class ExternalServiceError(Exception):
    pass


class NominatimClient:
    def __init__(self):
        self.base_url = settings.NOMINATIM_BASE_URL.rstrip('/')
        self.headers = {'User-Agent': settings.ROUTING_USER_AGENT}

    def geocode(self, query):
        response = requests.get(
            f'{self.base_url}/search',
            params={
                'q': query,
                'format': 'jsonv2',
                'limit': 1,
                'countrycodes': 'us',
                'addressdetails': 1,
            },
            headers=self.headers,
            timeout=15,
        )
        if response.status_code >= 400:
            raise ExternalServiceError(f'Geocoding failed for "{query}".')

        payload = response.json()
        if not payload:
            raise ExternalServiceError(f'Could not geocode "{query}" in the USA.')

        item = payload[0]
        return {
            'label': item.get('display_name', query),
            'latitude': float(item['lat']),
            'longitude': float(item['lon']),
        }


class OsrmClient:
    def __init__(self):
        self.base_url = settings.OSRM_BASE_URL.rstrip('/')

    def route(self, start, finish):
        coords = (
            f'{start["longitude"]},{start["latitude"]};'
            f'{finish["longitude"]},{finish["latitude"]}'
        )
        response = requests.get(
            f'{self.base_url}/route/v1/driving/{coords}',
            params={
                'overview': 'full',
                'geometries': 'geojson',
                'alternatives': 'false',
                'steps': 'false',
            },
            timeout=30,
        )
        if response.status_code >= 400:
            raise ExternalServiceError('Routing service failed.')

        payload = response.json()
        if payload.get('code') != 'Ok' or not payload.get('routes'):
            raise ExternalServiceError('No drivable route was found.')

        route = payload['routes'][0]
        return {
            'distance_meters': float(route['distance']),
            'duration_seconds': float(route['duration']),
            'geometry': route['geometry'],
        }
