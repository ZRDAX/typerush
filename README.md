# TypeRush

Jogo competitivo de digitação para Windows, com cliente desktop em Flet, API FastAPI e PostgreSQL/Supabase. A implementação está sendo feita por fases; recursos competitivos ainda não estão disponíveis.

**Marco atual: aproximadamente 75% do escopo funcional principal.** Treino solo, conta, preferências de digitação, dashboard, salas/corridas multiplayer e persistência local de resultados estão implementados. O percentual é uma estimativa do roadmap; revisão visual E2E, categorias restantes de configurações, leaderboard, perfil público e progressão competitiva ainda estão pendentes.

## Requisitos

- Python 3.12, 3.13 ou 3.14.
- Acesso à internet: banco de dados e autenticação ficam no Supabase (nuvem).

Docker não é necessário. O `docker-compose.yml` continua disponível só para quem preferir rodar a API em container.

## Preparação

Instale as dependências usando um ambiente virtual Python 3.12 ou superior dentro da faixa declarada:

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements_typerush.txt
```

Depois, execute `Iniciar-TypeRush.bat`: ele sobe a API em `http://127.0.0.1:8001` (ou usa a API online, veja *Jogar online*) e abre o aplicativo. Para fazer manualmente, use dois terminais:

```powershell
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```

```powershell
python -m desktop.app.main
```

Verifique `http://127.0.0.1:8001/api/v1/health` e a documentação OpenAPI em `http://127.0.0.1:8001/docs`.

## Supabase

Banco PostgreSQL, autenticação e regras de acesso (RLS) ficam no projeto Supabase **TypeRush**. O arquivo `.env.supabase` guarda apenas a URL do projeto e a chave publicável, que são públicas por definição; a segurança dos dados vem das políticas RLS. Nenhuma chave secreta (`service_role`) é usada pelo app.

O schema é definido pelas migrations em `supabase/migrations`, já aplicadas no projeto. Mudanças novas devem virar uma nova migration nessa pasta antes de serem aplicadas. Os textos pt-BR de demonstração estão em `supabase/seed.sql`.

As funções de salas e matchmaking ficam no schema `app_private`, que precisa estar listado em *Project Settings → Data API → Exposed schemas* no painel do Supabase.

A stack local (`npx supabase start`, `supabase/config.toml`) continua possível para desenvolvimento isolado, trocando a URL e a chave em `.env.supabase`.

## Jogar online (API na nuvem)

Com a API rodando localmente, cada computador tem o próprio servidor e as corridas não se encontram. Para jogar com outras pessoas, todos precisam usar a mesma API publicada. O projeto já está pronto para o [Render](https://render.com) (plano gratuito, com suporte a WebSocket):

1. Envie o projeto para um repositório no GitHub (pode ser privado).
2. No Render, entre com a conta do GitHub e escolha **New → Blueprint**. Selecione o repositório e confirme. O arquivo `render.yaml` cria o serviço `typerush-api` a partir do `Dockerfile`, já com as variáveis do Supabase.
3. Quando o deploy terminar, abra `https://<seu-servico>.onrender.com/api/v1/health`. A resposta deve ser `{"status":"ok", ...}`.
4. Em `.env.supabase`, preencha `TYPERUSH_API_URL=https://<seu-servico>.onrender.com` e distribua esse arquivo para o grupo (ou faça commit).

A partir daí, o `Iniciar-TypeRush.bat` não sobe mais a API local: ele conecta direto no servidor online. Para voltar ao modo local, deixe `TYPERUSH_API_URL` vazio.

Observações:

- No plano gratuito, o servidor dorme após 15 minutos sem uso e leva cerca de 1 minuto para acordar. Abra o app alguns minutos antes de apresentar.
- A corrida fica na memória do servidor, então ele deve rodar com **uma instância só**. Um novo deploy ou o servidor dormindo encerra as corridas em andamento; contas, salas e histórico ficam no Supabase e não se perdem.
- A imagem do servidor instala apenas `backend/requirements.txt`, sem as dependências do aplicativo desktop.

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
