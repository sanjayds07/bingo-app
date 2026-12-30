from django.views.decorators.cache import never_cache
from django.conf import settings
from django.http import HttpResponse


@never_cache
def serve_react_app(request):
    """
    Serve the main React application entrypoint index.html
    from the frontend production build.
    """
    index_path = settings.BASE_DIR.parent / 'Bingo-frontemd' / 'dist' / 'index.html'
    try:
        with open(index_path, 'r', encoding='utf-8') as f:
            return HttpResponse(f.read())
    except FileNotFoundError:
        return HttpResponse(
            "Frontend build not found. Please run 'npm run build' in the frontend folder.",
            status=404
        )
