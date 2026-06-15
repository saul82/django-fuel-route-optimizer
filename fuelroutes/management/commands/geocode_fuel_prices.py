import re
import unicodedata
from collections import defaultdict

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from fuelroutes.models import FuelStation


class Command(BaseCommand):
    help = 'Populate fuel-station coordinates from local city centroid datasets.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--only-missing',
            action='store_true',
            help='Only update stations that do not already have coordinates.',
        )
        parser.add_argument(
            '--show-unmatched',
            action='store_true',
            help='Print unmatched city/state pairs after the update.',
        )

    def handle(self, *args, **options):
        centroid_index = self._build_centroid_index()
        station_queryset = FuelStation.objects.all()
        if options['only_missing']:
            station_queryset = station_queryset.filter(latitude__isnull=True, longitude__isnull=True)

        matched_pairs = set()
        unmatched_pairs = set()
        stations_to_update = []
        now = timezone.now()

        for station in station_queryset.iterator(chunk_size=1000):
            city = station.city
            state = station.state
            centroid = centroid_index.get((self._normalize(city), state.upper()))
            if not centroid:
                unmatched_pairs.add(f'{city}, {state}')
                continue

            station.latitude = centroid['latitude']
            station.longitude = centroid['longitude']
            station.geocoded_at = now
            station.geocode_source = centroid['source']
            matched_pairs.add(f'{city}, {state}')
            stations_to_update.append(station)

        FuelStation.objects.bulk_update(
            stations_to_update,
            ['latitude', 'longitude', 'geocoded_at', 'geocode_source'],
            batch_size=1000,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f'Updated {len(stations_to_update)} stations across {len(matched_pairs)} city/state pairs.'
            )
        )
        unmatched = sorted(unmatched_pairs)
        self.stdout.write(f'Unmatched city/state pairs: {len(unmatched)}')

        if options['show_unmatched'] and unmatched:
            for item in unmatched[:50]:
                self.stdout.write(f'  {item}')
            if len(unmatched) > 50:
                self.stdout.write(f'  ... {len(unmatched) - 50} more')

    def _build_centroid_index(self):
        centroids = {}
        centroids.update(self._pgeocode_centroids())
        for key, value in self._geonames_centroids().items():
            centroids.setdefault(key, value)
        return centroids

    def _pgeocode_centroids(self):
        try:
            import pgeocode
        except ImportError as exc:
            raise CommandError(
                'pgeocode is required. Install dependencies with `pip install -r requirements.txt`.'
            ) from exc

        grouped = defaultdict(list)
        nominatim = pgeocode.Nominatim('us')
        for _, row in nominatim._data.iterrows():
            city = row.get('place_name')
            state = row.get('state_code')
            latitude = row.get('latitude')
            longitude = row.get('longitude')
            if (
                not city
                or not isinstance(state, str)
                or latitude != latitude
                or longitude != longitude
            ):
                continue
            grouped[(self._normalize(city), state.upper())].append((float(latitude), float(longitude)))

        return {
            key: {
                'latitude': sum(point[0] for point in points) / len(points),
                'longitude': sum(point[1] for point in points) / len(points),
                'source': 'pgeocode-city-centroid',
            }
            for key, points in grouped.items()
        }

    def _geonames_centroids(self):
        try:
            import geonamescache
        except ImportError as exc:
            raise CommandError(
                'geonamescache is required. Install dependencies with `pip install -r requirements.txt`.'
            ) from exc

        centroids = {}
        cache = geonamescache.GeonamesCache()
        for city in cache.get_cities().values():
            if city.get('countrycode') != 'US':
                continue
            key = (self._normalize(city['name']), city.get('admin1code', '').upper())
            if not key[0] or not key[1]:
                continue
            existing = centroids.get(key)
            if existing and city.get('population', 0) <= existing['population']:
                continue
            centroids[key] = {
                'latitude': float(city['latitude']),
                'longitude': float(city['longitude']),
                'population': city.get('population', 0),
                'source': 'geonames-city-centroid',
            }

        for centroid in centroids.values():
            centroid.pop('population', None)
        return centroids

    def _normalize(self, value):
        ascii_value = unicodedata.normalize('NFKD', str(value))
        ascii_value = ascii_value.encode('ascii', 'ignore').decode('ascii')
        return re.sub(r'[^a-z0-9]+', ' ', ascii_value.lower()).strip()
