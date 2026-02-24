from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('wallet.urls')),        # Your existing LevyPesa API
    path('api/gateway/', include('gateway.urls')),  # New Gateway API
]