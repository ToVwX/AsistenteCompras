# Servicio web: interfaz estatica en nginx. config.js se genera al arrancar con
# las variables API_BASE_URL, SUPABASE_URL, SUPABASE_ANON_KEY y AUTH_REQUIRED.
FROM nginx:1.27-alpine

ENV PORT=8080 \
    API_BASE_URL="" \
    SUPABASE_URL="" \
    SUPABASE_ANON_KEY="" \
    AUTH_REQUIRED=false

COPY docker/web/default.conf.template /etc/nginx/templates/default.conf.template
COPY docker/web/40-compratech-config.sh /docker-entrypoint.d/40-compratech-config.sh
RUN chmod +x /docker-entrypoint.d/40-compratech-config.sh
COPY frontend/ /usr/share/nginx/html/

EXPOSE 8080
