from .models import Category

def cart_count(request):
    """Get cart count for the current user/session"""
    from .views import get_cart
    
    if request.user.is_authenticated:
        cart = get_cart(request)
        return {'cart_count': cart.get_item_count()}
    return {'cart_count': 0}

def categories(request):
    """Get all categories for the navbar"""
    categories = Category.objects.all()
    return {'categories': categories}