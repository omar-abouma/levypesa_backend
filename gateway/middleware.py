# gateway/middleware.py
from django.utils.deprecation import MiddlewareMixin

class DisableCSRFForGatewayMiddleware(MiddlewareMixin):
    """
    Middleware hii inazima CSRF protection kwa API zote za gateway.
    Hii ni muhimu kwa sababu mifumo ya nje (merchants) haiwezi kuwa na CSRF token.
    """
    
    def process_request(self, request):
        # Angalia kama request inaanza na /api/gateway/
        if request.path.startswith('/api/gateway/'):
            # Zima CSRF kwa request hii
            setattr(request, '_dont_enforce_csrf_checks', True)