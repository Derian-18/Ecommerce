from django.db.models import Count, Sum, F, ExpressionWrapper, DecimalField, Avg
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination

from .models import Cliente, Producto, Pedido, ArticuloPedido
from .serializers import (
    SerializadorCliente, SerializadorProducto,
    SerializadorPedido, SerializadorCrearPedido
)

class PaginacionEstandar(PageNumberPagination):
    # Tamaño de página por defecto
    page_size = 10
    # Permite que el cliente ajuste el tamaño con ?tamano_pagina=N
    page_size_query_param = 'tamano_pagina'
    # Máximo de resultados por página
    max_page_size = 100

class VistaCliente(viewsets.ModelViewSet):
    queryset = Cliente.objects.all()
    serializer_class = SerializadorCliente
    pagination_class = PaginacionEstandar
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    # Campos disponibles para búsqueda con ?search=
    search_fields = ['nombre', 'correo', 'ciudad']
    # Campos disponibles para ordenamiento con ?ordering=
    ordering_fields = ['nombre', 'correo', 'ciudad', 'id']
    ordering = ['nombre']

    @action(detail=False, methods=['get'], url_path='mejores-compradores')
    def mejores_compradores(self, request):
        """Devuelve los clientes con mayor número de pedidos realizados."""
        limite = int(request.query_params.get('limite', 10))
        clientes = (
            Cliente.objects
            .annotate(total_pedidos=Count('pedidos'))
            .order_by('-total_pedidos')[:limite]
        )
        datos = [
            {
                'id': c.id,
                'nombre': c.nombre,
                'correo': c.correo,
                'ciudad': c.ciudad,
                'total_pedidos': c.total_pedidos,
            }
            for c in clientes
        ]
        return Response(datos)

class VistaProducto(viewsets.ModelViewSet):
    queryset = Producto.objects.all()
    serializer_class = SerializadorProducto
    pagination_class = PaginacionEstandar
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    # Búsqueda por nombre o categoría
    search_fields = ['nombre', 'categoria']
    ordering_fields = ['nombre', 'precio', 'stock', 'categoria']
    ordering = ['nombre']

    def get_queryset(self):
        """Permite filtrar por categoría usando ?categoria=X."""
        qs = super().get_queryset()
        categoria = self.request.query_params.get('categoria')
        if categoria:
            qs = qs.filter(categoria__icontains=categoria)
        return qs

    @action(detail=False, methods=['get'], url_path='stock-bajo')
    def stock_bajo(self, request):
        """Productos con stock menor al umbral indicado (por defecto 10).
        Se puede ajustar con ?umbral=N
        """
        umbral = int(request.query_params.get('umbral', 10))
        productos = self.get_queryset().filter(stock__lt=umbral)
        pagina = self.paginate_queryset(productos)
        if pagina is not None:
            serializador = self.get_serializer(pagina, many=True)
            return self.get_paginated_response(serializador.data)
        serializador = self.get_serializer(productos, many=True)
        return Response(serializador.data)

    @action(detail=False, methods=['get'], url_path='mas-vendidos')
    def mas_vendidos(self, request):
        """Top N productos más vendidos por cantidad total.
        Se puede ajustar con ?limite=N (por defecto 5)
        """
        limite = int(request.query_params.get('limite', 5))
        productos = (
            Producto.objects
            .annotate(total_vendido=Sum('articulos_pedido__cantidad'))
            .filter(total_vendido__isnull=False)
            .order_by('-total_vendido')[:limite]
        )
        datos = [
            {
                'id': p.id,
                'nombre': p.nombre,
                'categoria': p.categoria,
                'precio': str(p.precio),
                'stock': p.stock,
                'total_vendido': p.total_vendido,
            }
            for p in productos
        ]
        return Response(datos)

    @action(detail=False, methods=['get'], url_path='ventas-por-categoria')
    def ventas_por_categoria(self, request):
        """Devuelve el total de ingresos, unidades vendidas y pedidos por categoría."""
        datos = (
            ArticuloPedido.objects
            .values('producto__categoria')
            .annotate(
                # Ingresos totales = cantidad × precio
                ingresos_totales=Sum(
                    ExpressionWrapper(
                        F('cantidad') * F('producto__precio'),
                        output_field=DecimalField()
                    )
                ),
                # Total de unidades vendidas
                unidades_vendidas=Sum('cantidad'),
                # Número de pedidos distintos
                total_pedidos=Count('pedido', distinct=True),
            )
            .order_by('-ingresos_totales')
        )
        resultado = [
            {
                'categoria': fila['producto__categoria'],
                'ingresos_totales': str(fila['ingresos_totales']),
                'unidades_vendidas': fila['unidades_vendidas'],
                'total_pedidos': fila['total_pedidos'],
            }
            for fila in datos
        ]
        return Response(resultado)

class VistaPedido(viewsets.ModelViewSet):
    queryset = Pedido.objects.select_related('cliente').prefetch_related('articulos__producto')
    pagination_class = PaginacionEstandar
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ['fecha_pedido', 'monto_total', 'id']
    ordering = ['-fecha_pedido']

    def get_serializer_class(self):
        # Al crear un pedido se usa el serializer especializado
        if self.action == 'create':
            return SerializadorCrearPedido
        return SerializadorPedido

    def get_queryset(self):
        """Filtra pedidos por cliente, rango de fechas y rango de monto."""
        qs = super().get_queryset()

        # Filtro por cliente
        id_cliente = self.request.query_params.get('cliente')
        if id_cliente:
            qs = qs.filter(cliente_id=id_cliente)

        # Filtro por rango de fechas
        fecha_inicio = self.request.query_params.get('fecha_inicio')
        fecha_fin = self.request.query_params.get('fecha_fin')
        if fecha_inicio:
            qs = qs.filter(fecha_pedido__date__gte=fecha_inicio)
        if fecha_fin:
            qs = qs.filter(fecha_pedido__date__lte=fecha_fin)

        # Filtro por rango de monto
        monto_minimo = self.request.query_params.get('monto_minimo')
        monto_maximo = self.request.query_params.get('monto_maximo')
        if monto_minimo:
            qs = qs.filter(monto_total__gte=monto_minimo)
        if monto_maximo:
            qs = qs.filter(monto_total__lte=monto_maximo)

        return qs

    @action(detail=False, methods=['get'], url_path='por-rango-fechas')
    def por_rango_fechas(self, request):
        """Pedidos dentro de un rango de fechas.
        Parámetros requeridos: ?fecha_inicio=AAAA-MM-DD&fecha_fin=AAAA-MM-DD
        """
        fecha_inicio = request.query_params.get('fecha_inicio')
        fecha_fin = request.query_params.get('fecha_fin')

        # Ambas fechas son obligatorias
        if not fecha_inicio or not fecha_fin:
            return Response(
                {'error': 'Se requieren los parámetros fecha_inicio y fecha_fin (AAAA-MM-DD).'},
                status=status.HTTP_400_BAD_REQUEST
            )

        pedidos = self.get_queryset().filter(
            fecha_pedido__date__gte=fecha_inicio,
            fecha_pedido__date__lte=fecha_fin
        )
        pagina = self.paginate_queryset(pedidos)
        if pagina is not None:
            serializador = SerializadorPedido(pagina, many=True)
            return self.get_paginated_response(serializador.data)
        serializador = SerializadorPedido(pedidos, many=True)
        return Response(serializador.data)

    @action(detail=False, methods=['get'], url_path='resumen')
    def resumen(self, request):
        """Estadísticas generales de ventas: total de pedidos, ingresos y ticket promedio."""
        estadisticas = Pedido.objects.aggregate(
            total_pedidos=Count('id'),
            ingresos_totales=Sum('monto_total'),
            ticket_promedio=Avg('monto_total'),
        )
        # Convertir decimales a string para serialización JSON segura
        estadisticas['ingresos_totales'] = str(estadisticas['ingresos_totales'] or 0)
        estadisticas['ticket_promedio'] = str(estadisticas['ticket_promedio'] or 0)
        return Response(estadisticas)
