from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from core.models import Category, Product, Cart, CartItem, Order, OrderItem

class CartVerseAPITests(APITestCase):

    def setUp(self):
        # Create category
        self.category = Category.objects.create(
            name="Electronics",
            slug="electronics",
            description="Gadgets and devices"
        )
        
        # Create products
        self.product1 = Product.objects.create(
            category=self.category,
            name="Sleek Wireless Headphones",
            description="Premium noise cancelling headphones",
            price=2500.00,
            stock=10
        )
        self.product2 = Product.objects.create(
            category=self.category,
            name="Smart Fitness Tracker",
            description="Track your daily steps and workouts",
            price=1500.00,
            stock=5
        )

        # Create user
        self.user = User.objects.create_user(
            username="customer1",
            email="customer1@cartverse.com",
            password="password123"
        )
        self.cart = Cart.objects.create(user=self.user)

        # Retrieve JWT token for authenticated requests
        self.login_url = reverse('token_obtain_pair')
        response = self.client.post(self.login_url, {"username": "customer1", "password": "password123"}, format='json')
        self.access_token = response.data['access']
        self.refresh_token = response.data['refresh']

    def set_auth_header(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.access_token}')

    def test_user_registration(self):
        url = reverse('auth_register')
        payload = {
            "username": "newuser",
            "email": "newuser@cartverse.com",
            "password": "securepassword",
            "password_confirm": "securepassword"
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(username="newuser").exists())
        
        # Check if cart was automatically created
        new_user = User.objects.get(username="newuser")
        self.assertTrue(Cart.objects.filter(user=new_user).exists())

    def test_user_login(self):
        payload = {
            "username": "customer1",
            "password": "password123"
        }
        response = self.client.post(self.login_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

    def test_user_profile(self):
        url = reverse('auth_profile')
        # Unauthenticated request
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # Authenticated request
        self.set_auth_header()
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['username'], "customer1")

    def test_product_listing(self):
        url = reverse('product-list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_product_filtering_and_search(self):
        url = reverse('product-list')
        
        # Filter by category slug
        response = self.client.get(url, {'category': 'electronics'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

        # Search by keyword
        response = self.client.get(url, {'search': 'Headphones'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['name'], "Sleek Wireless Headphones")

    def test_cart_management(self):
        self.set_auth_header()
        url = reverse('cart_add_item')
        
        # Add item to cart
        payload = {
            "product": self.product1.id,
            "quantity": 2
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 1)
        
        # Add duplicate item to cart (should increment quantity instead of duplicate row)
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 1)
        
        item = CartItem.objects.get(cart=self.cart, product=self.product1)
        self.assertEqual(item.quantity, 4)

        # View cart totals
        view_url = reverse('cart_view')
        response = self.client.get(view_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(float(response.data['total_price']), 10000.00) # 4 * 2500

        # Update quantity
        update_url = reverse('cart_item_detail', args=[item.id])
        response = self.client.patch(update_url, {"quantity": 5}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 5)

        # Block over-ordering (more than stock)
        response = self.client.patch(update_url, {"quantity": 100}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Remove item from cart
        response = self.client.delete(update_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 0)

    def test_checkout_and_stock_logic(self):
        self.set_auth_header()
        
        # Manually create cart items
        CartItem.objects.create(cart=self.cart, product=self.product1, quantity=3)
        CartItem.objects.create(cart=self.cart, product=self.product2, quantity=2)

        # Check initial stock
        self.assertEqual(self.product1.stock, 10)
        self.assertEqual(self.product2.stock, 5)

        # Checkout
        url = reverse('order-list')
        response = self.client.post(url, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'pending')
        
        # Cart should be cleared after checkout
        self.assertEqual(CartItem.objects.filter(cart=self.cart).count(), 0)
        
        order_id = response.data['id']
        order = Order.objects.get(id=order_id)
        self.assertEqual(order.items.count(), 2)

        # Stock should NOT be deducted when order is just 'pending'
        self.product1.refresh_from_db()
        self.product2.refresh_from_db()
        self.assertEqual(self.product1.stock, 10)
        self.assertEqual(self.product2.stock, 5)

        # Promote user to staff to allow changing order status to 'confirmed'
        self.user.is_staff = True
        self.user.save()
        
        update_url = reverse('order-detail', args=[order.id])
        response = self.client.patch(update_url, {"status": "confirmed"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Verify stock is now deducted
        self.product1.refresh_from_db()
        self.product2.refresh_from_db()
        self.assertEqual(self.product1.stock, 7) # 10 - 3
        self.assertEqual(self.product2.stock, 3) # 5 - 2

        # Cancel the order, verifying stock is restored
        cancel_url = reverse('order-cancel', args=[order.id])
        response = self.client.post(cancel_url, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.product1.refresh_from_db()
        self.product2.refresh_from_db()
        self.assertEqual(self.product1.stock, 10)
        self.assertEqual(self.product2.stock, 5)
