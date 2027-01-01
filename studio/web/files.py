"""Sends a file to the browser, from the folder or from the store for large files."""
from django.http import FileResponse, Http404

from .. import storage


def send(folder, name, content_type, filename=None, download=False):
    try:
        file, size = storage.open_file(folder, name)
    except FileNotFoundError:
        raise Http404 from None
    r = FileResponse(file, content_type=content_type, filename=filename or name, as_attachment=download)
    r["Content-Length"] = size
    return r
