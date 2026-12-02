# Referência visual do TypeRush

Este documento transforma os três mockups fornecidos para o TypeRush em critérios de implementação. Eles são a referência visual do produto; componentes novos devem seguir este guia e telas existentes devem convergir para ele durante as próximas etapas.

## Linguagem visual compartilhada

- Tema escuro com fundo quase preto, superfícies em carvão e bordas finas de baixo contraste.
- Roxo para ações primárias, seleção ativa e identidade da marca; ciano/verde-água para cursor, progresso, acertos e estados positivos.
- Tipografia sem serifa compacta na navegação e nos formulários. Tipografia monoespaçada no texto de digitação, cursor, métricas e trechos de código.
- Hierarquia enxuta: rótulos pequenos em caixa alta, títulos curtos, números de métricas em destaque e descrições secundárias em cinza.
- Cards densos, alinhados em uma grade regular, com raios discretos, espaçamento consistente e separadores sutis.
- A marca usa “TypeRush” com detalhe roxo/ciano e linguagem de terminal, sem transformar todos os elementos em decoração.
- Estados de foco, seleção, erro, sucesso, carregamento, vazio e desabilitado devem ser visíveis e coerentes entre as telas.

As cores no código devem ser centralizadas em tokens compartilhados. Valores de referência iniciais: fundo `#0B0D12`, cartão `#13151C`, texto `#F2F3F7`, texto secundário `#898D9A`, roxo `#9471FF` e ciano `#42CAD4`. Ajustes devem ser feitos em conjunto para preservar contraste e consistência.

## Áreas cobertas pelos mockups

### Produto principal e treino

O mockup de UI define dashboard, treino solo, resultado/performance, corrida multiplayer com contagem regressiva e corrida ao vivo, além de estados de conclusão, reconexão e erro. O treino prioriza o texto em monoespaçada, o cursor e as métricas ao vivo; o resultado combina WPM em destaque, evolução de ritmo, precisão e resumo da sessão.

### Conta e preferências

O mockup de conta define login, cadastro e configurações. Login/cadastro têm formulário focado, validação junto aos campos, recuperação de senha, visibilidade/força de senha e opções de autenticação social. Configurações apresentam navegação lateral por categorias e prévia ao vivo para opções de digitação, aparência, som, teclado, conta e privacidade.

### Recursos sociais

O mockup social define lobby multiplayer, descoberta e entrada em salas, criação de sala privada, configuração da corrida, convite/código, lista de participantes e estados de prontidão. Também define leaderboard com filtros e perfil público com histórico, gráficos, recordes e conquistas. A navegação autenticada usa barra lateral compacta e cabeçalho global com busca, notificações e perfil.

## Comportamento responsivo

Os PDFs são referências de composição para desktop. Em larguras menores, a implementação deve preservar a ordem e a prioridade do conteúdo, reorganizando a grade:

- Navegação lateral vira barra compacta ou menu recolhível; não deve empurrar o conteúdo para fora da janela.
- Colunas de dashboard, sala, leaderboard e perfil empilham-se; cards mantêm largura disponível e não impõem larguras fixas.
- Métricas passam para duas colunas e depois uma coluna quando necessário. Texto, nomes, códigos e títulos devem quebrar linha ou truncar com acesso ao valor completo.
- Formulários e ações ocupam a largura disponível; grupos de botões podem quebrar linha sem sobreposição.
- Corrida mantém texto e progresso legíveis; tabelas e listas devem permitir adaptação sem cortar controles ou valores importantes.
- Estados vazios, carregando, erro e conclusão também devem ser verificados em tamanhos estreitos, não apenas a tela ideal.

Não esconder informação importante para caber. Reordenar, empilhar e oferecer scroll no conteúdo da página são as adaptações preferidas.

## Critérios de aceite visual e funcional

1. Cada tela nova corresponde a uma área e um estado descritos acima.
2. Ações visíveis têm comportamento funcional e feedback de carregamento, sucesso ou falha.
3. Formulários validam campos e apresentam o erro junto ao campo afetado.
4. Nenhum controle, texto, métrica ou card transborda em larguras suportadas.
5. Navegação e identidade mantêm os mesmos tokens, espaçamentos e estados entre conta, jogo e social.
6. A revisão visual cobre pelo menos um tamanho desktop e um tamanho estreito para cada fluxo alterado.

## Estado atual do projeto

O treino solo, a tela de resultados persistidos, a corrida multiplayer, login/cadastro Supabase, dashboard autenticado com histórico recente, preferências de digitação e lobby/salas já existem em níveis iniciais. A migration `solo_sessions` foi aplicada e verificada na stack local; RLS permite leitura/inserção do próprio usuário autenticado. Recuperação de senha, OAuth, persistência de sessão, categorias adicionais de configurações, leaderboard e perfil ainda precisam ser implementados ou integrados. A tela de resultado pode evoluir para se aproximar mais da composição de performance do mockup, mantendo dados reais.

## Fontes visuais

- `TypeRush UI mockups.pdf` — dashboard, treino, performance e corrida.
- `TypeRush Conta mockups.pdf` — autenticação e preferências.
- `TypeRush Social Mockups.pdf` — lobby, salas, leaderboard e perfil.
