# ============================================================================
# Kanzen — frontend (desenvolvimento)
# Vite dev server com proxy /api -> backend (mesma origem no navegador).
# ============================================================================
FROM node:22.23.5-alpine

WORKDIR /app

# Instalação de dependências em camada separada para cache de builds.
COPY package.json package-lock.json ./
RUN npm ci

# Código-fonte (sobrescrito pelo bind mount no docker compose).
COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
