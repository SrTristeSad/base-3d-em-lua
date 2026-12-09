# Alpha nativa Base3D — desenvolvimento e validação

## Escopo

C++: motor Luanti, renderização, rede, física, armazenamento e geração.
Lua: gameplay VoxeLibre completo. A mudança de motor não consiste em traduzir todos os mods para C++.

A Alpha 0.1.0-alpha.2 prioriza uma base de sobrevivência e construção utilizável, com controles familiares e saves testados. Conteúdo e mídia upstream são preservados. Cubic Chunks e ideias próprias futuras continuam fora desta rodada.

## O que foi implementado

- Fontes e jogo fixados por submódulos Git.
- Defaults nativos: português brasileiro, VoxeLibre selecionado, alcance 128 no PC/64 no Android e atalhos E/Ctrl/F2/F3/F5 sem conflitos.
- Perfil inicial Windows copiado apenas quando não existe configuração do jogador.
- Manifesto que distingue motor oficial de compilação própria e identifica fontes, revisões e hashes.
- Android com applicationId separado, authorities dos providers derivadas desse ID e compartilhamento de arquivos coerente.
- versionCode Android crescente por execução do workflow, para disparar a atualização dos assets; namespace Java upstream preservado.
- Assets Android contendo o jogo e referências aos fontes, com licenças e créditos.
- Hash SHA256 fixado para as bibliotecas nativas Android usadas pelo CI.
- Testes de scripts, mundo real em servidor, entrada de jogador com cliente gráfico e inspeção das APKs.

`prepare_native.py --check` valida todas as âncoras sem escrever. A preparação é idempotente para os mesmos parâmetros; uma revisão upstream diferente ou âncora inesperada faz o script falhar antes de aplicar os patches. O número Android pode aumentar na mesma árvore preparada. Os patches alteram somente a cópia de trabalho do motor; o gitlink continua na revisão publicada upstream.

## Compilar no Linux

Após clonar com `--recurse-submodules`, em Ubuntu com sudo disponível:

```sh
python3 scripts/prepare_native.py
cd engine/luanti
source util/ci/common.sh
install_linux_deps libluajit-5.1-dev xvfb xauth libgl1-mesa-dri
cd ../..
cmake -S engine/luanti -B engine/luanti/build \
  -DCMAKE_BUILD_TYPE=Release -DENABLE_LTO=OFF -DRUN_IN_PLACE=ON \
  -DBUILD_SERVER=ON -DENABLE_UPDATE_CHECKER=OFF -DVERSION_EXTRA=base3d-alpha.2
cmake --build engine/luanti/build --parallel 2
```

Para jogar sem duplicar os arquivos do jogo:

```sh
LUANTI_GAME_PATH="$PWD/games" engine/luanti/bin/luanti --gameid voxelibre
```

O motor pode incluir o jogo de desenvolvimento `devtest`; o default do Base3D seleciona VoxeLibre. O modo run-in-place guarda dados junto à árvore do motor. O caminho do jogo usado pelos testes é verificado para evitar testar uma cópia diferente por engano.

## Executar a validação

Na raiz do repositório:

```sh
python3 -m unittest discover -s tests/voxelibre -v
engine/luanti/bin/luanti --run-unittests
python3 scripts/smoke_native.py --timeout 240
xvfb-run -a python3 scripts/smoke_client.py \
  --client engine/luanti/bin/luanti --game games/voxelibre --timeout 180
```

O smoke do servidor cria mundos descartáveis de sobrevivência e criativo e abre cada um em dois processos separados. Valida receitas/consumo de ingredientes, fundição e combustível pela API, geração V7, blocos, baú, inventário de baú, desgaste, metadados, horário e mod storage. O segundo processo apenas carrega os blocos, sem regenerar o trecho testado. Há ainda uma execução dos testes fornecidos pelo próprio VoxeLibre. Relatório positivo, token único e saída normal são obrigatórios; timeout ou relatório ausente falham.

O smoke gráfico abre o cliente com renderização por software em uma instalação temporária e conecta um jogador ao mundo local. Confirma inventário de 36 espaços, crafting 2×2, barra rápida de nove espaços e jogador vivo. Não simula cliques, combate ou movimentação; não mede FPS e não substitui a avaliação visual.

Relatórios ficam em `native-build/smoke-logs/` e `native-build/client-logs/`; no CI, são enviados no artefato **Base3D-native-test-reports**. Os mods de smoke test do Base3D não entram nos pacotes de distribuição. O módulo upstream `vl_unittests` é preservado, desativado por padrão.

### Resultados locais desta rodada

- Build Release do servidor C++ concluído, com Lua 5.1 incluída no motor e SQLite estática neste ambiente de teste.
- 338 testes individuais do servidor upstream aprovados; seis casos Catch2 também aprovados.
- 25 testes Python de preparação, empacotamento e inspeção de APK aprovados.
- Sobrevivência: criação e reabertura aprovadas.
- Criativo: criação e reabertura aprovadas.
- VoxeLibre upstream: três testes aprovados.

O CI normal usa LuaJIT. Os resultados locais não são um benchmark do pacote final. A execução do cliente gráfico e os pacotes Windows/Android devem ser conferidos no workflow do commit correspondente.

## Windows e Android

O [workflow nativo](../.github/workflows/base3d-native.yml) contém os comandos completos. Windows usa o cross-compiler upstream e seus downloads com verificação SHA256; o empacotador recebe a revisão do projeto e um perfil inicial. `wine --version` do executável e descoberta do jogo complementam a compilação; não são teste manual de gameplay em Windows.

Android usa Java 17, NDK/Gradle fixados no Luanti selecionado e bibliotecas pré-compiladas com hash verificado. `prepare_native.py --android --build-number N` altera o versionCode para `5180100 + N`; no CI, N é `GITHUB_RUN_NUMBER` deste workflow. Não reinicie a numeração sem aumentar essa base. Uma release própria precisa de política de versão e chave de assinatura estável. Usar o mesmo versionCode em duas revisões com assets diferentes pode impedir a reextração do conteúdo; portanto aumente N ao distribuir nova versão.

O CI executa `verify_android_apks.py` e `apksigner verify`. A inspeção exige assets, mods, mídias, licenças, ZIPs íntegros e bibliotecas ELF da arquitetura correta. O relatório separa essas verificações de uma execução em aparelho; o script de inspeção não afirma que testou runtime nem a assinatura, que é conferida pelo passo específico do apksigner.

Os APKs debug usam chaves de desenvolvimento geradas no runner. Eles são úteis para teste, mas duas compilações podem não atualizar uma à outra. Não remova uma instalação com mundos sem backup. Assinatura de distribuição não foi criada nem colocada no repositório.

## Critérios que ainda exigem teste de jogador

- Jogar no Windows e em Android físicos: toque/mouse, câmera, mineração, colocação, interface, crafting e fornalha em funcionamento.
- Combate, IA das criaturas, agricultura, morte/respawn, dimensões e uma sessão multiplayer real.
- Medir FPS, memória, bateria e tempo de abertura em aparelhos modestos.
- Validar instalação e atualização com assinatura estável, preservando mundos e preferências.

A existência dos mods não equivale à aprovação de todas essas situações. Os testes automatizados acrescentados cobrem inicialização, registros, receitas e persistência; a Alpha continua identificada como desenvolvimento até as verificações em dispositivos.

## Manutenção e fontes

Ao atualizar um submódulo, revise as âncoras, constantes de revisão, licenças e hashes; rode a suíte antes de distribuir. Não substitua o jogo completo por um conjunto mínimo de mods apenas para facilitar compilação. Consulte `BUILD_MANIFEST.json` no Windows e `BASE3D_BUILD.json`/`BASE3D_SOURCE.txt` nos assets Android para identificar os fontes correspondentes. O código experimental Lua/LÖVR e seus saves permanecem separados desta implementação.
