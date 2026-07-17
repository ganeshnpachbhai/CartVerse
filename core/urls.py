from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from core.views import (
    RegisterView, UserProfileView, LogoutView,
    CategoryViewSet, ProductViewSet, CartViewSet, CartItemDetailView, OrderViewSet
)

router = DefaultRouter()
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'products', ProductViewSet, basename='product')
router.register(r'orders', OrderViewSet, basename='order')

urlpatterns = [
    # Auth endpoints
    path('auth/register/', RegisterView.as_view(), name='auth_register'),
    path('auth/me/', UserProfileView.as_view(), name='auth_profile'),
    path('auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/logout/', LogoutView.as_view(), name='auth_logout'),

    # Cart endpoints
    path('cart/', CartViewSet.as_view({'get': 'list'}), name='cart_view'),
    path('cart/add_item/', CartViewSet.as_view({'post': 'add_item'}), name='cart_add_item'),
    path('cart/clear/', CartViewSet.as_view({'post': 'clear'}), name='cart_clear'),
    path('cart/items/<int:pk>/', CartItemDetailView.as_view(), name='cart_item_detail'),

    # Category, Product, Order ViewSets
    path('', include(router.urls)),
]
