from .models import Product, Category, Cart, CartItem, Order, OrderItem, DiscountCode, Rating, Newsletter, FlashSale
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, Sum, Avg, Count
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from .models import (
    Product, Category, Cart, CartItem, Order, OrderItem, 
    DiscountCode, Rating, Newsletter, FlashSale, Wishlist
)
from .forms import UserRegistrationForm, CheckoutForm, RatingForm, NewsletterForm
from .decorators import admin_required
import json
import stripe
from django.contrib.auth.models import User

def home(request):
    products = Product.objects.filter(is_active=True)[:12]
    categories = Category.objects.all()
    
    # Flash sale - wrap in try/except
    current_sale = None
    flash_products = []
    try:
        current_sale = FlashSale.objects.filter(
            is_active=True,
            start_date__lte=timezone.now(),
            end_date__gte=timezone.now()
        ).first()
        
        if current_sale:
            flash_products = current_sale.products.filter(is_active=True)[:4]
            for product in flash_products:
                product.flash_price = product.price * (1 - current_sale.discount_percentage / 100)
    except:
        pass  # If FlashSale table doesn't exist yet
    
    context = {
        'products': products,
        'categories': categories,
        'flash_sale': current_sale,
        'flash_products': flash_products,
    }
    return render(request, 'store/home.html', context)

stripe.api_key = settings.STRIPE_SECRET_KEY
def get_recommendations(product, limit=4):
    """Get product recommendations based on category and purchase history"""
    # Get products from same category
    recommendations = Product.objects.filter(
        category=product.category,
        is_active=True
    ).exclude(id=product.id)[:limit]
    
    # If not enough, add bestsellers
    if recommendations.count() < limit:
        bestsellers = Product.objects.filter(
            is_active=True
        ).exclude(id=product.id).exclude(id__in=recommendations)[:limit - recommendations.count()]
        recommendations = list(recommendations) + list(bestsellers)
    
    return recommendations
def get_cart(request):
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart

    

def home(request):
    products = Product.objects.filter(is_active=True)[:12]
    categories = Category.objects.all()
    context = {
        'products': products,
        'categories': categories,
    }
    return render(request, 'store/home.html', context)
def product_detail(request, slug):
    product = get_object_or_404(Product, slug=slug, is_active=True)
    related_products = get_recommendations(product, 4)
    # ... rest of code
    # Rating form
    if request.method == 'POST' and request.user.is_authenticated:
        form = RatingForm(request.POST)
        if form.is_valid():
            rating = form.save(commit=False)
            rating.product = product
            rating.user = request.user
            rating.save()
            messages.success(request, 'Thank you for your rating!')
            return redirect('product_detail', slug=product.slug)
    else:
        form = RatingForm()
    
    user_rating = None
    if request.user.is_authenticated:
        user_rating = Rating.objects.filter(product=product, user=request.user).first()
    
    context = {
        'product': product,
        'related_products': related_products,
        'form': form,
        'user_rating': user_rating,
        'ratings': product.ratings.all().order_by('-created_at')[:10],
    }
    return render(request, 'store/product_detail.html', context)

def category_products(request, slug):
    category = get_object_or_404(Category, slug=slug)
    products = Product.objects.filter(category=category, is_active=True)
    
    # Filtering
    min_price = request.GET.get('min_price')
    max_price = request.GET.get('max_price')
    rating_filter = request.GET.get('rating')
    sort_by = request.GET.get('sort')
    
    if min_price:
        products = products.filter(price__gte=min_price)
    if max_price:
        products = products.filter(price__lte=max_price)
    if rating_filter:
        products = products.annotate(avg_rating=Avg('ratings__rating')).filter(avg_rating__gte=rating_filter)
    if sort_by == 'price_low':
        products = products.order_by('price')
    elif sort_by == 'price_high':
        products = products.order_by('-price')
    elif sort_by == 'newest':
        products = products.order_by('-created_at')
    
    context = {
        'category': category,
        'products': products,
        'min_price': min_price,
        'max_price': max_price,
        'rating_filter': rating_filter,
        'sort_by': sort_by,
    }
    return render(request, 'store/category_products.html', context)

def search(request):
    query = request.GET.get('q', '')
    category = request.GET.get('category', '')
    min_price = request.GET.get('min_price', '')
    max_price = request.GET.get('max_price', '')
    sort_by = request.GET.get('sort', '')
    
    products = Product.objects.filter(is_active=True)
    
    if query:
        products = products.filter(
            Q(name__icontains=query) | 
            Q(description__icontains=query) |
            Q(category__name__icontains=query)
        )
    
    if category:
        products = products.filter(category__slug=category)
    
    if min_price:
        products = products.filter(price__gte=min_price)
    
    if max_price:
        products = products.filter(price__lte=max_price)
    
    if sort_by == 'price_low':
        products = products.order_by('price')
    elif sort_by == 'price_high':
        products = products.order_by('-price')
    elif sort_by == 'newest':
        products = products.order_by('-created_at')
    elif sort_by == 'popular':
        products = products.annotate(rating_count=Count('ratings')).order_by('-rating_count')
    
    categories = Category.objects.all()
    
    context = {
        'products': products,
        'query': query,
        'selected_category': category,
        'min_price': min_price,
        'max_price': max_price,
        'sort_by': sort_by,
        'categories': categories,
        'product_count': products.count()
    }
    return render(request, 'store/search.html', context)
    
@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    cart = get_cart(request)
    
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': 1}
    )
    
    if not created:
        if cart_item.quantity < product.stock:
            cart_item.quantity += 1
            cart_item.save()
        else:
            return JsonResponse({'error': 'Insufficient stock'}, status=400)
    
    return JsonResponse({
        'success': True,
        'cart_count': cart.get_item_count(),
        'message': f'{product.name} added to cart'
    })

@require_POST
def update_cart(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart=get_cart(request))
    data = json.loads(request.body)
    quantity = int(data.get('quantity', 1))
    
    if quantity > 0 and quantity <= cart_item.product.stock:
        cart_item.quantity = quantity
        cart_item.save()
        cart = cart_item.cart
        return JsonResponse({
            'success': True,
            'item_total': float(cart_item.get_total()),
            'cart_total': float(cart.get_total()),
            'cart_count': cart.get_item_count()
        })
    return JsonResponse({'error': 'Invalid quantity'}, status=400)

@require_POST
def remove_from_cart(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, cart=get_cart(request))
    cart = cart_item.cart
    cart_item.delete()
    
    return JsonResponse({
        'success': True,
        'cart_total': float(cart.get_total()),
        'cart_count': cart.get_item_count()
    })

def cart_detail(request):
    cart = get_cart(request)
    context = {'cart': cart}
    return render(request, 'store/cart.html', context)

@login_required
def checkout(request):
    cart = get_cart(request)
    
    if cart.get_item_count() == 0:
        messages.error(request, 'Your cart is empty')
        return redirect('cart')
    
    discount = None
    discount_amount = 0
    cart_total = cart.get_total()
    final_total = cart_total
    
    # Handle discount code
    if request.method == 'POST' and 'apply_discount' in request.POST:
        discount_code = request.POST.get('discount_code')
        if discount_code:
            try:
                discount = DiscountCode.objects.get(code=discount_code.upper())
                if discount.is_valid(cart_total):
                    final_total = discount.apply_discount(cart_total)
                    discount_amount = cart_total - final_total
                    messages.success(request, f'Discount applied! You saved ${discount_amount:.2f}')
                else:
                    messages.error(request, 'Invalid or expired discount code')
            except DiscountCode.DoesNotExist:
                messages.error(request, 'Invalid discount code')
    
    if request.method == 'POST' and 'place_order' in request.POST:
        form = CheckoutForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.user = request.user
            order.total_amount = final_total
            order.discount_amount = discount_amount
            if discount:
                order.discount_code = discount.code
                discount.used_count += 1
                discount.save()
            order.save()
            
            # Create order items
            for cart_item in cart.items.all():
                OrderItem.objects.create(
                    order=order,
                    product=cart_item.product,
                    quantity=cart_item.quantity,
                    price=cart_item.product.price
                )
                cart_item.product.stock -= cart_item.quantity
                cart_item.product.save()
            
            # Send order confirmation email
            try:
                subject = f'Order Confirmation - {order.order_number}'
                message = f"""
                Hello {order.first_name},

                Thank you for your order!

                Order Number: {order.order_number}
                Total Amount: ${order.total_amount}
                Status: {order.get_status_display()}

                We'll notify you when your order ships.

                Track your order: http://{request.get_host()}/track/{order.order_number}/

                Thank you for shopping with us!

                E-Store Team
                """
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [order.email],
                    fail_silently=True,
                )
            except:
                pass  # Don't fail if email doesn't send
            
            # Create Stripe payment intent
            try:
                intent = stripe.PaymentIntent.create(
                    amount=int(final_total * 100),
                    currency='usd',
                    metadata={'order_id': order.id}
                )
                order.payment_intent_id = intent.id
                order.save()
                
                cart.items.all().delete()
                
                return render(request, 'store/checkout.html', {
                    'order': order,
                    'client_secret': intent.client_secret,
                    'stripe_public_key': settings.STRIPE_PUBLIC_KEY,
                    'cart': cart,
                    'discount': discount,
                    'discount_amount': discount_amount,
                    'final_total': final_total
                })
            except Exception as e:
                order.delete()
                messages.error(request, f'Payment error: {str(e)}')
                return redirect('checkout')
    else:
        form = CheckoutForm(initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })
    
    context = {
        'form': form,
        'cart': cart,
        'cart_total': cart_total,
        'final_total': final_total,
        'discount_amount': discount_amount,
        'discount': discount,
        'stripe_public_key': settings.STRIPE_PUBLIC_KEY
    }
    return render(request, 'store/checkout.html', context)

def payment_success(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'store/order_confirmation.html', {'order': order})

def track_order(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    status_steps = ['pending', 'processing', 'shipped', 'delivered']
    current_step = status_steps.index(order.status) if order.status in status_steps else 0
    
    context = {
        'order': order,
        'status_steps': status_steps,
        'current_step': current_step,
        'progress_percentage': ((current_step + 1) / len(status_steps)) * 100
    }
    return render(request, 'store/track_order.html', context)

def register(request):
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Registration successful!')
            return redirect('home')
    else:
        form = UserRegistrationForm()
    return render(request, 'store/register.html', {'form': form})

@login_required
def profile(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')
    context = {'orders': orders}
    return render(request, 'store/profile.html', context)

@login_required
@admin_required
def admin_dashboard(request):
    from django.db.models import Sum
    
    total_orders = Order.objects.count()
    total_revenue = Order.objects.filter(status='delivered').aggregate(sum=Sum('total_amount'))['sum'] or 0
    total_products = Product.objects.count()
    total_users = User.objects.count()
    
    recent_orders = Order.objects.all().order_by('-created_at')[:10]
    low_stock_products = Product.objects.filter(stock__lt=10)
    
    context = {
        'total_orders': total_orders,
        'total_revenue': total_revenue,
        'total_products': total_products,
        'total_users': total_users,
        'recent_orders': recent_orders,
        'low_stock_products': low_stock_products,
    }
    return render(request, 'store/admin_dashboard.html', context)

def newsletter_subscribe(request):
    if request.method == 'POST':
        form = NewsletterForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            newsletter, created = Newsletter.objects.get_or_create(
                email=email,
                defaults={'is_active': True}
            )
            
            if created:
                try:
                    subject = 'Welcome to Majok E-Store Newsletter!'
                    message = f"""
Welcome to Majok E-Store!

Thank you for subscribing to our newsletter. You'll now receive:
- Exclusive offers and discounts
- New product announcements
- Special promotions

Visit our store: http://{request.get_host()}/

Use code: WELCOME10 for 10% off your first order!

Best regards,
Majok E-Store Team
"""
                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        [email],
                        fail_silently=True,
                    )
                    messages.success(request, 'Successfully subscribed! Welcome email sent.')
                except:
                    messages.success(request, 'Successfully subscribed!')
            else:
                messages.info(request, 'You are already subscribed!')
        else:
            messages.error(request, 'Invalid email address')
    return redirect(request.META.get('HTTP_REFERER', 'home'))

def share_product(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    # Make sure product has get_absolute_url method
    if not hasattr(product, 'get_absolute_url'):
        from django.urls import reverse
        product.get_absolute_url = lambda: reverse('product_detail', args=[product.slug])
    share_url = request.build_absolute_uri(product.get_absolute_url())
    context = {
        'product': product,
        'share_url': share_url,
    }
    return render(request, 'store/share_product.html', context)

    from .models import FlashSale

def home(request):
    products = Product.objects.filter(is_active=True)[:12]
    categories = Category.objects.all()
    current_sale = FlashSale.objects.filter(
        is_active=True,
        start_date__lte=timezone.now(),
        end_date__gte=timezone.now()
    ).first()
    
    flash_products = []
    if current_sale:
        flash_products = current_sale.products.filter(is_active=True)[:4]
        for product in flash_products:
            product.flash_price = product.price * (1 - current_sale.discount_percentage / 100)
    
    context = {
        'products': products,
        'categories': categories,
        'flash_sale': current_sale,
        'flash_products': flash_products,
    }
    return render(request, 'store/home.html', context)
    