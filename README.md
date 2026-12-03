# TypeRush

**Digite rápido. Erre pouco. Chegue primeiro.**

TypeRush é um jogo de digitação competitivo para desktop. Treine sozinho para bater seus recordes ou crie uma sala e dispute corridas em tempo real com até 8 amigos.

- **Treino solo** com textos em português em três níveis, WPM e precisão ao vivo.
- **Corridas multiplayer** em salas públicas ou privadas (com código de convite) e partida rápida.
- **Ranking e perfil** com recordes, evolução e histórico de treinos.
- **Conta e ajustes** sincronizados: estilo do cursor, tamanho do texto e métricas na tela.

## Stack

| Camada | Tecnologia |
| --- | --- |
| Aplicativo desktop | Python, [Flet](https://flet.dev) |
| API e tempo real | FastAPI, WebSocket |
| Banco e autenticação | Supabase (PostgreSQL com RLS) |
| Hospedagem da API | Render |
| Qualidade | pytest, Ruff, GitHub Actions |

## Como jogar

Dê dois cliques em `init-typerush.bat`. Na primeira vez ele prepara tudo sozinho (Python, ambiente e dependências); nas próximas, abre o jogo direto.

## Sobre

Projeto desenvolvido para a disciplina de **Programação Orientada a Objetos (POO)**, como trabalho da **G2**, na **Universidade La Salle**.
