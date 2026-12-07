"""Microservicio del asistente inteligente de compras de perifericos."""

# Usa los certificados del sistema operativo en lugar de los de Python. Sin esto, los
# antivirus que revisan HTTPS (por ejemplo Avast Web Shield) hacen fallar la conexion
# con Groq por CERTIFICATE_VERIFY_FAILED. La verificacion de certificados sigue activa.
try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass
