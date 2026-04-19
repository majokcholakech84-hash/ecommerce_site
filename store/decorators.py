from django.contrib.auth.decorators import user_passes_test

def admin_required(function=None):
    actual_decorator = user_passes_test(
        lambda user: user.is_superuser,
        login_url='home',
        redirect_field_name=None
    )
    if function:
        return actual_decorator(function)
    return actual_decorator