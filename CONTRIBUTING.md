# Contribuindo para o TypeRush

## Fluxo de trabalho

1. Crie uma branch a partir da branch principal atual (`main` ou `master`).
2. Use prefixos claros: `feat/`, `fix/`, `refactor/`, `docs/` ou `chore/`.
3. Faça commits pequenos, com mensagens no formato `tipo: resumo` (por exemplo, `fix: evita repetir texto no treino`).
4. Abra um pull request e descreva o motivo, o comportamento alterado e como foi verificado.
5. Aguarde a verificação de CI e revise o diff antes do merge.

Não faça push direto na branch principal quando houver fluxo de pull request configurado. Não use force push na branch principal.

## Qualidade

Antes do pull request, execute:

```powershell
ruff check backend desktop typerush_core tests
pytest -q
```

Para alterações de interface, verifique também os estados relevantes e larguras de janela suportadas. Para alterações de banco, desenvolva e valide migrations no Supabase local; não aplique migrations em produção a partir de um pull request.

## Segurança e implantação

- Nunca versione `.env`, tokens, chaves privadas, credenciais, dados de usuários ou dumps de produção.
- CI roda sem credenciais do Supabase e sem acesso de escrita ao repositório.
- Mudanças de banco devem ser versionadas em `supabase/migrations` e revisadas antes de qualquer publicação remota.
- Seed de demonstração é para desenvolvimento/staging; não deve ser aplicado à produção.
- Não configure deploy automático de produção até existir ambiente remoto de staging, secrets protegidos e revisão do fluxo de migrations.

## Configuração recomendada do repositório

Quando o repositório estiver conectado ao GitHub, configure a branch principal para exigir o status `Python 3.12`, `Python 3.13` e `Python 3.14` antes do merge. Bloqueie force push e exclusão da branch principal. Exija revisão de pull request quando houver outros contribuidores. Esses controles são configurações do GitHub e não podem ser definidos por arquivos locais.
