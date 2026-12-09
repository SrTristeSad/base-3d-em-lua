# Teste integrado do motor nativo

Execute na raiz do projeto depois de compilar `luantiserver`:

```sh
python3 scripts/smoke_native.py --server engine/luanti/bin/luantiserver --game games/voxelibre
```

O script cria dois mundos temporários exclusivos, um de sobrevivência e outro
criativo. Cada mundo passa por dois processos independentes: criação e
reabertura. O segundo processo carrega o mapa do disco, sem gerar os blocos de
teste novamente. O servidor fica restrito a `127.0.0.1`; não publica servidor.

Verificações realizadas no motor C++ e no VoxeLibre reais:

- Carregamento do jogo e do modo escolhido, com fome e dano configurados.
- Registro dos blocos, ferramentas, mobs e módulos essenciais.
- Receitas de tábuas, gravetos, bancada, picareta e fornalha, incluindo consumo
  de ingredientes; receitas de fundição e combustível.
- Geração de terreno V7, colocação e remoção de nós.
- Construção de um baú e persistência de seu inventário, orientação, metadados,
  desgaste e metadados da ferramenta; dados do mod e horário do mundo.
- Testes unitários fornecidos pelo VoxeLibre, em um terceiro mundo temporário.

O resultado só passa com saída normal do processo e relatório explícito de
sucesso de cada etapa. O resumo dos testes do VoxeLibre também precisa conter
ao menos um teste e nenhuma falha. Timeout, ausência do relatório ou erro Lua
fazem o comando falhar. Os mundos são removidos ao terminar; os relatórios ficam
em `native-build/smoke-logs` (ou no caminho indicado por `--logs`).

O teste não simula um jogador nem valida câmera, controles, interface,
renderização, combate, comportamento dos mobs, FPS ou instalação Android.
Registro de um recurso confirma que ele carregou, não que todas as suas
interações foram exercitadas. A validação de inventário usa um baú real, não o
inventário de um jogador. A receita de fundição é validada sem aguardar uma
fornalha em funcionamento.

O mod `base3d_smoke` pertence somente aos mundos descartáveis de teste e não
deve ser incluído na distribuição do jogo.
