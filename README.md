# Base3D — Luanti C++ + VoxeLibre

Base3D usa o motor **Luanti em C++** e o jogo **VoxeLibre completo em Lua** para entregar uma experiência de construção e sobrevivência próxima de Minecraft. O desenvolvimento ativo está nesta versão nativa; os experimentos anteriores em Lua/LÖVR continuam preservados.

## Alpha 0.1.0-alpha.2

Esta rodada acrescenta controles familiares, idioma inicial português brasileiro, empacotamento com preferências persistentes, correções Android e testes que abrem e reabrem mundos reais. O motor e o jogo têm revisões fixas; não baixamos um jogo diferente a cada compilação.

**Validação local:** motor C++ compilado; 338 testes individuais do servidor upstream passaram, além dos seis casos Catch2; 25 testes dos scripts passaram; sobrevivência e criativo passaram por criação e reabertura de mundos; os três testes unitários incluídos no VoxeLibre passaram. São resultados automatizados, não uma medição de FPS ou um teste em telefone físico. A situação dos pacotes de cada commit está no [workflow nativo](../../actions/workflows/base3d-native.yml).

### Conteúdo do jogo

O VoxeLibre fornece mineração e colocação de blocos, inventário, crafting 2×2 e bancada 3×3, fornalhas, ferramentas, fome e vida, criaturas, agricultura, camas, encantamentos, redstone, Nether, End e multiplayer. Esses sistemas são do projeto upstream; não foram recriados nem são de autoria exclusiva do Base3D. Todos os mods, texturas, sons, modelos e créditos são incluídos.

VoxeLibre é um jogo independente, com diferenças de conteúdo, comportamento e geração em relação a Minecraft. Não representa compatibilidade com mundos, mods ou servidores Minecraft. Os saves antigos de LÖVR também não são convertidos automaticamente.

## Baixar e jogar

Abra [Actions — Base3D native C++ alpha](../../actions/workflows/base3d-native.yml), escolha uma execução concluída com sucesso e baixe os **Artifacts** da plataforma desejada. O ZIP automático do código no GitHub não inclui os submódulos nem substitui o pacote jogável.

### Windows 64 bits

1. Baixe **Base3D-native-alpha-Windows-x64** e extraia toda a pasta.
2. Execute `JOGAR-BASE3D.bat`.
3. No menu local, crie um mundo de VoxeLibre. Para sobrevivência, deixe **Criativo** desmarcado e **Dano** ativado. Para construção livre, marque **Criativo**.
4. Selecione o mundo e jogue.

O lançador cria `minetest.conf` na primeira execução, usando `configs/base3d.conf`, e preserva as preferências depois disso. `JOGAR-VOXELIBRE.bat` funciona como outro nome para o mesmo lançador.

### Android

Baixe **Base3D-native-alpha-Android-debug**. O artefato contém APKs separados por arquitetura: `arm64-v8a` para ARM 64 bits, `armeabi-v7a` para ARM 32 bits, e versões `x86`/`x86_64`. Instale somente o APK correspondente ao aparelho. O jogo já vem dentro dele; a primeira abertura extrai seus arquivos.

O aplicativo tem identificador `com.srtristesad.base3d`, independente do Luanti. Os controles de toque automáticos do motor são mantidos. **São APKs de desenvolvimento:** a chave debug pode mudar entre compilações, impedindo atualização por cima da anterior. Faça backup dos mundos antes de remover uma instalação. Uma assinatura estável de distribuição e testes de instalação/atualização em aparelhos ainda são necessários.

## Controles no PC

| Ação | Tecla ou botão inicial |
|---|---|
| Andar | W, A, S, D |
| Olhar | Mouse |
| Pular | Espaço |
| Agachar | Shift esquerdo |
| Correr | Ctrl esquerdo + movimento para frente; depende da fome |
| Inventário | E |
| Quebrar/minerar | Botão esquerdo do mouse |
| Colocar/usar | Botão direito do mouse |
| Barra rápida | 1–9 ou roda do mouse |
| Soltar item | Q |
| Alternar câmera | F5 |
| Captura de tela | F2 |
| Informações de depuração | F3 |
| Chat / alternar exibição do chat | T / F8 |
| Pausar / menu | Esc |

Os botões de gamepad upstream foram preservados. As teclas podem ser alteradas nas configurações. Preferências já salvas têm prioridade sobre os novos padrões. O alcance inicial é 128 blocos no PC e 64 no Android; são valores ajustáveis, sem promessa de desempenho em aparelhos específicos.

## Mundos e atualizações

No pacote portátil Windows, mundos ficam em `worlds/` e preferências em `minetest.conf`. Feche o jogo, faça backup e copie esses dados para a nova pasta ao atualizar. Confira os mundos antes de apagar a instalação anterior. Nunca misture as pastas do protótipo LÖVR com os saves Luanti.

## Código e compilação

```sh
git clone --recurse-submodules https://github.com/SrTristeSad/base-3d-em-lua.git
cd base-3d-em-lua
python3 -m unittest discover -s tests/voxelibre -v
python3 scripts/prepare_native.py --check
python3 scripts/prepare_native.py
```

O script aplica mudanças verificadas aos fontes do submódulo; é esperado que `engine/luanti` apareça modificado após prepará-lo. Não muda o commit upstream fixado nem o código do VoxeLibre. Leia [compilação, testes e critérios da Alpha](docs/BASE3D_NATIVE_ALPHA.md) para construir o executável, instalar o jogo e testar.

| Caminho | Responsabilidade |
|---|---|
| `engine/luanti/` | Luanti 5.18.0, revisão `e8f12bf1b93245cfc479ea21787beb1ec472cce9` |
| `games/voxelibre/` | VoxeLibre, revisão `4492ce6ff8d856daa4567abe2ea689f4e7a39842` |
| `scripts/prepare_native.py` | Defaults C++, identidade e empacotamento de assets Android |
| `configs/base3d.conf` | Preferências iniciais do pacote Windows |
| `scripts/package_voxelibre.py` | Pacote Windows, lançadores, créditos e manifesto de fontes |
| `scripts/smoke_native.py` | Mundos descartáveis, receitas, geração e persistência |
| `scripts/smoke_client.py` | Cliente gráfico, conexão e inventário inicial do jogador |
| `scripts/verify_android_apks.py` | Conteúdo, integridade e arquiteturas do APK |

## Histórico preservado

O [motor experimental Lua](lua-engine/README.md), `src/`, `main.lua` e a [branch legacy/lovr-phase-10](../../tree/legacy/lovr-phase-10) continuam disponíveis. Não são requisitos do motor C++ atual. A [distribuição com Luanti oficial pré-compilado](../../actions/workflows/voxelibre-windows.yml) também permanece como alternativa. Consulte [a migração anterior](docs/MIGRACAO_VOXELIBRE.md) e [o arquivo LÖVR](docs/README_LOVR_ARCHIVE.md).

## Créditos e licenças

Motor: [Luanti](https://github.com/luanti-org/luanti), LGPL-2.1 ou posterior. Jogo: [VoxeLibre](https://github.com/VoxeLibre/VoxeLibre), GPL-3.0 ou posterior; as mídias têm licenças próprias descritas em `games/voxelibre/LEGAL.md`. Preserve `CREDITS.md`, `LICENSE.txt`, os avisos upstream e o acesso aos fontes correspondentes. Os manifestos dos pacotes identificam a revisão do Base3D e as revisões upstream utilizadas.
