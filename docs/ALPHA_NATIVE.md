# Alpha nativa — Windows e Android

Primeiro marco: distribuir a base existente Luanti 5.18.0 (C++) e VoxeLibre integral (Lua), não uma cópia 1:1 do Minecraft Beta 1.8.1. O motor experimental `lua-engine/` e a distribuição anterior são preservados. Esta branch de integração não substitui main.

## Pacotes de teste

No GitHub Actions, workflow **Base3D Alpha - Android e Windows**, selecionar uma execução concluída com sucesso:
- Android: baixar Base3D-Alpha-Android, extrair o ZIP e instalar Base3D-Alpha-arm64-v8a.apk (ARM64) ou Base3D-Alpha-armeabi-v7a.apk (ARM 32 bits). Escolher VoxeLibre, criar mundo e jogar. Android API 21+ segundo a configuração upstream; desempenho e compatibilidade física não confirmados.
- Windows: baixar Base3D-Alpha-Windows-x64, extrair tudo e executar JOGAR-VOXELIBRE.bat; selecionar VoxeLibre e criar um mundo.

O APK tem ID provisório br.com.srtristesad.base3d.alpha, não substitui o Luanti oficial. A assinatura de teste é gerada por execução: para atualizar com outra build pode ser necessário desinstalar a anterior, o que pode apagar mundos; exportar backup primeiro. Não é assinatura comercial, não é AAB de loja. O nome provisório Base3D Alpha não é uma decisão de marca final.

## Critérios de aceite

1. Build Android com C++ upstream e ambos APKs assinados, verificados e com o jogo completo incorporado; pacote Windows com o motor oficial.
2. Em aparelhos físicos: instalar, abrir, criar mundo, minerar, colocar bloco, crafting, salvar, sair, reabrir e verificar controles e desempenho.
3. Registrar falhas e só declarar Alpha jogável após teste real. CI verde não substitui homologação.
4. Depois da base jogável, alterações incrementais de gameplay e motor C++ visando a experiência Beta 1.8.1, sem ativos proprietários.

## Fontes e licenças

Motor: https://github.com/luanti-org/luanti/tree/e8f12bf1b93245cfc479ea21787beb1ec472cce9 (LGPLv2.1+). Jogo: https://github.com/VoxeLibre/VoxeLibre/tree/4492ce6ff8d856daa4567abe2ea689f4e7a39842 (GPLv3+, mídia com licenças próprias). Jogo inteiro e avisos originais incluídos; patch Android e revisões acompanham os APKs. Dependências nativas seguem o downloader oficial do Luanti, ainda não fixado por hash. Antes de distribuir externamente, revisar licenças de todas as dependências e disponibilizar fontes correspondentes conforme exigido; somente testes privados nesta etapa.
