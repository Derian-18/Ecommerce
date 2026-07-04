from rest_framework import serializers
from .models import Cliente, Producto, Pedido, ArticuloPedido


class SerializadorCliente(serializers.ModelSerializer):
    # Campo calculado: total de pedidos realizados por el cliente
    total_pedidos = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Cliente
        fields = ['id', 'nombre', 'correo', 'ciudad', 'total_pedidos']

    def get_total_pedidos(self, objeto):
        return objeto.pedidos.count()


class SerializadorProducto(serializers.ModelSerializer):
    class Meta:
        model = Producto
        fields = ['id', 'nombre', 'categoria', 'precio', 'stock']

    def validate_stock(self, valor):
        # Validación: el stock no puede ser negativo
        if valor < 0:
            raise serializers.ValidationError("El stock no puede ser negativo.")
        return valor

    def validate_precio(self, valor):
        # Validación: el precio no puede ser negativo
        if valor < 0:
            raise serializers.ValidationError("El precio no puede ser negativo.")
        return valor


class SerializadorArticuloPedido(serializers.ModelSerializer):
    # Campos de solo lectura para mostrar detalles del producto
    nombre_producto = serializers.CharField(source='producto.nombre', read_only=True)
    precio_producto = serializers.DecimalField(
        source='producto.precio', max_digits=10, decimal_places=2, read_only=True
    )

    class Meta:
        model = ArticuloPedido
        fields = ['id', 'producto', 'nombre_producto', 'precio_producto', 'cantidad', 'subtotal']
        read_only_fields = ['subtotal']

    def validate_cantidad(self, valor):
        # Validación: la cantidad mínima es 1
        if valor < 1:
            raise serializers.ValidationError("La cantidad debe ser al menos 1.")
        return valor


class SerializadorArticuloCreacion(serializers.Serializer):
    """Serializer auxiliar para recibir los artículos al momento de crear un pedido."""
    producto = serializers.PrimaryKeyRelatedField(queryset=Producto.objects.all())
    cantidad = serializers.IntegerField(min_value=1)


class SerializadorPedido(serializers.ModelSerializer):
    # Artículos anidados (solo lectura)
    articulos = SerializadorArticuloPedido(many=True, read_only=True)
    nombre_cliente = serializers.CharField(source='cliente.nombre', read_only=True)

    class Meta:
        model = Pedido
        fields = ['id', 'cliente', 'nombre_cliente', 'fecha_pedido', 'monto_total', 'articulos']
        read_only_fields = ['fecha_pedido', 'monto_total']


class SerializadorCrearPedido(serializers.ModelSerializer):
    """Serializer usado exclusivamente al crear un nuevo pedido."""
    articulos = SerializadorArticuloCreacion(many=True, write_only=True)

    class Meta:
        model = Pedido
        fields = ['id', 'cliente', 'articulos', 'fecha_pedido', 'monto_total']
        read_only_fields = ['fecha_pedido', 'monto_total']

    def validate_articulos(self, articulos):
        # Un pedido debe tener al menos un artículo
        if not articulos:
            raise serializers.ValidationError("El pedido debe tener al menos un producto.")
        return articulos

    def validate(self, datos):
        # Verificar que haya stock suficiente para cada artículo antes de crear el pedido
        for dato_articulo in datos.get('articulos', []):
            producto = dato_articulo['producto']
            cantidad = dato_articulo['cantidad']
            if producto.stock < cantidad:
                raise serializers.ValidationError(
                    f"Stock insuficiente para '{producto.nombre}'. "
                    f"Disponible: {producto.stock}, solicitado: {cantidad}."
                )
        return datos

    def create(self, datos_validados):
        # Extraer los artículos antes de crear el pedido
        datos_articulos = datos_validados.pop('articulos')
        pedido = Pedido.objects.create(**datos_validados)

        for dato_articulo in datos_articulos:
            producto = dato_articulo['producto']
            cantidad = dato_articulo['cantidad']

            # Crear el artículo dentro del pedido
            ArticuloPedido.objects.create(
                pedido=pedido,
                producto=producto,
                cantidad=cantidad
            )
            # Reducir el stock del producto automáticamente
            producto.stock -= cantidad
            producto.save(update_fields=['stock'])

        # Calcular y guardar el total del pedido
        pedido.recalcular_total()
        return pedido
