FROM node:24-bookworm-slim AS client
WORKDIR /web
COPY Bingo-frontemd/package*.json ./
RUN npm ci
COPY Bingo-frontemd/ ./
RUN npm run lint && npm test && npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/Bingo-backend
COPY Bingo-backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home bingo
COPY --chown=bingo:bingo Bingo-backend/ ./
COPY --from=client /web/dist /app/Bingo-frontemd/dist
RUN mkdir -p staticfiles && chown bingo:bingo staticfiles
USER bingo
EXPOSE 8000
CMD ["sh", "start.sh"]
