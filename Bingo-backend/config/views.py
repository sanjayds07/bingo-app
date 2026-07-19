import os
from django.conf import settings
from django.http import HttpResponse


def serve_react_app(request):
    """
    Serve the main React application entrypoint index.html
    from the frontend production build.
    """
    index_path = os.path.join(settings.BASE_DIR, '../Bingo-frontemd/dist/index.html')
    try:
        with open(index_path, 'r', encoding='utf-8') as f:
            return HttpResponse(f.read())
    except FileNotFoundError:
        return HttpResponse(
            "Frontend build not found. Please run 'npm run build' in the frontend folder.",
            status=404
        )
