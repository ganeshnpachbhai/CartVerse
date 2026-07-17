from django.db import models, transaction
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

class Category(models.Model):
    name = models.CharField(max_length=255, db_index=True)
    slug = models.SlugField(max_length=255, unique=True, db_index=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ['name']

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)  # Price in Rupees/units
    stock = models.PositiveIntegerField(default=0)
    image = models.URLField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='cart')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Cart of {self.user.username}"

    @property
    def total_price(self):
        return sum(item.subtotal for item in self.items.all())


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='cart_items')
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['cart', 'product'], name='unique_cart_product')
        ]

    def __str__(self):
        return f"{self.quantity} x {self.product.name} in {self.cart}"

    @property
    def subtotal(self):
        return self.product.price * self.quantity

    def clean(self):
        if self.quantity > self.product.stock:
            raise ValidationError(f"Cannot add {self.quantity} items. Only {self.product.stock} items left in stock.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order #{self.id} by {self.user.username} ({self.status})"

    @property
    def total_price(self):
        return sum(item.subtotal for item in self.items.all())

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            # Fetch current DB state to check status transitions
            old_status = Order.objects.get(pk=self.pk).status

        # Prevent state modifications if order is cancelled
        if old_status == 'cancelled' and self.status != 'cancelled':
            raise ValidationError("Cannot update a cancelled order.")

        # Atomic stock deduction on transition to 'confirmed'
        # Or if order is created directly as 'confirmed'
        should_deduct_stock = False
        if not getattr(self, '_seeding', False):
            if is_new and self.status == 'confirmed':
                should_deduct_stock = True
            elif not is_new and old_status != 'confirmed' and self.status == 'confirmed':
                should_deduct_stock = True

        if should_deduct_stock:
            with transaction.atomic():
                # We need to ensure we have products loaded to check and deduct stock
                for item in self.items.all():
                    if item.product:
                        # Lock product row for update
                        product = Product.objects.select_for_update().get(pk=item.product.pk)
                        if product.stock < item.quantity:
                            raise ValidationError(f"Insufficient stock for product '{product.name}' (Available: {product.stock}, Ordered: {item.quantity}).")
                        product.stock -= item.quantity
                        product.save()

        # If order is transitioned to 'cancelled' from a previously 'confirmed' state, restore stock
        should_restore_stock = False
        if not getattr(self, '_seeding', False):
            if not is_new and old_status == 'confirmed' and self.status == 'cancelled':
                should_restore_stock = True

        if should_restore_stock:
            with transaction.atomic():
                for item in self.items.all():
                    if item.product:
                        product = Product.objects.select_for_update().get(pk=item.product.pk)
                        product.stock += item.quantity
                        product.save()

        super().save(*args, **kwargs)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, related_name='order_items')
    quantity = models.PositiveIntegerField()
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.quantity} x {self.product.name if self.product else 'Deleted Product'} in Order #{self.order.id}"

    @property
    def subtotal(self):
        return self.price_at_purchase * self.quantity
