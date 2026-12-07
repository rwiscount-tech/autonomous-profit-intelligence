FROM node:22-bookworm-slim

WORKDIR /app
COPY --chown=node:node frontend/package*.json ./
RUN chown node:node /app
USER node
RUN npm ci
COPY --chown=node:node frontend/ ./
RUN npm run build
EXPOSE 8080
CMD ["npm", "run", "preview", "--", "--host", "0.0.0.0", "--port", "8080", "--strictPort"]
