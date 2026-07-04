from django.db import models

# Create your models here.
from django.db import models
from django.core.exceptions import ValidationError

class Cliente(models.Model):
    nombre = models.CharField(max_length=200)
    correo = models.EmailField(unique=True)
    ciudad = models.CharField(max_length=100)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'

    def __str__(self):
        return f"{self.nombre} ({self.correo})"

class Producto(models.Model):
    nombre = models.CharField(max_length=200)
    categoria = models.CharField(max_length=100)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Producto'
        verbose_name_plural = 'Productos'

    def __str__(self):
        return f"{self.nombre} - ${self.precio}"

    def clean(self):
        # El stock nunca puede ser negativo
        if self.stock < 0:
            raise ValidationError("El stock no puede ser negativo.")
        # El precio no puede ser negativo
        if self.precio < 0:
            raise ValidationError("El precio no puede ser negativo.")

class Pedido(models.Model):
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name='pedidos')
    fecha_pedido = models.DateTimeField(auto_now_add=True)
    monto_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ['-fecha_pedido']
        verbose_name = 'Pedido'
        verbose_name_plural = 'Pedidos'

    def __str__(self):
        return f"Pedido #{self.id} - {self.cliente.nombre}"

    def recalcular_total(self):
        """Suma los subtotales de todos los artículos y guarda el total."""
        total = sum(articulo.subtotal for articulo in self.articulos.all())
        self.monto_total = total
        self.save(update_fields=['monto_total'])

class ArticuloPedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name='articulos')
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='articulos_pedido')
    cantidad = models.PositiveIntegerField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        # Un producto no puede repetirse dentro del mismo pedido
        unique_together = ('pedido', 'producto')
        verbose_name = 'Artículo de Pedido'
        verbose_name_plural = 'Artículos de Pedido'

    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre} en Pedido #{self.pedido.id}"

    def clean(self):
        # La cantidad mínima por artículo es 1
        if self.cantidad < 1:
            raise ValidationError("La cantidad debe ser al menos 1.")

    def save(self, *args, **kwargs):
        # Calcular subtotal automáticamente antes de guardar
        self.subtotal = self.producto.precio * self.cantidad
        super().save(*args, **kwargs)