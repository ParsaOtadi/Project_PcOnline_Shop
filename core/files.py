from pathlib import Path, PurePosixPath

from django.core.files.storage import FileSystemStorage

from .models import AdvertisementImage


def delete_unreferenced_image(storage, name, using):
    """Delete only unreferenced ad images within their storage namespace."""
    if not name or '\\' in name or ':' in name or '\x00' in name:
        return
    path = PurePosixPath(name)
    if path.is_absolute() or len(path.parts) < 2 or path.parts[0] != 'ads':
        return
    if any(part in ('', '.', '..') for part in name.split('/')):
        return
    if AdvertisementImage.objects.using(using).filter(image=name).exists():
        return
    if isinstance(storage, FileSystemStorage):
        # Resolve symlinks as well as traversal before touching the filesystem.
        root = Path(storage.location).resolve()
        target = Path(storage.path(name)).resolve()
        if not target.is_relative_to(root):
            return
    storage.delete(name)
