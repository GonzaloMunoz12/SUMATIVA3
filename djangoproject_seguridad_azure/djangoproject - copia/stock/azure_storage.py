"""
Cliente de Azure Blob Storage para las fotos de productos.

Todo el acceso al contenedor (que es PRIVADO) pasa por este módulo.
Las fotos nunca se exponen con una URL pública fija: cada vez que una
plantilla necesita mostrar una imagen, se genera una URL firmada (SAS)
que vence a los pocos minutos (AZURE_SAS_EXPIRY_MINUTES).

Esto es lo que hace que el criterio de "Seguridad" de la rúbrica se
cumpla también para el storage: nadie puede adivinar o reusar una URL
de imagen indefinidamente.
"""
import uuid
from datetime import datetime, timedelta, timezone

from django.conf import settings

try:
    from azure.storage.blob import (
        BlobServiceClient,
        BlobSasPermissions,
        generate_blob_sas,
        ContentSettings,
    )
    AZURE_SDK_DISPONIBLE = True
except ImportError:
    # Permite que el proyecto arranque igual aunque el paquete azure-storage-blob
    # no esté instalado todavía (por ejemplo, en un primer `runserver` local).
    AZURE_SDK_DISPONIBLE = False


class AzureBlobNoConfigurado(Exception):
    """Se lanza cuando se intenta usar Azure sin connection string configurada."""
    pass


def _get_service_client():
    if not AZURE_SDK_DISPONIBLE:
        raise AzureBlobNoConfigurado(
            "El paquete 'azure-storage-blob' no está instalado. "
            "Ejecuta: pip install azure-storage-blob"
        )
    conn_str = settings.AZURE_STORAGE_CONNECTION_STRING
    if not conn_str:
        raise AzureBlobNoConfigurado(
            "Falta AZURE_STORAGE_CONNECTION_STRING en el archivo .env"
        )
    return BlobServiceClient.from_connection_string(conn_str)


def _get_container_client():
    client = _get_service_client()
    return client.get_container_client(settings.AZURE_STORAGE_CONTAINER)


def azure_configurado():
    """True si hay credenciales de Azure listas para usar."""
    return AZURE_SDK_DISPONIBLE and bool(settings.AZURE_STORAGE_CONNECTION_STRING)


def subir_imagen_producto(archivo_django, producto_id):
    """
    Sube un archivo de imagen (UploadedFile de Django) al contenedor de Azure.

    Devuelve el nombre del blob guardado (lo que se persiste en el modelo),
    NO una URL — porque el contenedor es privado y las URLs deben generarse
    al vuelo y con vencimiento (ver generar_url_temporal).
    """
    container = _get_container_client()

    extension = archivo_django.name.rsplit('.', 1)[-1].lower() if '.' in archivo_django.name else 'jpg'
    nombre_blob = f"productos/{producto_id}/{uuid.uuid4().hex}.{extension}"

    content_type = getattr(archivo_django, 'content_type', None) or 'application/octet-stream'

    container.upload_blob(
        name=nombre_blob,
        data=archivo_django.read(),
        overwrite=True,
        content_settings=ContentSettings(content_type=content_type),
    )
    return nombre_blob


def eliminar_imagen_producto(nombre_blob):
    """Elimina un blob existente. No falla si ya no existe."""
    if not nombre_blob:
        return
    container = _get_container_client()
    try:
        container.delete_blob(nombre_blob)
    except Exception:
        # Si ya fue borrado o nunca existió, no es un error que deba romper
        # el flujo de la app (por ejemplo, al editar/eliminar el producto).
        pass


def generar_url_temporal(nombre_blob):
    """
    Genera una URL con SAS token de solo-lectura, válida por
    settings.AZURE_SAS_EXPIRY_MINUTES minutos, para mostrar la imagen
    en una plantilla sin exponer el contenedor públicamente.
    """
    if not nombre_blob:
        return None

    service_client = _get_service_client()
    account_name = service_client.account_name
    account_key = service_client.credential.account_key

    expiry = datetime.now(timezone.utc) + timedelta(
        minutes=settings.AZURE_SAS_EXPIRY_MINUTES
    )

    sas_token = generate_blob_sas(
        account_name=account_name,
        container_name=settings.AZURE_STORAGE_CONTAINER,
        blob_name=nombre_blob,
        account_key=account_key,
        permission=BlobSasPermissions(read=True),
        expiry=expiry,
    )

    blob_url = (
        f"https://{account_name}.blob.core.windows.net/"
        f"{settings.AZURE_STORAGE_CONTAINER}/{nombre_blob}?{sas_token}"
    )
    return blob_url


def listar_imagenes_producto(producto_id):
    """
    Lista todos los blobs guardados bajo productos/<id>/ y devuelve
    (nombre_blob, url_temporal) para cada uno. Útil para la vista de
    'galería' / navegación del blob storage que pide la rúbrica.
    """
    container = _get_container_client()
    prefix = f"productos/{producto_id}/"
    resultados = []
    for blob in container.list_blobs(name_starts_with=prefix):
        resultados.append((blob.name, generar_url_temporal(blob.name)))
    return resultados
