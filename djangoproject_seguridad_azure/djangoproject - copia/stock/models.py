from django.db import models
from django.utils import timezone
from datetime import timedelta

CATEGORIA_CHOICES = [
    ('bebida_gaseosa', 'Bebida Gaseosa'),
    ('agua', 'Agua'),
    ('jugo', 'Jugo'),
    ('energetica', 'Bebida Energética'),
    ('isotonica', 'Bebida Isotónica'),
    ('otro', 'Otro'),
]

MARCA_CHOICES = [
    ('coca_cola', 'Coca Cola'),
    ('sprite', 'Sprite'),
    ('fanta', 'Fanta'),
    ('pepsi', 'Pepsi'),
    ('inka_cola', 'Inka Cola'),
    ('agua_mineral', 'Agua Mineral'),
    ('energetica', 'Bebida Energética'),
    ('otro', 'Otro'),
]

MARCA_EMOJI = {
    'coca_cola': '🥤',
    'sprite': '🟢',
    'fanta': '🟠',
    'pepsi': '🔵',
    'inka_cola': '💛',
    'agua_mineral': '💧',
    'energetica': '⚡',
    'otro': '🧃',
}


class Producto(models.Model):
    codigo_slot = models.CharField(max_length=5, unique=True, help_text='Ej: A1, B2, F5')
    nombre = models.CharField(max_length=100)
    marca = models.CharField(max_length=30, choices=MARCA_CHOICES, default='otro')
    categoria = models.CharField(max_length=30, choices=CATEGORIA_CHOICES, default='bebida_gaseosa')
    precio = models.DecimalField(max_digits=8, decimal_places=0)
    stock_actual = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=5)
    stock_maximo = models.IntegerField(default=20)
    activo = models.BooleanField(default=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)
    # Nombre del blob en Azure Storage (NO una URL: el contenedor es privado
    # y la URL real se genera al vuelo con un SAS token, ver stock/azure_storage.py)
    foto_blob_name = models.CharField(max_length=255, blank=True, null=True)

    def emoji(self):
        return MARCA_EMOJI.get(self.marca, '🥤')

    def foto_url(self):
        """URL temporal firmada (SAS) de la foto en Azure, o None si no tiene."""
        if not self.foto_blob_name:
            return None
        from .azure_storage import generar_url_temporal, azure_configurado
        if not azure_configurado():
            return None
        return generar_url_temporal(self.foto_blob_name)

    def identificador(self):
        return f"{self.codigo_slot} — {self.nombre}"

    def estado_stock(self):
        if self.stock_actual <= 0:
            return 'agotado'
        elif self.stock_actual <= self.stock_minimo:
            return 'bajo'
        elif self.stock_actual >= self.stock_maximo:
            return 'lleno'
        return 'normal'

    def porcentaje_stock(self):
        if self.stock_maximo == 0:
            return 0
        return min(100, int((self.stock_actual / self.stock_maximo) * 100))

    def promedio_ventas_diarias(self):
        """Promedio de ventas diarias basado en VentaDiaria registradas"""
        ventas = VentaDiaria.objects.filter(producto=self).order_by('-fecha')[:14]
        if not ventas:
            return 0
        total = sum(v.cantidad_vendida for v in ventas)
        return round(total / len(ventas), 2)

    def dias_hasta_agotamiento(self):
        promedio = self.promedio_ventas_diarias()
        if promedio <= 0:
            return None
        return round(self.stock_actual / promedio, 1)

    def fecha_agotamiento_estimada(self):
        dias = self.dias_hasta_agotamiento()
        if dias is None:
            return None
        from datetime import date, timedelta
        return date.today() + timedelta(days=int(dias))

    def __str__(self):
        return f"{self.codigo_slot} - {self.nombre}"

    class Meta:
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'
        ordering = ['codigo_slot']


class MovimientoStock(models.Model):
    TIPO_CHOICES = [
        ('entrada', 'Entrada'),
        ('salida', 'Salida'),
        ('ajuste', 'Ajuste'),
    ]
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='movimientos')
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES)
    cantidad = models.IntegerField()
    stock_anterior = models.IntegerField()
    stock_nuevo = models.IntegerField()
    nota = models.CharField(max_length=200, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.producto.nombre} - {self.tipo} ({self.cantidad})"

    class Meta:
        ordering = ['-fecha']


class VentaDiaria(models.Model):
    """Registro manual de ventas por día para predicciones"""
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='ventas_diarias')
    fecha = models.DateField()
    cantidad_vendida = models.IntegerField(default=0)
    nota = models.CharField(max_length=200, blank=True)
    registrado_en = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.producto.nombre} - {self.fecha}: {self.cantidad_vendida} uds"

    class Meta:
        ordering = ['-fecha']
        unique_together = ['producto', 'fecha']
        verbose_name = 'Venta Diaria'
        verbose_name_plural = 'Ventas Diarias'
