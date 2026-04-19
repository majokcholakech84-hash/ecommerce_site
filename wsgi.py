import os
import sys

path = '/home/yourusername/ecommerce_site'
if path not in sys.path:
    sys.path.append(path)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ecommerce.production_settings')

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()