FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
# "homolog" liga a faixa de homologação (docker-compose.homolog.yml); vazio em produção.
ARG VITE_AMBIENTE=
ENV VITE_AMBIENTE=$VITE_AMBIENTE
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
