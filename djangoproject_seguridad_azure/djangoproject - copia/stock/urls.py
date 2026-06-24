from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('productos/', views.lista_productos, name='lista_productos'),
    path('productos/agregar/', views.agregar_producto, name='agregar_producto'),
    path('productos/cargar-iniciales/', views.cargar_datos_iniciales, name='cargar_datos_iniciales'),
    path('productos/<int:pk>/editar/', views.editar_producto, name='editar_producto'),
    path('productos/<int:pk>/stock/', views.actualizar_stock, name='actualizar_stock'),
    path('productos/<int:pk>/eliminar/', views.eliminar_producto, name='eliminar_producto'),
    path('productos/<int:pk>/venta/', views.registrar_venta, name='registrar_venta'),
    path('predicciones/', views.predicciones, name='predicciones'),
    path('historial/', views.historial, name='historial'),
    path('galeria/', views.galeria_fotos, name='galeria_fotos'),
]
