from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import VistaCliente, VistaProducto, VistaPedido

# El router genera automáticamente todas las rutas del CRUD
enrutador = DefaultRouter()
enrutador.register(r'clientes', VistaCliente, basename='cliente')
enrutador.register(r'productos', VistaProducto, basename='producto')
enrutador.register(r'pedidos', VistaPedido, basename='pedido')

urlpatterns = [
    path('', include(enrutador.urls)),
]
