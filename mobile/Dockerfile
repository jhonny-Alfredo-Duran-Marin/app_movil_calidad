FROM ghcr.io/cirruslabs/flutter:stable AS build

WORKDIR /app
COPY pubspec.* ./
RUN flutter pub get

COPY . .
RUN flutter build web --release --dart-define=API_BASE_URL=

FROM nginx:alpine
ENV BACKEND_URL=https://appmovilcalidad-production.up.railway.app
COPY nginx.conf.template /etc/nginx/nginx.conf.template
COPY --from=build /app/build/web /usr/share/nginx/html
EXPOSE 80 8080
ENTRYPOINT []
CMD ["sh", "-c", "export BACKEND_URL=\"${BACKEND_URL:-https://appmovilcalidad-production.up.railway.app}\"; EXTRA_LISTEN=\"\"; if [ -n \"$PORT\" ] && [ \"$PORT\" != \"80\" ] && [ \"$PORT\" != \"8080\" ]; then EXTRA_LISTEN=\"listen ${PORT}; listen [::]:${PORT};\"; fi; export EXTRA_LISTEN; envsubst '${BACKEND_URL} ${EXTRA_LISTEN}' < /etc/nginx/nginx.conf.template > /etc/nginx/conf.d/default.conf && echo \"=== NGINX PORT=${PORT:-unset} BACKEND_URL=${BACKEND_URL} ===\" && head -n 10 /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'"]
