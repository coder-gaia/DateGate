# DateGate

- Leia o [plano](plan.md) e o estado do Git antes de editar. Preserve alterações existentes e siga os critérios de aceite do milestone ativo.
- O monorepo usa `uv` e `uv.lock` na raiz para Python, e `npm` e `web/package-lock.json` para React. Execute os comandos dos [READMEs](README.md) a partir da raiz.
- Mantenha o motor independente da interface HTTP e da web. CLI e API compartilham o motor, e o frontend consome o contrato de relatório.
- Atualize os testes pertinentes, o checklist do plano e as versões em português e inglês do README quando houver mudança funcional. Use apenas dados sintéticos nos exemplos públicos.
- Faça um Conventional Commit por milestone concluído, com título em inglês e corpo breve em pt-BR. Use a identidade Git confirmada do proprietário e omita trailers de coautoria ou colaboração de ferramentas.
- Após o M0, trabalhe em ciclos de dois milestones e entregue um roteiro de testes ao fim de cada ciclo. Faça push para a branch acordada e publique a demonstração conforme a autorização para o ciclo.
