# TypeRush — auditoria inicial

## Escopo

O texto colado pelo usuário define a solicitação: executar primeiro a Fase 0 e, sem impedimento importante, avançar para a Fase 1. O PDF de mockups é referência de produto e visual, não uma lista de instruções para alterar o repositório.

## Estado observado antes da Fase 1

- Repositório Git sem commits e com todos os arquivos preexistentes não rastreados. Nenhum arquivo foi descartado.
- Dois scripts Python de terminal para cadastro/listagem (`CadTypeRush.py`, `CriaTypeRush.py`), utilizando Psycopg 3 e Argon2.
- Um README de exercício POO, `requirements_typerush.txt` com apenas psycopg/argon2, dois scripts de setup Docker e `db/typerush_schema.sql`.
- Não havia app Flet, API, testes, migrations, Dockerfile, Compose, configuração Supabase ou `.gitignore`.
- O schema descreve usuários, ajustes, textos, seasons, matches, participantes, ratings, estatísticas e progressão. Ainda não modela salas e membros de sala, fila de matchmaking, eventos de partida, associações e rankings por temporada conforme o produto final.
- O SQL está embrulhado em transação, mas `CREATE TYPE`, tabelas, funções e trigger não são migrations repetíveis. O script Python evita reaplicar caso `public.users` exista; isso não detecta schema parcial nem migra versões. Não foi executada nenhuma conexão nem comando contra banco.
- Existe `.env` local (157 bytes) com variáveis de ambiente. Seu conteúdo não foi exibido. O arquivo ainda não era ignorado pelo Git e aparece como não rastreado; o `.gitignore` adicionado na Fase 1 passa a excluí-lo.
- Os scripts de setup divergem: PowerShell usa PostgreSQL 16 e o script Bash usa 18, com caminhos de volume diferentes. Ambos criam/reutilizam containers/volumes e não foram executados.
- Na auditoria inicial a máquina reportava Python 3.14, sem Python 3.12/3.13; as dependências ainda não estavam instaladas. `pdfinfo`, `pdftotext` e `pdftoppm` não estão disponíveis. O PDF tem uma página e texto pesquisável extraído, mas o bitmap embutido foi extraído com artefatos e não foi usado como evidência visual.
- Foi verificado, por consulta SQL somente de leitura ao container local existente, PostgreSQL 16.15 e estas tabelas públicas: `achievements`, `auth_identities`, `daily_challenges`, `leaderboard_snapshots`, `match_participants`, `matches`, `player_ratings`, `rating_history`, `seasons`, `typing_texts`, `user_achievements`, `user_challenges`, `user_settings`, `user_statistics`, `users`. Não foram lidas linhas de usuário nem credenciais.
- Há um container `typerush-postgres` saudável, montando a porta local 5432; o container Portainer usa a porta 8000. As conexões observadas correspondem ao schema existente. O novo Compose usa portas 5433/8001 e nome de projeto/volume separados para não conflitar com esses serviços.

## Leitura dos mockups

O texto pesquisável do PDF orienta um produto desktop de 1440×900, com Funnel Display em títulos, Mulish na interface e JetBrains Mono em digitação/medidas; paleta escura, violeta de marca e ciano para estados ao vivo. Durante corridas, a navegação lateral desaparece. As telas conceituais cobrem dashboard, treino solo, resultados, sala/race, matchmaking, reconexão, validação e ranking. Esses elementos são referência para as fases de UI e multiplayer; estatísticas mostradas nos mockups são exemplos visuais, não dados reais.

## Divergências e riscos

1. Os utilitários existentes criam usuários locais com hash Argon2, enquanto a arquitetura alvo delega identidade ao Supabase Auth. A migração deve preservar IDs/histórico de produto e migrar identidade de forma explícita, sem reutilizar silenciosamente hashes locais como credenciais Supabase.
2. O schema permite até 32 participantes, enquanto a regra do produto limita partidas a 8. Restringir em migration posterior depois de inventariar dados.
3. `matches` e `match_participants` concentram conceitos de sala/partida, sem estado de membros de sala, matchmaking ou eventos. Expandir por migrations aditivas, não recriar o schema.
4. Uma verificação da existência de `users` não garante que o restante do schema esteja íntegro. Não rodar o SQL atual em banco existente; introduzir migrations versionadas e revisão de compatibilidade primeiro.
5. Não há RLS, validação JWT, backend ou limites de taxa ainda. O cliente desktop não deve receber credencial privilegiada.
6. O `.env` local deve permanecer privado. O setup PowerShell grava senha em texto no `.env`; manter esse arquivo fora do Git e revisar permissões locais.
7. Python 3.14 não corresponde à faixa inicial suportada pelo projeto; validar em Python 3.12/3.13 antes de declarar execução desktop/API.
8. A evidência de banco local/produção não foi determinada, pois não se conectou a nenhum banco. O único estado confirmável é o SQL versionado no diretório de trabalho.

## Plano de migração preservando o que existe

1. Manter os dois scripts de terminal e SQL como legado enquanto a API substitui gradualmente fluxos de usuário.
2. Criar fundação isolada em `backend/app` e `desktop/app`, sem mover nem sobrescrever os scripts atuais.
3. Registrar o schema atual como baseline somente após confirmar o alvo; criar migrations aditivas para mudanças de tabelas e RLS.
4. Planejar migração de contas/histórico e autenticação Supabase separadamente, com backup e execução somente em ambiente de desenvolvimento até validação.
5. Só então implementar salas/matchmaking, websockets e resultados, impondo o limite 2–8 no domínio e no banco.

## Plano da Fase 1

- Adicionar configuração de dependências e ferramentas, módulos separados para API e desktop, health check/OpenAPI e shell Flet escuro com identidade violeta inspirada no mockup.
- Acrescentar Dockerfile, Compose de desenvolvimento, `.env.example`, `.gitignore` e config inicial da Supabase CLI.
- Preservar o schema e scripts de setup existentes; o schema atual só será montado para bootstrap de volume Postgres vazio.
- Validar sintaxe, testes unitários do health check, configuração Compose e importação/execução das apps. Rodar somente serviços Compose isolados com portas 5433/8001; não alterar nem reaplicar schema no container/volume preexistente.

## Resultado da Fase 1

- **Estado:** validado.
- O serviço API iniciou com Python 3.12 dentro do Docker, o PostgreSQL 16 do novo projeto ficou saudável, e o health endpoint respondeu `{"status":"ok","service":"typerush-api"}`. OpenAPI expõe `/api/v1/health`.
- O novo volume Compose está isolado sob o projeto `typerush-foundation` e as portas 5433/8001 evitam os serviços já existentes. O container `typerush-postgres`, volume `typerush_pgdata`, banco local PostgreSQL 16.15 e Portainer não foram modificados.
- O bootstrap de volume vazio criou 15 tabelas públicas. Nenhuma tabela/dado do banco local preexistente foi alterado.
- Validações finais: `compileall` passou; `docker compose config --quiet` passou; 3 testes Pytest passaram; Ruff passou; importação e construção do shell Flet com uma página simulada passaram.
- Flet 1.0.5 foi executado em janela nativa no Windows com o Python 3.14 do host. A tela mostrou o shell escuro com marca violeta e conteúdo esperado; a validação visual foi confirmada na janela TypeRush.
- A faixa do projeto é Python 3.12–3.14 (`pyproject.toml`), e a dependência aceita Flet 1.x. A documentação oficial do Flet lista compatibilidade com Python 3.14 e `ft.run` como entrada atual. [Instalação do Flet](https://flet.dev/docs/getting-started/installation/), [migração para Flet 1.0](https://flet.dev/docs/updates/migrate-to-1-0/).
- Pendências: validar a janela Flet em Python suportado, adicionar CI e migrar o schema atual para migrations versionadas antes de mudanças de banco. Nenhuma fase de autenticação ou multiplayer foi iniciada.
