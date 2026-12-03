# TypeRush — guia da apresentação (G2 de POO)

Jogo de digitação competitivo em Python: treino solo, contas, salas e corridas em tempo real com até 8 jogadores.

O projeto está dividido em **cinco partes**, uma por integrante. Cada parte tem seus arquivos, suas classes e os conceitos de POO que ela demonstra. Preencham o nome de cada integrante e **cada um deve ler e conseguir explicar o código da sua parte**: o professor pode pedir para abrir um arquivo e explicar uma linha.

| Parte | Integrante | Tema | Onde está |
|---|---|---|---|
| 1 | _(nome)_ | Motor de digitação | `typerush_core/` |
| 2 | _(nome)_ | Corrida multiplayer no servidor | `backend/app/domain/`, `backend/app/websocket/` |
| 3 | _(nome)_ | API, modelos e segurança | `backend/app/api/`, `backend/app/core/`, `supabase/` |
| 4 | _(nome)_ | Serviços do aplicativo (clientes da API) | `desktop/app/services/`, `desktop/app/auth.py` |
| 5 | _(nome)_ | Interface e telas | `desktop/app/screen.py`, `results.py`, `caret.py` e telas |

Ordem sugerida: 1 → 2 → 3 → 4 → 5, seguindo o caminho de uma tecla digitada (motor → servidor → API → cliente → tela).

## Roteiro da apresentação

1. **Produto (≈2 min):** quem usa, onde usa, qual a dor e como o TypeRush resolve.
2. **Demonstração (≈4 min):** passar pelos requisitos abaixo com o app aberto: login → treino → resultado → ajustes → sala → corrida.
3. **Código (≈2 min por integrante):** cada parte mostra *como* o código atende os requisitos, com as classes e conceitos de POO.
4. **Perguntas.**

---

## Produto e requisitos

> Conferir com o que foi entregue em outubro (`G2_101526.pdf`) e ajustar o texto para bater com ele.

**Quem vai utilizar:** estudantes e profissionais que usam o computador no dia a dia e querem digitar mais rápido e com menos erros.

**Onde vai utilizar:** no computador de casa, da faculdade ou do trabalho, em sessões curtas de treino ou em corridas com amigos e colegas.

**Quais são as dores:** treinar digitação sozinho é repetitivo e desmotiva; sem medir velocidade e precisão, a pessoa não sabe se está melhorando; e não há um jeito simples de competir com os colegas em tempo real.

### Requisitos funcionais

| Requisito | Onde aparece no app | Classes principais | Parte |
|---|---|---|---|
| Acesso via login e cadastro | Tela de entrada | `DesktopAuthService`, `CurrentUser` | 3, 4 |
| Treino solo com frases sorteadas na hora, sem repetir | Treino | `TextGenerator` e subclasses, `TypingSession` | 1, 5 |
| Medir WPM, precisão e erros em tempo real | Treino (barra de métricas) | `TypingSession`, `TypingMetrics` | 1 |
| Mostrar o resultado com gráfico de ritmo | Resultado | `TrainingResultScreen` | 5 |
| Guardar o histórico de treinos | Painel | `AccountApi`, tabela `solo_sessions` | 3, 4 |
| Personalizar o cursor e preferências | Ajustes | `SettingsScreen`, `CaretRenderer` e subclasses, `AccountApi` | 4, 5 |
| Criar e entrar em salas com código; o anfitrião escolhe nível, tipo de texto e vagas | Salas e Sala | `RoomScreen`, `RoomsApi`, `RoomCreate`, `RoomSettingsPatch` | 3, 4, 5 |
| Corrida em tempo real (2 a 8 jogadores) | Corrida | `MultiplayerManager`, `MultiplayerRoom`, `MultiplayerConnection` | 2, 4 |
| Ranking dos treinos (hoje, semana, sempre) | Ranking | `RankingScreen`, `StatsApi`, função `leaderboard` no banco | 3, 4, 5 |
| Perfil com estatísticas e evolução | Perfil | `ProfileScreen`, `PlayerStats`, `StatsApi` | 3, 4, 5 |

### Requisitos não funcionais

| Requisito | Como foi atendido | Parte |
|---|---|---|
| Estável, sem travamentos | Motor recusa entradas inválidas; corrida termina mesmo se alguém cair; reconexão mantém o progresso; 74 testes automáticos | 1, 2 |
| Interface clara e minimalista | Tema escuro, poucas cores, tudo em português, funções inacabadas escondidas, layout que se adapta à janela | 5 |
| Seguro | Senha fica no Supabase Auth; token verificado na API; RLS faz cada usuário ver só os próprios dados; o ranking só expõe o resumo de cada jogador, nunca os treinos | 3 |
| Justo na competição | Métricas da corrida calculadas no servidor, não no app do jogador | 2 |

---

## Visão geral das classes

```mermaid
classDiagram
    direction LR

    class TypingSession {
        +target: str
        -_buffer
        +type_character(char, now) TypingMetrics
        +backspace(now) TypingMetrics
        +metrics(now) TypingMetrics
        +typed_text: str
    }
    class TypingMetrics {
        <<frozen dataclass>>
        +net_wpm
        +raw_wpm
        +accuracy
        +progress
    }
    TypingSession ..> TypingMetrics : cria

    class RacePhase {
        <<enum>>
        WAITING_FOR_PLAYERS
        COUNTDOWN
        IN_GAME
        COMPLETED
    }
    class MultiplayerRoom {
        +phase: RacePhase
        +apply_input(...)
    }
    class MultiplayerPlayer
    class MultiplayerManager {
        +connect()
        +handle_input()
        +disconnect()
    }
    MultiplayerManager o-- "*" MultiplayerRoom
    MultiplayerRoom *-- "2..8" MultiplayerPlayer
    MultiplayerPlayer *-- TypingSession
    MultiplayerRoom --> RacePhase

    class ApiClient {
        +api_url
        #_send(...)
        #_error_message(detail) str
    }
    class AccountApi
    class RoomsApi {
        #_error_message(detail) str
    }
    class StatsApi {
        +leaderboard(period)
        +player_stats()
    }
    ApiClient <|-- AccountApi
    ApiClient <|-- RoomsApi
    ApiClient <|-- StatsApi

    class Screen {
        <<abstract>>
        +title
        +build()* Control
        +show(page, host)
    }
    class TrainingResultScreen
    Screen <|-- TrainingResultScreen
    class FramedScreen {
        <<abstract>>
        +build() Control
        #_body()* Control
    }
    Screen <|-- FramedScreen
    FramedScreen <|-- RankingScreen
    FramedScreen <|-- ProfileScreen
    FramedScreen <|-- RoomScreen
    FramedScreen <|-- SettingsScreen

    class PlayerStats {
        <<frozen dataclass>>
        +from_sessions(rows)$ PlayerStats
    }

    class CaretRenderer {
        <<abstract>>
        +render(remaining, color)
        #_caret(char, color)*
    }
    CaretRenderer <|-- LineCaret
    CaretRenderer <|-- BlockCaret
    CaretRenderer <|-- UnderlineCaret
```

### Onde está cada conceito

| Conceito | Exemplo no projeto | Parte |
|---|---|---|
| Classe e objeto | `TypingSession`: cada treino é um objeto com seu próprio estado | 1 |
| Encapsulamento | atributos `_buffer`, `_errors` só mudam por `type_character` e `backspace` | 1 |
| Objeto imutável | `TypingMetrics` é `@dataclass(frozen=True)` | 1 |
| Exceções próprias do domínio | `ValueError` ao digitar além do texto ou criar sessão vazia | 1 |
| Composição | `MultiplayerRoom` tem jogadores; cada `MultiplayerPlayer` tem uma `TypingSession` | 2 |
| Enumeração | `RacePhase` substitui strings soltas como `"in_game"` | 2 |
| Herança | `APIModel` → todos os modelos da API; `ApiClient` → `AccountApi`, `RoomsApi`, `StatsApi`; `Screen` → `FramedScreen` → `RankingScreen`, `ProfileScreen` | 3, 4, 5 |
| Polimorfismo | `RoomsApi._error_message` sobrescreve o da base; cada `CaretRenderer` desenha o cursor de um jeito | 4, 5 |
| Classe abstrata | `Screen`, `FramedScreen` e `CaretRenderer` (`ABC` + `@abstractmethod`) | 5 |
| Propriedades calculadas | `RoomScreen.is_host`, `can_start` e `waiting_for` derivam tudo do estado da sala, sem guardar cópia | 5 |
| Template Method | `CaretRenderer.render` fixa a ordem; as subclasses só implementam `_caret`; `TextGenerator.generate` sorteia e as subclasses só implementam `_is_complete` e `_compose`; `FramedScreen.build` monta a moldura e as telas só implementam `_body` | 1, 5 |
| Factory | `caret_renderer("block")` e `text_generator("hard")` devolvem o objeto certo; `MultiplayerConnection.open()`; `PlayerStats.from_sessions(...)` | 1, 3, 4, 5 |

---

## Parte 1 — Motor de digitação

**Arquivos:** [`typerush_core/typing.py`](../typerush_core/typing.py), [`typerush_core/generator.py`](../typerush_core/generator.py), [`typerush_core/sentences.py`](../typerush_core/sentences.py), [`typerush_core/words.py`](../typerush_core/words.py) e os testes em [`tests/test_typing_engine.py`](../tests/test_typing_engine.py) e [`tests/test_text_generator.py`](../tests/test_text_generator.py).

**O que faz:** recebe cada tecla, compara com o texto alvo e calcula WPM líquido, WPM bruto, precisão, erros e progresso. É usado tanto no treino solo (no aplicativo) quanto nas corridas (no servidor): **a mesma classe, reutilizada em dois lugares**.

**Conceitos para mostrar:**
- **Classe e objeto:** `TypingSession("texto")` cria uma sessão; dois treinos são dois objetos independentes.
- **Encapsulamento:** os atributos começam com `_` (`_buffer`, `_errors`, `_corrected_errors`). Quem usa a classe não altera esses valores diretamente, só pelos métodos `type_character` e `backspace`, que garantem que os contadores fiquem coerentes.
- **Propriedade (`@property`):** `typed_text` é calculado a partir do `_buffer`, sem expor a lista interna.
- **Validação no construtor:** `__post_init__` impede criar uma sessão com texto vazio.
- **Objeto imutável:** `TypingMetrics` é `frozen=True`. Ela é uma "foto" das métricas num instante e ninguém consegue alterar depois.
- **Gerador de textos (classe abstrata + Template Method + fábrica):** cada texto junta frases originais sorteadas de um banco (`typerush_core/sentences.py`, cerca de 100 por nível), e as frases usadas há pouco não voltam logo. `TextGenerator.generate()` sempre repete o mesmo roteiro: sorteia um pedaço que não foi usado recentemente até o texto ficar completo e depois junta tudo. As subclasses só decidem *quando está completo* e *como juntar*: `SentenceBankGenerator` junta frases até um tamanho mínimo (padrão); `WordListGenerator` junta palavras soltas. A função `text_generator("hard")` escolhe e reaproveita o gerador certo, para a memória de frases recentes valer entre um texto e outro.

**Demonstração:** rodar `python -m pytest tests/test_typing_engine.py -v` e mostrar os testes de fórmula de WPM e de correção com backspace.

**Perguntas prováveis:**
- *Por que `TypingMetrics` é imutável?* Porque representa um resultado já calculado; se fosse mutável, a tela ou o servidor poderiam alterar um resultado sem querer.
- *Qual a diferença entre WPM bruto e líquido?* Bruto conta todas as teclas; líquido conta só os caracteres corretos que ficaram no texto (5 caracteres = 1 palavra).

---

## Parte 2 — Corrida multiplayer no servidor

**Arquivos:** [`backend/app/domain/multiplayer.py`](../backend/app/domain/multiplayer.py), [`backend/app/websocket/manager.py`](../backend/app/websocket/manager.py) e testes em [`tests/test_multiplayer_domain.py`](../tests/test_multiplayer_domain.py) e [`tests/test_multiplayer_manager.py`](../tests/test_multiplayer_manager.py).

**O que faz:** controla cada corrida: contagem regressiva, teclas de cada jogador, progresso ao vivo e fim da partida. As métricas são calculadas **no servidor**, então um jogador não consegue mandar um WPM falso.

**Conceitos para mostrar:**
- **Composição:** `MultiplayerManager` guarda várias salas; cada `MultiplayerRoom` tem de 2 a 8 `MultiplayerPlayer`; cada jogador tem sua `TypingSession` (a classe da Parte 1).
- **Enumeração:** `RacePhase` define as fases possíveis (`COUNTDOWN`, `IN_GAME`, `COMPLETED`…). Comparar com `RacePhase.IN_GAME` evita erro de digitação que uma string `"in_gmae"` não pegaria.
- **Responsabilidade única:** `MultiplayerRoom.apply_input` só decide se uma tecla vale (ordem, fase, limite de 30 teclas por segundo); o `MultiplayerManager` cuida das conexões e das mensagens.
- **Método estático:** `_finish_if_done` decide o fim da corrida sem depender de um objeto específico.

**Demonstração:** rodar `python -m pytest tests/test_multiplayer_manager.py -v`. Os testes mostram que a corrida termina mesmo se um jogador nunca conectar ou cair no meio.

**Perguntas prováveis:**
- *Por que validar a sequência das teclas?* Pela rede, mensagens podem chegar duplicadas ou fora de ordem; o número de sequência garante que cada tecla conta uma vez.
- *O que acontece se um jogador cair?* O progresso fica guardado na memória e ele continua de onde parou ao reconectar.

---

## Parte 3 — API, modelos e segurança

**Arquivos:** [`backend/app/api/schemas.py`](../backend/app/api/schemas.py), [`backend/app/api/routes/`](../backend/app/api/routes/), [`backend/app/core/auth.py`](../backend/app/core/auth.py), [`backend/app/core/supabase_rest.py`](../backend/app/core/supabase_rest.py) e as migrations em [`supabase/migrations/`](../supabase/migrations/).

**O que faz:** a API FastAPI recebe os pedidos do aplicativo (perfil, preferências, textos, salas, fila de partidas), valida o login e conversa com o banco no Supabase.

**Conceitos para mostrar:**
- **Herança:** `APIModel` herda de `BaseModel` (Pydantic) e define uma regra comum (`extra="forbid"`: campos desconhecidos são recusados). Todos os modelos (`RoomCreate`, `UserSettings`…) herdam dela. `SoloTrainingSessionRead` herda de `SoloTrainingSessionCreate` e só acrescenta campos.
- **Enumerações:** `CaretStyle`, `RoomStatus`, `TextDifficulty`, `TextMode` limitam os valores aceitos. Exemplo: o nível da sala (`RoomCreate.difficulty`) é um `TextDifficulty`; se o app mandar `"impossivel"`, a API recusa sem nenhum `if` escrito à mão, e o banco confere de novo dentro de `room_create`.
- **Objeto de valor imutável:** `CurrentUser` (`frozen=True`) representa o usuário logado; o token tem `repr=False` para nunca aparecer em logs.
- **Encapsulamento:** `SupabaseRest` guarda a URL e os cabeçalhos em atributos privados; as rotas só chamam `request()` e `rpc()`.
- **Segurança no banco:** as políticas RLS (Row Level Security) fazem cada usuário só enxergar os próprios dados, mesmo que alguém chame o banco direto.
- **Ranking sem vazar dados:** como o RLS esconde os treinos dos outros, o ranking usa a função `app_private.leaderboard` no banco (migration `20261203150000_leaderboard.sql`). Ela roda com permissão especial (`SECURITY DEFINER`), mas devolve só o resumo de cada jogador (nome, melhor WPM, médias) e sempre inclui a linha de quem pediu, mesmo fora do top 50. Visitantes sem login não conseguem chamá-la.
- **Mesma ideia na sala:** `room_get` e `room_list` (migration `20261203200000_room_settings.sql`) mostram o nome dos jogadores da sala sem liberar o perfil inteiro de ninguém. `room_update_settings` só aceita o anfitrião, e só antes da corrida começar.
- **Método de classe como fábrica:** `PlayerStats.from_sessions(linhas)` faz todas as contas do perfil (média, recorde, tempo total, recordes por nível) e devolve um objeto imutável (`frozen=True`). A rota `/users/me/stats` só busca os treinos e chama a fábrica.

**Demonstração:** abrir `http://127.0.0.1:8001/docs` (documentação gerada automaticamente a partir das classes de modelo) e rodar `python -m pytest tests/test_auth.py tests/test_room_schemas.py tests/test_ranking_profile.py -v`.

**Perguntas prováveis:**
- *Para que serve o Pydantic?* Ele transforma classes Python em validação: se o JSON não bate com a classe, a API responde erro 422 sem a gente escrever `if` para cada campo.
- *Onde fica a senha do usuário?* No Supabase Auth. O app nunca guarda senha; usa um token assinado que a API verifica.

---

## Parte 4 — Serviços do aplicativo

**Arquivos:** [`desktop/app/services/api_client.py`](../desktop/app/services/api_client.py), [`account.py`](../desktop/app/services/account.py), [`rooms.py`](../desktop/app/services/rooms.py), [`stats.py`](../desktop/app/services/stats.py), [`multiplayer.py`](../desktop/app/services/multiplayer.py) e [`desktop/app/auth.py`](../desktop/app/auth.py) (`DesktopAuthService`).

**O que faz:** é a ponte entre as telas e o servidor. As telas não sabem nada de HTTP: pedem "salve as preferências" e o serviço resolve.

**Conceitos para mostrar:**
- **Herança para reaproveitar código:** antes, `AccountApi` e `RoomsApi` repetiam o mesmo código de requisição. Agora a classe base `ApiClient` faz isso uma vez (URL, token, timeout, erro de rede) e as filhas só descrevem seus endpoints. O ranking e o perfil provam isso: `StatsApi` nasceu com só dois métodos (`leaderboard` e `player_stats`), herdando todo o resto.
- **Polimorfismo:** `ApiClient._error_message` devolve uma mensagem genérica; `RoomsApi` **sobrescreve** o método para traduzir códigos como `room_full` em "A sala está cheia.". O método `_send` chama `self._error_message(...)` sem saber qual classe é.
- **Exceção própria:** `ApiError` herda de `RuntimeError`, então o código antigo que trata `RuntimeError` continua funcionando.
- **Método de classe como fábrica:** `MultiplayerConnection.open(url, token)` conecta e já devolve o objeto pronto.
- **Estado interno:** `MultiplayerConnection` guarda o número de sequência das teclas e o ajusta sozinho conforme o servidor responde.

**Demonstração:** rodar `python -m pytest tests/test_desktop_classes.py -v` e mostrar o teste em que `AccountApi` e `RoomsApi` explicam o mesmo erro de jeitos diferentes.

**Perguntas prováveis:**
- *Por que `_send` começa com `_`?* É um método interno: as telas usam `get_settings`, `request` etc., e não montam requisições na mão.
- *Como adicionar um novo cliente?* Foi o que fizemos com o ranking: `class StatsApi(ApiClient)` com seus métodos; rede e erros já vêm prontos da base.

---

## Parte 5 — Interface e telas

**Arquivos:** [`desktop/app/screen.py`](../desktop/app/screen.py), [`desktop/app/results.py`](../desktop/app/results.py), [`desktop/app/caret.py`](../desktop/app/caret.py), [`ranking.py`](../desktop/app/ranking.py), [`profile.py`](../desktop/app/profile.py), [`room.py`](../desktop/app/room.py), [`settings.py`](../desktop/app/settings.py), [`widgets.py`](../desktop/app/widgets.py) e as telas em `desktop/app/` (`training.py`, `dashboard.py`, `social.py`, `settings.py`, `multiplayer.py`).

**O que faz:** telas em Flet: login, treino, resultado, painel, salas, corrida, ranking, perfil e ajustes. Tudo em português, com layout que se adapta ao tamanho da janela.

**Conceitos para mostrar:**
- **Classe abstrata:** `Screen` define o "contrato" de uma tela: ter `title` e implementar `build()`. Não dá para instanciar `Screen()` diretamente (o teste mostra o `TypeError`). O método `show()` é igual para todas e fica na base.
- **Tela como objeto:** `TrainingResultScreen` recebe as métricas no construtor e divide a montagem em métodos (`_header`, `_speed_card`, `_pace_card`, `_summary_card`), em vez de uma função gigante.
- **Polimorfismo com Template Method:** o jogador escolhe o estilo do cursor (linha, bloco ou sublinhado). `CaretRenderer.render` sempre faz "cursor e depois o resto do texto"; cada subclasse (`LineCaret`, `BlockCaret`, `UnderlineCaret`) só implementa `_caret`. A tela de treino e a prévia dos ajustes usam a mesma classe, sem nenhum `if` de estilo.
- **Fábrica:** `caret_renderer("block")` escolhe a subclasse a partir da preferência salva.
- **Herança em dois níveis (Template Method):** `FramedScreen` herda de `Screen` e monta a moldura comum (menu lateral, título e cartão do jogador). `RankingScreen`, `ProfileScreen`, `RoomScreen` e `SettingsScreen` herdam de `FramedScreen` e só implementam `_body()`, o miolo da tela. A moldura foi feita uma vez e reaproveitada quatro vezes. O `heading` do perfil é uma `@property` que mostra o nome do jogador.
- **Estados da tela:** `RankingScreen` mostra "carregando", erro, lista vazia ou o ranking, conforme os dados recebidos no construtor; o pódio segue o mockup (2º, 1º, 3º) e a linha "VOCÊ" fica fixa no fim quando o jogador está fora do top 50.

**Demonstração:** abrir o app (`Iniciar-TypeRush.bat`), fazer um treino até a tela de resultado, ir em Ajustes, trocar o estilo do cursor e mostrar a prévia mudando. Depois abrir Ranking (trocar entre Hoje, Semana e Sempre) e Perfil.

**Perguntas prováveis:**
- *Qual a vantagem do cursor polimórfico?* Para criar um novo estilo basta uma nova subclasse; o código do treino e dos ajustes não muda.
- *Todas as telas já são classes?* Quase. Resultado, ranking, perfil, sala e ajustes já são; treino, painel e o lobby ainda são funções que montam a tela. O próximo passo natural é transformar essas três em subclasses de `FramedScreen`.
- *A tela da sala fala com a API?* Não. `RoomScreen` só desenha e recebe *callbacks* (`on_ready`, `on_start`, `on_settings`…). Quem chama a API é a tela de salas. Assim a mesma classe serve para o anfitrião e para os convidados, e dá para testar sem servidor.

---

## Como rodar para a apresentação

1. Instalar dependências (uma vez): ver a seção *Preparação* do [README](../README.md).
2. Dar dois cliques em `Iniciar-TypeRush.bat`: ele sobe a API e abre o aplicativo.
3. Testes automatizados: `python -m pytest -v` (todos devem passar).

Ensaiem a apresentação com o app aberto antes do dia: login e salas dependem de internet, porque o banco fica no Supabase.
