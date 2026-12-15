FROM node:24-bookworm-slim
WORKDIR /opt/app
ENV NEXT_TELEMETRY_DISABLED=1 API_ORIGIN=http://backend:8000
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build
ENV NODE_ENV=production
USER node
CMD ["node","node_modules/next/dist/bin/next","start","-H","0.0.0.0","-p","3000"]
