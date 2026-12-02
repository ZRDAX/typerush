INSERT INTO public.typing_texts (id, title, content, language, difficulty)
VALUES
    (
        '30000000-0000-4000-8000-000000000001',
        'Calma no teclado',
        'Digite com calma e mantenha o ritmo.',
        'pt-BR',
        'easy'
    ),
    (
        '30000000-0000-4000-8000-000000000002',
        'Uma linha de cada vez',
        'Uma linha de cada vez, a prática fica mais leve.',
        'pt-BR',
        'easy'
    ),
    (
        '30000000-0000-4000-8000-000000000003',
        'Ritmo constante',
        'O ritmo constante ajuda a manter a precisão durante todo o treino.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000004',
        'Precisão primeiro',
        'A velocidade aparece quando cada movimento encontra seu lugar no teclado.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000007',
        'Atenção ao ritmo',
        'Uma sequência tranquila ajuda os dedos a encontrar o ritmo sem perder a atenção nas palavras.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000008',
        'Pausa necessária',
        'Uma pausa curta entre as sessões mantém a postura confortável e a mente pronta para continuar.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000009',
        'Movimentos leves',
        'Movimentos leves e consistentes ajudam a digitar com mais confiança ao longo do treino.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000010',
        'Pequenas melhorias',
        'Cada exercício revela um detalhe que pode ser ajustado para deixar a próxima tentativa melhor.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000011',
        'Olhos no texto',
        'Acompanhe cada linha com calma e deixe as mãos seguirem o texto sem apertar as teclas com força.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000012',
        'Prática consciente',
        'Praticar com atenção torna mais fácil perceber os erros e corrigir o caminho durante a escrita.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000013',
        'Teclas familiares',
        'Com o tempo, as teclas ficam mais familiares e a digitação ganha fluidez sem deixar a precisão.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000014',
        'Constância diária',
        'Alguns minutos de prática constante ajudam a construir bons hábitos e manter o progresso visível.',
        'pt-BR',
        'medium'
    ),
    (
        '30000000-0000-4000-8000-000000000005',
        'Treino deliberado',
        'Treinar com atenção transforma pequenos ajustes em hábitos consistentes e confiáveis.',
        'pt-BR',
        'hard'
    ),
    (
        '30000000-0000-4000-8000-000000000006',
        'Controle e fluidez',
        'Controle, fluidez e precisão se constroem com repetição consciente, pausas curtas e foco.',
        'pt-BR',
        'hard'
    )
ON CONFLICT (id) DO NOTHING;
