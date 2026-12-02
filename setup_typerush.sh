#!/usr/bin/env bash
set -Eeuo pipefail

# TypeRush - ambiente local de desenvolvimento
# Requisitos: Docker Engine e Docker Compose plugin.
# Uso: chmod +x setup_typerush.sh && ./setup_typerush.sh

CONTAINER_NAME="typerush-postgres"
VOLUME_NAME="typerush_pgdata"
POSTGRES_IMAGE="postgres:18"
POSTGRES_DB="typerush"
POSTGRES_USER="typerush"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SCHEMA_FILE="${SCRIPT_DIR}/db/typerush_schema.sql"
ENV_FILE="${SCRIPT_DIR}/.env"

log() { printf '\n[TypeRush] %s\n' "$*"; }
fail() { printf '\n[ERRO] %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || fail "Docker não foi encontrado. Instale e inicie o Docker Engine antes de continuar."
docker info >/dev/null 2>&1 || fail "O Docker não está em execução ou seu usuário não tem permissão para acessá-lo."
docker compose version >/dev/null 2>&1 || fail "O plugin Docker Compose não foi encontrado."
[[ -f "$SCHEMA_FILE" ]] || fail "Não encontrei typerush_schema.sql em ${SCRIPT_DIR}. Coloque o SQL na mesma pasta deste script."

if [[ -f "$ENV_FILE" ]]; then
  # shellcheck disable=SC1090
  source "$ENV_FILE"
fi

if [[ -z "${POSTGRES_PASSWORD:-}" ]]; then
  read -r -s -p "Defina uma senha local para o usuário ${POSTGRES_USER}: " POSTGRES_PASSWORD
  printf '\n'
fi
[[ -n "$POSTGRES_PASSWORD" ]] || fail "A senha não pode ficar vazia."
[[ "$POSTGRES_PASSWORD" =~ ^[A-Za-z0-9_-]+$ ]] || fail \
  "Use somente letras, números, hífen ou underscore na senha para simplificar a URL local."

# Cria volume persistente, caso ainda não exista.
docker volume inspect "$VOLUME_NAME" >/dev/null 2>&1 || {
  log "Criando volume persistente ${VOLUME_NAME}..."
  docker volume create "$VOLUME_NAME" >/dev/null
}

# Reutiliza o container existente; não apaga nem recria dados.
if docker container inspect "$CONTAINER_NAME" >/dev/null 2>&1; then
  log "Container existente encontrado."
  RUNNING="$(docker inspect -f '{{.State.Running}}' "$CONTAINER_NAME")"
  if [[ "$RUNNING" != "true" ]]; then
    log "Iniciando container PostgreSQL existente..."
    docker start "$CONTAINER_NAME" >/dev/null
  fi
else
  log "Baixando imagem ${POSTGRES_IMAGE}..."
  docker pull "$POSTGRES_IMAGE"
  log "Criando PostgreSQL local na porta ${POSTGRES_PORT}..."
  docker run -d \
    --name "$CONTAINER_NAME" \
    --restart unless-stopped \
    -e POSTGRES_DB="$POSTGRES_DB" \
    -e POSTGRES_USER="$POSTGRES_USER" \
    -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
    -p "127.0.0.1:${POSTGRES_PORT}:5432" \
    -v "${VOLUME_NAME}:/var/lib/postgresql" \
    --health-cmd="pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}" \
    --health-interval=5s \
    --health-timeout=5s \
    --health-retries=20 \
    "$POSTGRES_IMAGE" >/dev/null
fi

log "Aguardando o PostgreSQL ficar pronto..."
for attempt in $(seq 1 60); do
  if docker exec "$CONTAINER_NAME" pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB" >/dev/null 2>&1; then
    break
  fi
  if [[ "$attempt" -eq 60 ]]; then
    docker logs --tail 80 "$CONTAINER_NAME" || true
    fail "PostgreSQL não ficou pronto dentro do tempo esperado."
  fi
  sleep 2
done

# Não reaplica o schema se a tabela principal já existe.
TABLE_EXISTS="$(docker exec "$CONTAINER_NAME" psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT to_regclass('public.users') IS NOT NULL;" | tr -d '[:space:]')"
if [[ "$TABLE_EXISTS" == "t" ]]; then
  log "Schema TypeRush já existe. Nenhuma tabela será recriada."
else
  log "Aplicando typerush_schema.sql..."
  docker exec -i "$CONTAINER_NAME" psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" < "$SCHEMA_FILE"
  log "Schema aplicado com sucesso."
fi

# Configuração local para os scripts Python.
cat > "$ENV_FILE" <<ENVVARS
POSTGRES_USER=${POSTGRES_USER}
POSTGRES_DB=${POSTGRES_DB}
POSTGRES_PORT=${POSTGRES_PORT}
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
DATABASE_URL=postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@localhost:${POSTGRES_PORT}/${POSTGRES_DB}
ENVVARS
chmod 600 "$ENV_FILE"

log "Banco local pronto."
printf '\nContainer:    %s\nBanco:        %s\nUsuário:      %s\nPorta local:  %s\n' "$CONTAINER_NAME" "$POSTGRES_DB" "$POSTGRES_USER" "$POSTGRES_PORT"
printf 'DATABASE_URL: postgresql://%s:****@localhost:%s/%s\n' "$POSTGRES_USER" "$POSTGRES_PORT" "$POSTGRES_DB"
printf '\nCarregue as variáveis no terminal atual:\n  set -a && source "%s" && set +a\n' "$ENV_FILE"
printf '\nDepois execute:\n  python POO_CriaTypeRush.py\n  python POO_CadTypeRush.py\n'
printf '\nComandos úteis:\n  docker logs -f %s\n  docker stop %s\n  docker start %s\n  docker exec -it %s psql -U %s -d %s\n' "$CONTAINER_NAME" "$CONTAINER_NAME" "$CONTAINER_NAME" "$CONTAINER_NAME" "$POSTGRES_USER" "$POSTGRES_DB"
printf '\nOs dados persistem no volume Docker "%s". Não o remova para preservar o banco.\n' "$VOLUME_NAME"
