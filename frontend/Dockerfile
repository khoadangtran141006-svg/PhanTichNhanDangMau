FROM node:22-alpine AS build
WORKDIR /app

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine AS runtime
ENV BACKEND_PROXY_TARGET=http://backend:8080
ENV PYTHON_PROXY_TARGET=http://python-api:5000
ENV NGINX_ENVSUBST_FILTER=_PROXY_TARGET

COPY --from=build /app/dist /usr/share/nginx/html
COPY frontend/nginx.conf.template /etc/nginx/templates/default.conf.template

EXPOSE 5173

CMD ["nginx", "-g", "daemon off;"]
