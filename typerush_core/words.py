"""Listas de palavras em português usadas para gerar os textos de treino e corrida."""

# Leve: palavras curtas e comuns, sem acento.
EASY_WORDS = (
    "a o e de do da em um uma para com por que se no na os as mas ou ao seu sua "
    "mais bem sim pois vez dia ano casa mesa sala porta rua bairro cidade "
    "mundo terra mar rio sol lua vento chuva fogo luz cor azul verde roxo preto "
    "branco claro forte leve alto baixo novo velho bom belo certo junto longe perto "
    "hoje cedo tarde noite agora logo antes depois sempre nunca muito pouco tudo nada "
    "algo cada outro mesmo todo quando onde como quem qual tanto quase ainda "
    "ler ver ter ser dar ir vir pegar levar fazer dizer andar correr pular nadar "
    "jogar ganhar perder tentar voltar abrir fechar subir descer olhar pensar "
    "falar ouvir comer beber dormir sonhar viver amar cantar sorrir "
    "pai filho filha amigo time jogo bola carro trem barco livro papel caneta "
    "aula prova nota tema ideia plano passo ponto linha letra texto frase tecla "
    "dedo olho boca nariz perna rosto cabelo gato cachorro peixe pato "
    "flor folha fruta pera uva figo milho arroz leite queijo bolo doce pao "
    "chave porta janela parede teto cama mesa copo prato garfo faca colher"
).split()

# Intermediário: palavras do dia a dia, com acentos.
MEDIUM_WORDS = (
    "você também então porque sempre trabalho escola família tempo pessoa lugar "
    "momento história caminho exemplo verdade cabeça coração palavra questão "
    "governo problema começo memória notícia pergunta resposta atenção ação "
    "música rádio vídeo câmera número página difícil fácil rápido lento possível "
    "útil último próximo público próprio simples comum grande pequeno melhor pior "
    "primeiro segundo terceiro algumas muitas várias outras poucas nenhuma "
    "começar terminar continuar aprender ensinar estudar escrever digitar "
    "conhecer lembrar esquecer encontrar procurar escolher mostrar entender "
    "precisar conseguir acreditar perguntar responder chegar partir esperar "
    "manhã amanhã ontem semana horário relógio minuto segundo início final "
    "computador teclado tela mouse janela arquivo programa sistema conta senha "
    "jogador partida corrida vitória derrota recorde ritmo velocidade precisão "
    "ônibus avião estação viagem cidade região país estado bairro praça mercado "
    "água café pão feijão maçã limão açúcar salada almoço jantar lanche "
    "irmão irmã avó avô criança jovem adulto colega professor aluno equipe "
    "saúde corpo mão braço pé olho ouvido sorriso alegria saudade coragem "
    "árvore floresta pássaro animal natureza oceano montanha estrela planeta "
    "também até após sobre entre durante contra através depois enquanto"
).split()

# Avançado: palavras longas e menos frequentes.
HARD_WORDS = (
    "desenvolvimento responsabilidade conhecimento comunicação organização "
    "possibilidade característica experiência importância consequência "
    "independência transformação extraordinário imprescindível inconfundível "
    "paralelepípedo arquitetura engenharia matemática programação algoritmo "
    "encapsulamento polimorfismo herança abstração interface implementação "
    "otimização sincronização autenticação configuração infraestrutura "
    "excepcional perspicaz meticuloso inigualável indubitavelmente sobretudo "
    "concomitante contemporâneo heterogêneo homogêneo idiossincrasia "
    "acessibilidade sustentabilidade biodiversidade empreendedorismo "
    "persistência resiliência disciplina concentração determinação "
    "aperfeiçoar compreender estabelecer reconhecer desenvolver aprimorar "
    "questionar argumentar interpretar demonstrar investigar documentar "
    "fotografia biblioteca laboratório universidade departamento coordenação "
    "atmosfera hemisfério temperatura eletricidade magnetismo velocidade "
    "parágrafo vocabulário pontuação acentuação ortografia gramática "
    "espontâneo simultâneo instantâneo rigoroso cauteloso ambicioso generoso "
    "excelência eficiência consistência frequência sequência coerência "
    "computacional tecnológico científico econômico histórico geográfico"
).split()
