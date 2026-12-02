"""
TypeRush - Criação e teste do banco de dados.

Adaptação do exemplo POO_CriaAlunos.py:
- Conecta ao PostgreSQL;
- Executa o schema completo do TypeRush (tabelas, relacionamentos,
  índices, tipos e trigger);
- Consulta e exibe os usuários cadastrados.

Arquivos necessários na mesma pasta:
    POO_CriaTypeRush.py
    typerush_schema.sql
    .env (opcional, para configurar DATABASE_URL)

Instalação:
    pip install -r requirements_typerush.txt

Execução:
    python POO_CriaTypeRush.py
"""

import os
import sys
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).resolve().parent
SCHEMA_FILE = BASE_DIR / "db" / "typerush_schema.sql"


def obter_database_url() -> str:
    """Obtém a URL de conexão sem armazenar credenciais no código."""
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL não foi definida.\n"
            "Exemplo:\n"
            "postgresql://postgres:senha@localhost:5432/typerush"
        )

    return database_url


def conectar_banco():
    """Abre uma conexão com o PostgreSQL."""
    return psycopg.connect(obter_database_url(), row_factory=dict_row)


def executar_schema(conexao) -> None:
    """
    Executa o schema oficial completo uma única vez.

    Se a tabela users já existir, não tenta recriar tipos, tabelas,
    funções ou triggers. Isso evita erro em uma segunda execução.
    """
    if not SCHEMA_FILE.exists():
        raise FileNotFoundError(
            f"Arquivo de schema não encontrado: {SCHEMA_FILE}"
        )

    with conexao.cursor() as cursor:
        cursor.execute("SELECT to_regclass('public.users') AS tabela;")
        estrutura_existente = cursor.fetchone()["tabela"]

    if estrutura_existente:
        print(">> O schema já possui a tabela 'users'.")
        print(">> A criação foi ignorada para preservar os dados existentes.")
        return

    sql = SCHEMA_FILE.read_text(encoding="utf-8")

    with conexao.cursor() as cursor:
        cursor.execute(sql)


def listar_usuarios(conexao) -> None:
    """Lista usuários sem expor password_hash."""
    with conexao.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, username, email, display_name, created_at, is_active
            FROM users
            ORDER BY created_at ASC;
            """
        )
        usuarios = cursor.fetchall()

    print("\n" + "=" * 78)
    print("                         JOGADORES - TYPERUSH")
    print("=" * 78)

    if not usuarios:
        print("Nenhum jogador cadastrado.")
    else:
        for usuario in usuarios:
            status = "Ativo" if usuario["is_active"] else "Inativo"
            nome = usuario["display_name"] or "-"
            print(
                f"ID: {usuario['id']}\n"
                f"Username: {usuario['username']:<25} Status: {status}\n"
                f"Nome de exibição: {nome}\n"
                f"E-mail: {usuario['email']}\n"
                f"Criado em: {usuario['created_at']}\n"
                + "-" * 78
            )

    print("=" * 78)


def criar_e_testar_banco() -> None:
    """Prepara o banco e testa a consulta da tabela principal."""
    try:
        with conectar_banco() as conexao:
            executar_schema(conexao)
            print(">> Schema completo do TypeRush aplicado com sucesso.")
            print(">> Tabelas, relacionamentos, índices e trigger verificados.")

            listar_usuarios(conexao)

        print(">> Conexão encerrada com segurança.")

    except (psycopg.Error, RuntimeError, FileNotFoundError) as erro:
        print(f">> Erro ao preparar o banco do TypeRush: {erro}")
        sys.exit(1)


if __name__ == "__main__":
    criar_e_testar_banco()
