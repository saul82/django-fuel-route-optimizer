from django.contrib import admin

from .models import FuelStation


@admin.register(FuelStation)
class FuelStationAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'state', 'retail_price', 'latitude', 'longitude')
    list_filter = ('state', 'geocode_source')
    search_fields = ('name', 'address', 'city', 'opis_id')

# Register your models here.
