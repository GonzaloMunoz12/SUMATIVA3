from django.contrib import admin
from .models import Producto, MovimientoStock, VentaDiaria

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ['codigo_slot', 'nombre', 'marca', 'categoria', 'precio', 'stock_actual', 'activo']
    list_filter = ['marca', 'categoria', 'activo']
    search_fields = ['nombre', 'codigo_slot']
    ordering = ['codigo_slot']

@admin.register(MovimientoStock)
class MovimientoAdmin(admin.ModelAdmin):
    list_display = ['producto', 'tipo', 'cantidad', 'stock_anterior', 'stock_nuevo', 'fecha']
    list_filter = ['tipo']
    readonly_fields = ['fecha']

@admin.register(VentaDiaria)
class VentaDiariaAdmin(admin.ModelAdmin):
    list_display = ['producto', 'fecha', 'cantidad_vendida', 'nota']
    list_filter = ['producto']
    ordering = ['-fecha']
