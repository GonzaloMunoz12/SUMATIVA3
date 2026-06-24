from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from datetime import date
from .models import Producto, MovimientoStock, VentaDiaria, CATEGORIA_CHOICES, MARCA_CHOICES
from . import azure_storage


# ─── DATOS PRECARGADOS ───────────────────────────────────────────────
BEBIDAS_INICIALES = [
    {'codigo_slot': 'A1', 'nombre': 'Coca Cola 350ml',     'marca': 'coca_cola',   'categoria': 'bebida_gaseosa', 'precio': 1200},
    {'codigo_slot': 'A2', 'nombre': 'Coca Cola 500ml',     'marca': 'coca_cola',   'categoria': 'bebida_gaseosa', 'precio': 1500},
    {'codigo_slot': 'B1', 'nombre': 'Sprite 350ml',        'marca': 'sprite',      'categoria': 'bebida_gaseosa', 'precio': 1200},
    {'codigo_slot': 'B2', 'nombre': 'Sprite 500ml',        'marca': 'sprite',      'categoria': 'bebida_gaseosa', 'precio': 1500},
    {'codigo_slot': 'C1', 'nombre': 'Fanta Naranja 350ml', 'marca': 'fanta',       'categoria': 'bebida_gaseosa', 'precio': 1200},
    {'codigo_slot': 'C2', 'nombre': 'Fanta Naranja 500ml', 'marca': 'fanta',       'categoria': 'bebida_gaseosa', 'precio': 1500},
    {'codigo_slot': 'D1', 'nombre': 'Pepsi 350ml',         'marca': 'pepsi',       'categoria': 'bebida_gaseosa', 'precio': 1100},
    {'codigo_slot': 'D2', 'nombre': 'Pepsi 500ml',         'marca': 'pepsi',       'categoria': 'bebida_gaseosa', 'precio': 1400},
    {'codigo_slot': 'E1', 'nombre': 'Inka Cola 350ml',     'marca': 'inka_cola',   'categoria': 'bebida_gaseosa', 'precio': 1200},
    {'codigo_slot': 'F1', 'nombre': 'Agua Mineral 500ml',  'marca': 'agua_mineral','categoria': 'agua',           'precio': 800},
    {'codigo_slot': 'F2', 'nombre': 'Agua Mineral 1L',     'marca': 'agua_mineral','categoria': 'agua',           'precio': 1100},
    {'codigo_slot': 'G1', 'nombre': 'Red Bull 250ml',      'marca': 'energetica',  'categoria': 'energetica',     'precio': 2200},
]


@login_required
def cargar_datos_iniciales(request):
    """Vista para cargar las bebidas precargadas si la BD está vacía"""
    if Producto.objects.exists():
        messages.warning(request, 'Ya existen productos en la base de datos.')
        return redirect('lista_productos')

    for b in BEBIDAS_INICIALES:
        Producto.objects.create(
            codigo_slot=b['codigo_slot'],
            nombre=b['nombre'],
            marca=b['marca'],
            categoria=b['categoria'],
            precio=b['precio'],
            stock_actual=10,
            stock_minimo=5,
            stock_maximo=20,
        )
    messages.success(request, f'✅ Se cargaron {len(BEBIDAS_INICIALES)} bebidas precargadas.')
    return redirect('lista_productos')


# ─── DASHBOARD ───────────────────────────────────────────────────────
@login_required
def dashboard(request):
    productos = list(Producto.objects.filter(activo=True))
    total_productos = len(productos)
    productos_agotados = sum(1 for p in productos if p.estado_stock() == 'agotado')
    productos_criticos = sum(1 for p in productos if p.estado_stock() in ['agotado', 'bajo'])
    ultimos_movimientos = MovimientoStock.objects.select_related('producto').order_by('-fecha')[:10]

    # Predicciones críticas (se agotan en menos de 3 días)
    alertas_prediccion = []
    for p in productos:
        dias = p.dias_hasta_agotamiento()
        if dias is not None and dias <= 3:
            alertas_prediccion.append({'producto': p, 'dias': dias})

    context = {
        'productos': productos,
        'total_productos': total_productos,
        'productos_agotados': productos_agotados,
        'productos_criticos': productos_criticos,
        'ultimos_movimientos': ultimos_movimientos,
        'alertas_prediccion': alertas_prediccion,
        'hay_datos': Producto.objects.exists(),
    }
    return render(request, 'stock/dashboard.html', context)


# ─── LISTA PRODUCTOS ─────────────────────────────────────────────────
@login_required
def lista_productos(request):
    buscar = request.GET.get('buscar', '')
    estado = request.GET.get('estado', '')
    productos = list(Producto.objects.filter(activo=True))

    if buscar:
        productos = [p for p in productos if
                     buscar.lower() in p.nombre.lower() or
                     buscar.lower() in p.codigo_slot.lower() or
                     buscar.lower() in p.get_marca_display().lower()]
    if estado:
        productos = [p for p in productos if p.estado_stock() == estado]

    context = {'productos': productos, 'buscar': buscar, 'estado': estado}
    return render(request, 'stock/lista_productos.html', context)


# ─── AGREGAR / EDITAR / ELIMINAR ─────────────────────────────────────
@login_required
def agregar_producto(request):
    if request.method == 'POST':
        codigo_slot = request.POST.get('codigo_slot', '').upper().strip()
        nombre = request.POST.get('nombre')
        marca = request.POST.get('marca')
        categoria = request.POST.get('categoria')
        precio = request.POST.get('precio')
        stock_actual = int(request.POST.get('stock_actual', 0))
        stock_minimo = int(request.POST.get('stock_minimo', 5))
        stock_maximo = int(request.POST.get('stock_maximo', 20))

        if Producto.objects.filter(codigo_slot=codigo_slot).exists():
            messages.error(request, f'El código de slot "{codigo_slot}" ya está en uso.')
            return render(request, 'stock/agregar_producto.html', {
                'categorias': CATEGORIA_CHOICES, 'marcas': MARCA_CHOICES
            })

        producto = Producto.objects.create(
            codigo_slot=codigo_slot, nombre=nombre, marca=marca,
            categoria=categoria, precio=precio,
            stock_actual=stock_actual, stock_minimo=stock_minimo, stock_maximo=stock_maximo,
        )
        if stock_actual > 0:
            MovimientoStock.objects.create(
                producto=producto, tipo='entrada', cantidad=stock_actual,
                stock_anterior=0, stock_nuevo=stock_actual, nota='Stock inicial'
            )

        # CRUD Azure Blob Storage: si se adjuntó una foto, se sube al contenedor privado.
        foto = request.FILES.get('foto')
        if foto:
            if not azure_storage.azure_configurado():
                messages.warning(request, 'Producto guardado, pero Azure Storage no está configurado: la foto no se subió.')
            else:
                try:
                    blob_name = azure_storage.subir_imagen_producto(foto, producto.pk)
                    producto.foto_blob_name = blob_name
                    producto.save()
                except Exception as e:
                    messages.warning(request, f'Producto guardado, pero la foto no se pudo subir a Azure: {e}')

        messages.success(request, f'Producto "{codigo_slot} - {nombre}" agregado correctamente.')
        return redirect('lista_productos')

    return render(request, 'stock/agregar_producto.html', {
        'categorias': CATEGORIA_CHOICES, 'marcas': MARCA_CHOICES
    })


@login_required
def editar_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        nuevo_slot = request.POST.get('codigo_slot', '').upper().strip()
        if nuevo_slot != producto.codigo_slot and Producto.objects.filter(codigo_slot=nuevo_slot).exists():
            messages.error(request, f'El código "{nuevo_slot}" ya está en uso.')
        else:
            producto.codigo_slot = nuevo_slot
            producto.nombre = request.POST.get('nombre')
            producto.marca = request.POST.get('marca')
            producto.categoria = request.POST.get('categoria')
            producto.precio = request.POST.get('precio')
            producto.stock_minimo = int(request.POST.get('stock_minimo', 5))
            producto.stock_maximo = int(request.POST.get('stock_maximo', 20))

            # Reemplazar foto si se subió una nueva
            foto = request.FILES.get('foto')
            if foto:
                if not azure_storage.azure_configurado():
                    messages.warning(request, 'Azure Storage no está configurado: la foto no se subió.')
                else:
                    try:
                        if producto.foto_blob_name:
                            azure_storage.eliminar_imagen_producto(producto.foto_blob_name)
                        producto.foto_blob_name = azure_storage.subir_imagen_producto(foto, producto.pk)
                    except Exception as e:
                        messages.warning(request, f'No se pudo subir la nueva foto a Azure: {e}')

            # Quitar foto si se marcó el checkbox "eliminar foto"
            if request.POST.get('eliminar_foto') and producto.foto_blob_name:
                azure_storage.eliminar_imagen_producto(producto.foto_blob_name)
                producto.foto_blob_name = None

            producto.save()
            messages.success(request, f'Producto "{producto}" actualizado.')
            return redirect('lista_productos')

    return render(request, 'stock/editar_producto.html', {
        'producto': producto, 'categorias': CATEGORIA_CHOICES, 'marcas': MARCA_CHOICES
    })


@login_required
def actualizar_stock(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        tipo = request.POST.get('tipo')
        cantidad = int(request.POST.get('cantidad', 0))
        nota = request.POST.get('nota', '')
        stock_anterior = producto.stock_actual

        if tipo == 'entrada':
            producto.stock_actual += cantidad
        elif tipo == 'salida':
            if cantidad > producto.stock_actual:
                messages.error(request, 'No hay suficiente stock.')
                return redirect('lista_productos')
            producto.stock_actual -= cantidad
        elif tipo == 'ajuste':
            producto.stock_actual = cantidad

        producto.save()
        MovimientoStock.objects.create(
            producto=producto, tipo=tipo, cantidad=cantidad,
            stock_anterior=stock_anterior, stock_nuevo=producto.stock_actual, nota=nota
        )
        messages.success(request, f'Stock de "{producto}" actualizado: {stock_anterior} → {producto.stock_actual}')
        return redirect('lista_productos')

    return render(request, 'stock/actualizar_stock.html', {'producto': producto})


@login_required
def eliminar_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        nombre = str(producto)
        if producto.foto_blob_name:
            azure_storage.eliminar_imagen_producto(producto.foto_blob_name)
        producto.activo = False
        producto.save()
        messages.success(request, f'Producto "{nombre}" eliminado.')
        return redirect('lista_productos')
    return render(request, 'stock/confirmar_eliminar.html', {'producto': producto})


# ─── PREDICCIONES ─────────────────────────────────────────────────────
@login_required
def predicciones(request):
    productos = list(Producto.objects.filter(activo=True))
    datos = []
    for p in productos:
        promedio = p.promedio_ventas_diarias()
        dias = p.dias_hasta_agotamiento()
        fecha_est = p.fecha_agotamiento_estimada()

        if dias is None:
            urgencia = 'sin_datos'
        elif dias <= 1:
            urgencia = 'critico'
        elif dias <= 3:
            urgencia = 'alto'
        elif dias <= 7:
            urgencia = 'medio'
        else:
            urgencia = 'normal'

        ventas_recientes = VentaDiaria.objects.filter(producto=p).order_by('-fecha')[:7]

        datos.append({
            'producto': p,
            'promedio': promedio,
            'dias': dias,
            'fecha_estimada': fecha_est,
            'urgencia': urgencia,
            'ventas_recientes': ventas_recientes,
        })

    # Ordenar: primero los más urgentes
    orden = {'critico': 0, 'alto': 1, 'medio': 2, 'normal': 3, 'sin_datos': 4}
    datos.sort(key=lambda x: orden.get(x['urgencia'], 5))

    return render(request, 'stock/predicciones.html', {'datos': datos})


@login_required
def registrar_venta(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        fecha_str = request.POST.get('fecha')
        cantidad = int(request.POST.get('cantidad_vendida', 0))
        nota = request.POST.get('nota', '')

        fecha_obj = date.fromisoformat(fecha_str)

        venta, creada = VentaDiaria.objects.update_or_create(
            producto=producto,
            fecha=fecha_obj,
            defaults={'cantidad_vendida': cantidad, 'nota': nota}
        )

        # También registrar como salida en movimientos
        if creada and cantidad > 0:
            stock_anterior = producto.stock_actual
            nuevo_stock = max(0, producto.stock_actual - cantidad)
            MovimientoStock.objects.create(
                producto=producto, tipo='salida', cantidad=cantidad,
                stock_anterior=stock_anterior, stock_nuevo=nuevo_stock,
                nota=f'Venta registrada {fecha_obj}'
            )
            producto.stock_actual = nuevo_stock
            producto.save()

        accion = 'registrada' if creada else 'actualizada'
        messages.success(request, f'Venta {accion}: {cantidad} unidades de "{producto}" el {fecha_obj}')
        return redirect('predicciones')

    ultimas_ventas = VentaDiaria.objects.filter(producto=producto).order_by('-fecha')[:10]
    return render(request, 'stock/registrar_venta.html', {
        'producto': producto,
        'hoy': date.today().isoformat(),
        'ultimas_ventas': ultimas_ventas,
    })


# ─── HISTORIAL ────────────────────────────────────────────────────────
@login_required
def historial(request):
    movimientos = MovimientoStock.objects.select_related('producto').order_by('-fecha')[:50]
    return render(request, 'stock/historial.html', {'movimientos': movimientos})


# ─── GALERÍA / NAVEGACIÓN DEL BLOB STORAGE (Azure) ───────────────────
@login_required
def galeria_fotos(request):
    """
    Vista que cumple el criterio 'Navegación en el blobstore': permite
    recorrer, por producto, todas las imágenes guardadas en el contenedor
    privado de Azure, generando una URL temporal para cada una.
    """
    if not azure_storage.azure_configurado():
        messages.warning(request, 'Azure Storage no está configurado todavía (falta AZURE_STORAGE_CONNECTION_STRING en .env).')
        return render(request, 'stock/galeria_fotos.html', {'productos_con_foto': []})

    productos_con_foto = []
    for producto in Producto.objects.filter(activo=True, foto_blob_name__isnull=False).exclude(foto_blob_name=''):
        productos_con_foto.append({
            'producto': producto,
            'url': producto.foto_url(),
        })

    return render(request, 'stock/galeria_fotos.html', {'productos_con_foto': productos_con_foto})
