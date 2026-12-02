# TypeRush

Jogo competitivo de digitação para Windows, com cliente desktop em Flet, API FastAPI e PostgreSQL/Supabase. A implementação está sendo feita por fases; recursos competitivos ainda não estão disponíveis.

**Marco atual: aproximadamente 75% do escopo funcional principal.** Treino solo, conta, preferências de digitação, dashboard, salas/corridas multiplayer e persistência local de resultados estão implementados. O percentual é uma estimativa do roadmap; revisão visual E2E, categorias restantes de configurações, leaderboard, perfil público e progressão competitiva ainda estão pendentes.

## Requisitos

- Python 3.12, 3.13 ou 3.14.
- Docker Desktop e Docker Compose para API e PostgreSQL locais.
- Supabase CLI para executar a stack local Supabase (`npx supabase start`).

## Preparação local

O repositório já contém um `.env` local, que deve ser preservado e não versionado. Para usar os valores isolados de exemplo sem substituir esse arquivo, passe o arquivo de exemplo ao Compose. O script `setup_typerush.ps1` existente também configura um banco, mas é um fluxo independente do Compose.

Instale as dependências usando um ambiente virtual Python 3.12 ou superior dentro da faixa declarada:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements_typerush.txt
```

Suba o backend e o PostgreSQL:

```powershell
docker compose --env-file .env.example --env-file .env.supabase-local --project-name typerush-foundation up --build -d
```

Quando o volume do banco estiver vazio, o Compose monta o schema SQL atual como script de inicialização do container PostgreSQL. Esse carregamento não atualiza volumes existentes. Aplique mudanças futuras por migrations Alembic/Supabase, não reaplicando o SQL inicial sobre dados existentes.

Verifique `http://127.0.0.1:8001/api/v1/health` e a documentação OpenAPI em `http://127.0.0.1:8001/docs`.

## Supabase local

O backend usa a stack Supabase local para autenticação e perfis. Inicie-a na raiz do repositório:

```powershell
npx supabase start
npx supabase test db
```

O arquivo `.env.supabase-local` contém o endpoint, a chave pública e o emissor JWT gerados/configurados para o Supabase local; ele é ignorado pelo Git e pode ser recriado a partir de `npx supabase status -o env`. O Compose combina esse arquivo com `.env.example`, preservando o `.env` existente. O endereço de conexão usado pelo container da API é `http://host.docker.internal:54321`; o emissor local do JWT continua sendo `http://127.0.0.1:54321/auth/v1`. As migrations em `supabase/migrations` criam o schema e ativam RLS no banco local. Os textos pt-BR de demonstração são inseridos por `npx supabase db query --file supabase/seed.sql`. Não execute migrations remotas sem revisar o schema de destino.

O reset de senha está temporariamente simulado na tela de login com o código `123456`. A simulação valida a navegação, mas não envia e-mail nem altera a senha da conta Supabase.

Para iniciar o cliente desktop em outro terminal:

```powershell
python -m desktop.app.main
```

## Estrutura

- `backend/app`: API, configuração e infraestrutura.
- `desktop/app`: aplicação Flet.
- `db/typerush_schema.sql`: schema relacional inicial existente.
- `supabase/config.toml`: configuração local inicial do Supabase CLI.
- `supabase/migrations`: schema inicial e políticas de acesso por usuário.
- `supabase/tests`: verificações pgTAP das políticas RLS.
- `tests`: testes automatizados.
- `CadTypeRush.py` e `CriaTypeRush.py`: utilitários de terminal legados, preservados durante a migração.

## Desenvolvimento no GitHub

O fluxo de contribuição e os controles recomendados estão descritos em [`CONTRIBUTING.md`](CONTRIBUTING.md). Pull requests e pushes para `main`/`master` executam lint e testes no GitHub Actions em Python 3.12–3.14; o Dependabot propõe atualizações semanais de dependências. A CI não usa credenciais do Supabase nem publica migrations.

## Referência de design

As telas do produto devem seguir os três PDFs fornecidos para UI, Conta e Social. Os princípios visuais, requisitos de responsividade e áreas ainda pendentes estão registrados em [`docs/design-reference.md`](docs/design-reference.md).

## Estado

- Fase 0 (auditoria): registrada em [`docs/phase-0-audit.md`](docs/phase-0-audit.md).
- Fase 1 (fundação): validada. API/PostgreSQL estão executando no Compose; health, OpenAPI, shell Flet e janela nativa foram verificados. A janela usa Flet 1.0.5 no host Python 3.14.
- Fase 2 (identidade): API valida tokens do Supabase Auth, cria/consulta perfil e lê/altera preferências; isolamento RLS validado na stack local. O desktop oferece login/cadastro, reset de senha mockado temporariamente, criação/consulta do perfil e continuidade como visitante. A sessão dura enquanto o app permanece aberto; recuperação real, OAuth, persistência da sessão e migração de contas legadas ainda estão pendentes.
- Fase 3 (motor de digitação): implementada. Inclui métricas locais, treino solo Flet, endpoint de textos e 14 textos pt-BR de demonstração. O treino evita repetir o texto anterior quando há alternativas, reorganiza as métricas conforme a largura da janela e calcula WPM líquido com contagem incremental; a prévia do texto só é redesenhada quando a digitação muda.
- Fase 4 (salas e matchmaking): validada na stack local. A API oferece criação/listagem/entrada/saída/prontidão/início de salas e fila de matchmaking; migrations e políticas RLS foram aplicadas, 16 testes pgTAP passaram e o fluxo HTTP foi exercitado com quatro usuários temporários.
- Fase 5 (multiplayer): backend WebSocket, cliente e tela Flet de corrida implementados. Em E2E local passaram partidas com 2 e 8 usuários, countdown sincronizado, métricas calculadas no servidor, correção por backspace e reconexão preservando progresso. O desktop conecta login, dashboard, lobby, salas, prontidão e corrida; o fluxo integrado ainda precisa de revisão E2E na UI. Estado em memória exige uma única instância da API.
- Fase 6 (resultados/progressão): treino solo salva resultados na tabela `solo_sessions` do Supabase local, com acesso restrito por RLS ao próprio usuário e envio idempotente. O dashboard consulta as 50 sessões mais recentes e exibe melhor WPM desse recorte, quantidade de sessões, precisão média e resultado recente. Ainda faltam XP, conquistas, ranking e agregados históricos completos.
- Fase 7 (acabamento): treino, conta, dashboard, configurações de digitação e lobby seguem a direção visual dos mockups e usam colunas responsivas. As telas cobertas ainda precisam de revisão visual integrada; leaderboard, perfil social, outras categorias de configurações e acessibilidade detalhada permanecem pendentes.

O endpoint `/health` verifica somente o processo da API. Não representa validação da conexão ao banco, Supabase Auth ou partidas online. O progresso ao vivo das corridas fica em memória no processo da API; progressão competitiva (XP, temporadas, conquistas e ranking) permanece pendente na Fase 6.
