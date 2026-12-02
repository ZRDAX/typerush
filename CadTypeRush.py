"""
TypeRush - Cadastro de jogadores.

Adaptação do exemplo POO_CadAlunos.py:
- Solicita username, e-mail, nome de exibição e senha;
- Valida os dados;
- Protege a senha com Argon2;
- Insere o jogador na tabela users do PostgreSQL;
- Trata username/e-mail duplicados;
- Lista os jogadores cadastrados.

O trigger do banco cria automaticamente os registros iniciais em:
    user_settings
    user_statistics
    player_ratings

Execute POO_CriaTypeRush.py antes da primeira utilização.
"""

import os
import re
import sys
from getpass import getpass

import psycopg
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row
from argon2 import PasswordHasher
from argon2.exceptions import HashingError


password_hasher = PasswordHasher()


def obter_database_url() -> str:
    """Obtém a URL do PostgreSQL por variável de ambiente."""
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL não foi definida.\n"
            "Exemplo: postgresql://postgres:senha@localhost:5432/typerush"
        )

    return database_url


def conectar_banco():
    """Conecta ao banco de dados do TypeRush."""
    return psycopg.connect(obter_database_url(), row_factory=dict_row)


def validar_username(username: str) -> bool:
    """Aceita letras, números e underscore, entre 3 e 30 caracteres."""
    return bool(re.fullmatch(r"[A-Za-z0-9_]{3,30}", username))


def validar_email(email: str) -> bool:
    """Validação básica do formato de e-mail."""
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email))


def cadastrar_usuario(conexao) -> None:
    """Valida e cadastra um jogador."""
    print("\n" + "=" * 60)
    print("                  CADASTRO - TYPERUSH")
    print("=" * 60)

    username = input("Nome de usuário (0 para cancelar): ").strip()

    if username == "0":
        print("Cadastro cancelado.")
        return

    if not validar_username(username):
        print(">> Erro: use de 3 a 30 caracteres: letras, números ou _.")
        return

    email = input("E-mail: ").strip().lower()

    if not validar_email(email):
        print(">> Erro: informe um e-mail válido.")
        return

    display_name = input("Nome de exibição: ").strip()
    if not display_name:
        display_name = username
    display_name = display_name[:60]

    senha = getpass("Senha (mínimo de 8 caracteres): ")
    confirmar_senha = getpass("Confirme a senha: ")

    if len(senha) < 8:
        print(">> Erro: a senha deve ter pelo menos 8 caracteres.")
        return

    if senha != confirmar_senha:
        print(">> Erro: as senhas não coincidem.")
        return

    try:
        # O banco recebe somente o hash Argon2, nunca a senha original.
        senha_hash = password_hasher.hash(senha)

        with conexao.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (username, email, password_hash, display_name)
                VALUES (%s, %s, %s, %s)
                RETURNING id, username, email, display_name, created_at;
                """,
                (username, email, senha_hash, display_name),
            )
            usuario = cursor.fetchone()

        # O context manager da conexão confirma a transação ao sair sem erro.
        print("\n>> Jogador cadastrado com sucesso!")
        print(f"ID: {usuario['id']}")
        print(f"Username: {usuario['username']}")
        print(f"Nome de exibição: {usuario['display_name']}")
        print(f"E-mail: {usuario['email']}")
        print(f"Criado em: {usuario['created_at']}")
        print(">> Configurações, estatísticas e rating iniciais criados pelo banco.")

    except UniqueViolation as erro:
        conexao.rollback()
        if erro.diag.constraint_name == "users_username_key":
            print(">> Erro: este nome de usuário já está cadastrado.")
        elif erro.diag.constraint_name == "users_email_key":
            print(">> Erro: este e-mail já está cadastrado.")
        else:
            print(">> Erro: já existe um registro com esses dados.")
    except HashingError as erro:
        conexao.rollback()
        print(f">> Não foi possível proteger a senha: {erro}")
    except psycopg.Error as erro:
        conexao.rollback()
        print(f">> Erro ao cadastrar jogador: {erro}")


def listar_usuarios(conexao) -> None:
    """Exibe a lista atualizada de jogadores, sem mostrar hashes."""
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
    print("                      JOGADORES CADASTRADOS")
    print("=" * 78)

    if not usuarios:
        print("Nenhum jogador cadastrado.")
    else:
        for usuario in usuarios:
            status = "Ativo" if usuario["is_active"] else "Inativo"
            print(
                f"Username: {usuario['username']:<25} Status: {status}\n"
                f"Nome: {usuario['display_name'] or '-'}\n"
                f"E-mail: {usuario['email']}\n"
                f"ID: {usuario['id']}\n"
                + "-" * 78
            )

    print("=" * 78)


def executar_cadastro() -> None:
    """Controla o fluxo de cadastro e a listagem final."""
    try:
        with conectar_banco() as conexao:
            cadastrar_usuario(conexao)
            listar_usuarios(conexao)

    except (psycopg.Error, RuntimeError) as erro:
        print(f">> Não foi possível acessar o banco: {erro}")
        sys.exit(1)


if __name__ == "__main__":
    executar_cadastro()
