from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from datetime import timezone
from django.db import transaction
from faker import Faker
import random
from core.models import Category, Product, Cart, CartItem, Order, OrderItem

class Command(BaseCommand):
    help = 'Populates the database with realistic demo data using Faker.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Starting CartVerse database seeding..."))
        # en_IN locale for Indian context names and address features
        fake = Faker('en_IN')

        try:
            with transaction.atomic():
                self.stdout.write("Clearing existing data...")
                OrderItem.objects.all().delete()
                Order.objects.all().delete()
                CartItem.objects.all().delete()
                Cart.objects.all().delete()
                Product.objects.all().delete()
                Category.objects.all().delete()
                User.objects.all().delete()

                # 1. Create Categories
                self.stdout.write("Creating categories...")
                category_names = ['Electronics', 'Apparel', 'Home & Kitchen', 'Books', 'Beauty', 'Sports']
                categories = []
                for name in category_names:
                    slug = name.lower().replace(' & ', '-').replace(' ', '-')
                    category = Category.objects.create(
                        name=name,
                        slug=slug,
                        description=fake.sentence(nb_words=12)
                    )
                    categories.append(category)

                # 2. Create Users
                self.stdout.write("Creating users...")
                users = []
                
                # Admin & Staff accounts
                admin_user = User.objects.create_user(
                    username='admin',
                    email='admin@cartverse.com',
                    password='adminpassword',
                    is_staff=True,
                    is_superuser=True
                )
                users.append(admin_user)
                
                staff_user = User.objects.create_user(
                    username='staff',
                    email='staff@cartverse.com',
                    password='staffpassword',
                    is_staff=True
                )
                users.append(staff_user)

                # 13 regular users (totalling 15)
                for i in range(13):
                    username = fake.user_name()
                    if User.objects.filter(username=username).exists():
                        username = f"{username}_{i}"
                    
                    user = User.objects.create_user(
                        username=username,
                        email=fake.email(),
                        password='password123'
                    )
                    users.append(user)

                # Ensure every user has a cart
                for user in users:
                    Cart.objects.get_or_create(user=user)

                # 3. Create Products
                self.stdout.write("Creating products...")
                products = []
                product_adjectives = ['Sleek', 'Premium', 'Ergonomic', 'Wireless', 'Smart', 'Classic', 'Eco-friendly', 'Portable', 'Durable', 'Modern', 'Compact', 'Stylish']
                product_nouns = {
                    'Electronics': ['Headphones', 'Smartwatch', 'Power Bank', 'Bluetooth Speaker', 'Charger', 'Keyboard', 'Mouse', 'Monitor', 'Earbuds', 'Laptop Stand'],
                    'Apparel': ['T-Shirt', 'Hoodie', 'Jeans', 'Jacket', 'Sneakers', 'Socks', 'Cap', 'Scarf', 'Trousers', 'Belts'],
                    'Home & Kitchen': ['Blender', 'Coffee Maker', 'Air Fryer', 'Knife Set', 'Pan', 'Vacuum Cleaner', 'Mug', 'Cushion', 'Electric Kettle', 'Toaster'],
                    'Books': ['Novel', 'Biography', 'Self-Help Book', 'Textbook', 'Cookbook', 'Comic Book', 'Sci-Fi Novel', 'History Book', 'Mystery Novel', 'Poetry Collection'],
                    'Beauty': ['Moisturizer', 'Sunscreen', 'Lip Balm', 'Perfume', 'Face Wash', 'Shampoo', 'Serum', 'Face Mask', 'Hair Conditioner', 'Hand Cream'],
                    'Sports': ['Yoga Mat', 'Dumbbell', 'Water Bottle', 'Gym Bag', 'Running Shoes', 'Resistance Band', 'Jump Rope', 'Tennis Racket', 'Cricket Bat', 'Football']
                }

                for i in range(50):
                    category = random.choice(categories)
                    adj = random.choice(product_adjectives)
                    noun = random.choice(product_nouns.get(category.name, ['Item']))
                    product_name = f"{adj} {noun} {i+1}"
                    
                    price = fake.random_int(min=100, max=50000)  # Price in INR
                    stock = fake.random_int(min=0, max=200)
                    image_url = f"https://picsum.photos/640/480?random={i}"
                    
                    product = Product.objects.create(
                        category=category,
                        name=product_name,
                        description=fake.paragraph(nb_sentences=3),
                        price=price,
                        stock=stock,
                        image=image_url
                    )
                    products.append(product)

                # 4. Populate Carts for random users
                self.stdout.write("Populating active carts for some users...")
                cart_users = random.sample(users[2:], min(len(users)-2, 6))
                cart_items_count = 0
                for user in cart_users:
                    cart = user.cart
                    sampled_products = random.sample(products, random.randint(1, 3))
                    for product in sampled_products:
                        if product.stock > 0:
                            quantity = random.randint(1, min(5, product.stock))
                            CartItem.objects.create(
                                cart=cart,
                                product=product,
                                quantity=quantity
                            )
                            cart_items_count += 1

                # 5. Create Historical Orders
                self.stdout.write("Creating historical orders...")
                statuses = ['pending', 'confirmed', 'shipped', 'delivered', 'cancelled']
                order_items_count = 0
                
                for i in range(20):
                    order_user = random.choice(users)
                    status = random.choice(statuses)
                    created_at = fake.date_time_between(start_date='-90d', end_date='now', tzinfo=timezone.utc)
                    
                    order = Order(
                        user=order_user,
                        status=status
                    )
                    # Mark order as seeding to bypass the stock modification/check
                    order._seeding = True
                    order.save()
                    
                    # Force set past date
                    Order.objects.filter(pk=order.pk).update(created_at=created_at)
                    
                    sampled_products = random.sample(products, random.randint(1, 4))
                    for product in sampled_products:
                        qty = random.randint(1, 3)
                        OrderItem.objects.create(
                            order=order,
                            product=product,
                            quantity=qty,
                            price_at_purchase=product.price
                        )
                        order_items_count += 1

            self.stdout.write(self.style.SUCCESS("\nSeeding completed successfully!"))
            self.stdout.write(self.style.SUCCESS(f"Created {len(users)} users (1 admin, 1 staff, 13 customers)."))
            self.stdout.write(self.style.SUCCESS(f"Created {len(categories)} categories ({', '.join(category_names)})."))
            self.stdout.write(self.style.SUCCESS(f"Created {len(products)} products with random pricing/stock levels."))
            self.stdout.write(self.style.SUCCESS(f"Seeded {cart_items_count} items across {len(cart_users)} active shopping carts."))
            self.stdout.write(self.style.SUCCESS(f"Generated 20 historical orders containing a total of {order_items_count} order line items."))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Seeding failed: {str(e)}"))
