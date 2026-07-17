from django.contrib.auth.models import User
from django.db import transaction
from django.core.exceptions import ValidationError
from rest_framework import viewsets, permissions, status, generics
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny, BasePermission, SAFE_METHODS
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Category, Product, Cart, CartItem, Order, OrderItem
from core.serializers import (
    UserRegisterSerializer, UserSerializer, CategorySerializer, ProductSerializer,
    CartSerializer, CartItemSerializer, CartItemWriteSerializer, OrderSerializer
)

class IsAdminOrReadOnly(BasePermission):
    """
    Custom permission to allow read-only access to anyone,
    but write access (POST, PUT, PATCH, DELETE) only to staff/admin users.
    """
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return request.user and request.user.is_staff


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    permission_classes = [AllowAny]
    serializer_class = UserRegisterSerializer


class UserProfileView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh")
            if not refresh_token:
                return Response({"detail": "Refresh token is required."}, status=status.HTTP_400_BAD_REQUEST)
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"detail": "Invalid token or token already blacklisted."}, status=status.HTTP_400_BAD_REQUEST)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdminOrReadOnly]
    lookup_field = 'slug'


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsAdminOrReadOnly]

    def get_queryset(self):
        queryset = Product.objects.select_related('category').all()
        category_slug = self.request.query_params.get('category')
        search_query = self.request.query_params.get('search')

        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        if search_query:
            queryset = queryset.filter(name__icontains=search_query)
        return queryset


class CartViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def get_cart(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        return cart

    # GET /api/cart/
    def list(self, request):
        cart = self.get_cart(request)
        serializer = CartSerializer(cart)
        return Response(serializer.data)

    # POST /api/cart/add_item/
    @action(detail=False, methods=['post'])
    def add_item(self, request):
        cart = self.get_cart(request)
        serializer = CartItemWriteSerializer(data=request.data, context={'cart': cart})
        if serializer.is_valid():
            cart_item = serializer.save()
            return Response(CartItemSerializer(cart_item).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # POST /api/cart/clear/
    @action(detail=False, methods=['post'])
    def clear(self, request):
        cart = self.get_cart(request)
        cart.items.all().delete()
        return Response({"detail": "Cart cleared successfully."}, status=status.HTTP_204_NO_CONTENT)


class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get_item(self, request, pk):
        try:
            return CartItem.objects.get(pk=pk, cart__user=request.user)
        except CartItem.DoesNotExist:
            return None

    # PATCH /api/cart/items/<pk>/
    def patch(self, request, pk):
        cart_item = self.get_item(request, pk)
        if not cart_item:
            return Response({"detail": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)

        quantity = request.data.get('quantity')
        if quantity is None:
            return Response({"quantity": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            quantity = int(quantity)
            if quantity <= 0:
                raise ValueError()
        except ValueError:
            return Response({"quantity": "Quantity must be a positive integer."}, status=status.HTTP_400_BAD_REQUEST)

        if quantity > cart_item.product.stock:
            return Response({"quantity": f"Cannot update quantity to {quantity}. Only {cart_item.product.stock} items left in stock."}, status=status.HTTP_400_BAD_REQUEST)

        cart_item.quantity = quantity
        cart_item.save()
        return Response(CartItemSerializer(cart_item).data)

    # DELETE /api/cart/items/<pk>/
    def delete(self, request, pk):
        cart_item = self.get_item(request, pk)
        if not cart_item:
            return Response({"detail": "Cart item not found."}, status=status.HTTP_404_NOT_FOUND)

        cart_item.delete()
        return Response({"detail": "Item removed from cart."}, status=status.HTTP_204_NO_CONTENT)


class OrderViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        # Admins can view all orders, users can only view their own
        if self.request.user.is_staff:
            return Order.objects.all()
        return Order.objects.filter(user=self.request.user)

    # POST /api/orders/ (Check out user's cart)
    def create(self, request, *args, **kwargs):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        if not cart.items.exists():
            return Response({"detail": "Cart is empty."}, status=status.HTTP_400_BAD_REQUEST)

        # Stock check before order creation
        for item in cart.items.all():
            if item.quantity > item.product.stock:
                return Response(
                    {"detail": f"Insufficient stock for '{item.product.name}'. Available: {item.product.stock}, in cart: {item.quantity}."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        try:
            with transaction.atomic():
                # Create order with pending status
                order = Order.objects.create(user=request.user, status='pending')
                for item in cart.items.all():
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        quantity=item.quantity,
                        price_at_purchase=item.product.price
                    )
                # Clear user's cart
                cart.items.all().delete()
        except Exception as e:
            return Response({"detail": f"An error occurred during checkout: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(order)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    # PUT/PATCH updates: only staff/admin should be allowed to change status, except users can cancel their pending orders
    def update(self, request, *args, **kwargs):
        instance = self.get_object()

        # If user is not staff, they can only transition status to 'cancelled'
        if not request.user.is_staff:
            new_status = request.data.get('status')
            if new_status != 'cancelled' or len(request.data) > 1:
                return Response({"detail": "You do not have permission to modify this order other than cancelling it."}, status=status.HTTP_403_FORBIDDEN)

            if instance.status in ['cancelled', 'delivered']:
                return Response({"detail": f"Cannot cancel an order that is already '{instance.status}'."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            return super().update(request, *args, **kwargs)
        except ValidationError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    # POST /api/orders/<id>/cancel/ (Custom endpoint to cancel order)
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        order = self.get_object()

        # Allow user to cancel if they own it, or admin
        if not request.user.is_staff and order.user != request.user:
            return Response({"detail": "You do not have permission to perform this action."}, status=status.HTTP_403_FORBIDDEN)

        if order.status in ['cancelled', 'delivered']:
            return Response({"detail": f"Cannot cancel an order that is already '{order.status}'."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            order.status = 'cancelled'
            order.save()
        except ValidationError as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        serializer = self.get_serializer(order)
        return Response(serializer.data, status=status.HTTP_200_OK)
