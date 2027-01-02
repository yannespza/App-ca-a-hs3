# Descobertas técnicas – Hunting Simulator 3 (atualizado 02/12/2026)

## Ambiente

- Steam, Windows, offline. Jogo: <biblioteca da Steam>\steamapps\common\HS3 | Save: %LOCALAPPDATA%\HS3
- Versão do jogo 1.0.0-481; Unreal Engine 5.7 (base Lyra).
- UE4SS v4.0.0 (12/11/2026) em HS3\Binaries\Win64\ue4ss. Tem o sistema novo de ações atrasadas (LoopInGameThreadWithDelay, ExecuteInGameThreadWithDelay, CancelDelayedAction).
- Raio-X em ue4ss\CXXHeaderDump (HS3CoreRuntime, HS3AnimalsRuntime, HS3WeaponsRuntime, HS3CompanionsRuntime, HS3VehiclesRuntime, NSGUINavigation, EnvironmentManagerRuntime).

## Validado na prática ✅

| Função | Como | Resultado |
|---|---|---|
| Ler dinheiro | HS3StoreSaveGame.CurrencyTypeList | OK (a cada 1 s) |
| Ler reputação ("XP") e pontos de campo | HS3ReputationSaveSlotChunk.ReputationSaveDataPerMap[mapa].ReputationPerVendor · HS3StoreSaveGame.LevelSpecificCurrencies[mapa].Currencies | OK, mas são mapas dentro de mapas: lidos só a cada 10 s (v0.1.26) |
| Posição do jogador | HS3PlayerController.Pawn:K2_GetActorLocation() (cm) | OK |
| Nome do jogador | HS3PlayerController.PlayerState:GetPlayerName() → nome do jogador (o mesmo "Atirador" da tela de abate) | OK 02/12; vai em state.json como jogador |
| Animal marcado no binóculo | hook /HS3Animals/UI/HUD/B_AnimalSpottedNotification.B_AnimalSpottedNotification_C:ApplyPayload | OK: id, espécie, sexo, lendário, genética, potencial, idade, posição |
| Pelagem (05/12) | LegendaryStatus (ELegendaryType): binóculo manda número (1 Albino, 3 Piebald conferidos com abates; 2 Melanistic pela ordem do enum); save (AnimalsCosmeticsSaveSlotChunk) traz o nome e também MaterialParameters "BC Saturation"/"BC Contrast" (tom contínuo, sem nome) | ficha mostra Comum/Albino/Melânico/Malhado |
| Classe de idade | só no abate: AnimalCosmeticInfo.AgeGroup (EAgeGroupDetailed: 0 Filhote, 1 Jovem, 2 Adulto jovem, 3 Adulto, 4 Adulto maduro, 5 Veterano). Vivos: idade ÷ referência da espécie no censo (p95) com limites 0,10 / 0,35 / 0,72 / 0,78 / 1,15, medidos em 29 abates; abates da espécie refinam | OK 30/11. Caça pequena (coelho, aves) não está no censo → mostra dias |
| Ano do jogo (corrigido 18/12) | cada reserva tem o seu calendário, que só anda com o jogador nela; todo save começa em 21/09/2023 8h. O ano dos bichos dura 3 dias desse calendário e vira à meia-noite, na grade de 3 em 3 dias desde 21/09/2023 00:00 (Ano N = (início − 21/09/2023) ÷ 3 dias + 1). Início/fim/agora nos bytes 28/36/60 do EcoSimData; bytes 44/52 = próxima meia-noite. Data inicial achada pelos abates do save (AnimalBaggingSaveData: TimeOfDeath = data do jogo, TimeOfClaim = data real) e conferida num save novo. A regra antiga de 4 dias (02/12) vinha do contador de dias do app (um só para as reservas) e estava errada. A data do clima do mod (env.Year/Month/Day) não é esse calendário | `bridge/ano_jogo.py`: Ano N, Dia N e barra em Manejo › Abates × reserva, viradas por reserva, aviso da virada, temporada do Earl e virada da espreita |
| Tempo do "segure E" (02/12) | GetCurrentHoldInteractionTime() e o gancho W_HS3InteractionPrompt_C:OnCurrentHoldTimeUpdated não servem na pegada (0 / nunca dispara). Funciona: HS3PlayerController:GetInputKeyTimeDown({ KeyName = FName("E") }) (só leitura); total 0,5 s (GA_HS3Interact_C.HoldTimeForHoldInteract). O "segure E para rastrear" mora no aviso B_AnimalTrackNotification_C (campos TrackType, TrackAmount_Value, Organ_Value, Heading…; funções HandleNewInteractionTarget, ApplyInspectPayload): recolher esse aviso (SetVisibility) desliga o rastreio; esconder só pela cor (SetColorAndOpacity alfa 0) | OK 02/12 11:06: anel anima e rastrear funciona |
| Dar dinheiro | Default__HS3StoreFunctionLibrary:TryAddCurrency(pc, Currency.Credits, n) | salvo após reiniciar; o mod ignora a mesma referência paga duas vezes na sessão |
| Dar reputação | Client_AddReputationForVendor parou de funcionar; fallback escreve direto em HS3ReputationSaveSlotChunk.ReputationSaveDataPerMap[mapa].ReputationPerVendor[tag].Reputation | OK |
| Mapa, névoa e pontos de interesse | render target + ExportRenderTarget; NavigationSaveData.FogOfWarLists (2048×2048, 1 bpp) | OK. Só em reserva (nunca no Hub). Desde 30/11 as posições de pontos e zonas são lidas uma vez por reserva; depois só o estado de descoberta é atualizado; névoa só pelo botão |
| Zonas e bandos | zonas_<nivel>.json: cada zona traz grupo = o bando do jogo (hash). Todas as zonas do mesmo grupo (comer, beber, dormir, circular) são do mesmo bando, descobertas ou não | usado em "zonas de cada animal" (zona mais perto do animal → bando) e na emboscada |
| Pino no mapa / teleporte | Server_AddQuickWaypoint / Server_SafeFastTravel | OK. Sem pino o jogo deixa QuickWaypoint.Hash = -1 e posição 0,0 |
| Pino existe? (20/12, sonda_pino1) | Tirado pelo próprio jogo, o QuickWaypoint fica com o mesmo Hash e posição. Pino de verdade = há em InWorldMarkers um item com ActorData.Hash == QuickWaypoint.Hash (com pino: 1; tirado: 0) | OK 20/12 |
| Tirar pino | Server_ClearQuickWaypoint não tira pino posto no jogo (nem OnRep). Funciona: RemoveInWorldMarker(q) + NavigationActorRemoved(q) + escrever QuickWaypoint.Hash = -1 e Transform.Translation = 0 + OnRep_QuickWaypoint() | OK 22/11 (v0.1.34) |
| Passar o tempo (dormir) | FindFirstOf("EnvironmentManagerComponent"):SkipSolarTime(horas) (função da interface IEnvironmentInterface); hora atual em CurrentSolarTime (horas 0–24), InGameClockSpeed 4 | OK 22/11: 9,88 h → 10,92 h com a tela do tempo passando (comando dormir <horas>; state.json traz hora) |
| Descoberta de lugares/estruturas | estado em NavigationSaveData.DiscoverStatusLists (Map.UI.POI.Discovered; sem estado = não descoberto). Gancho /Script/NSGUINavigation.NavigationPlayerStateComponent:OnNavigationActorDiscoveryStateUpdated → reexporta os pontos 3 s depois | Gancho fecha o jogo (crash 10). O app marca sozinho a estrutura a menos de 35 m do jogador (vistos_app); o mod conta as descobertas e atualiza o estado 5 s depois de mudar |
| Itens próprios no mapa do jogo (barracas, emboscada) | Scripts\barracas.lua: item NOVO montado de tabela Lua em NavigationActorDataMap[DA_Campsite_MapIconData].ActorDataArray; removidos são estacionados longe e reaproveitados; ícone pintado por W_HS3MapPanel_C:GetWigetForActorData. Barracas com etiqueta Map.Icon.FastTravelLocation (viagem rápida); emboscada (emboscada_jogo.txt, tipos alvo/zona/rota, ícones emb_*.png) sem essa etiqueta e com vagas separadas | barracas OK; emboscada no mapa entregue 02/12 (v0.1.192) |
| Catálogo da loja (973 itens) | GetPrimaryAssetIdList + LoadAsset_Blocking | OK, 0,28 s |
| Dados do diário de campo | Scripts\exportar.lua → jogo_dados.json + img\ | OK: 57 animais, 70 espécies, 14 cães, 339 itens, 69 páginas extras. O jogo está em português do Brasil: o app usa os títulos do diário como nome das espécies |
| Ler mochila | HS3InventoryManagerComponent: GetNumSlotsForType(tag, false) (arma 2, objetos 6, GPS 1) + CachedInventoryList.Items[].SaveInfo.SlotTypeIndex | OK (a cada 12 s com a aba Mochila ou uma espécie do Diário aberta) |
| Arma na mão (02/12 18h38, sonda dev\sonda_arma.lua) | HS3InventoryManagerComponent do jogador (BP_InventoryManager_C no HS3PlayerController): EquippedInstance = objeto da arma equipada (B_GunInstance_Merkel_Helix_Speedster_C → ID_Merkel_Helix_Speedster), troca na hora. CurrentSlotIndex = espaço absoluto (0 = arma 1, 4 = arma 2); MostRecentEquippedWeaponSlotIndex, HolsteredSlotIndex (-1). O LyraQuickBarComponent existe mas fica vazio (ActiveSlotIndex -1, Slots vazios) | OK: Winchester (slot 2) → Merkel (slot 1) conferido. Mod lê a cada 2 s, grava arma_mao.json só quando muda |
| Pôr item na mochila | GetSlotIndexFromTypeIndex(tag, idx, false) → AddItemAsset(id, tag, slot, true, false); no fim de uma série: SaveInventoryData(true) | OK dentro da reserva (substitui o item do espaço) |
| Ler munição/acessórios | HS3WeaponSaveSlotChunk.AppliedWeaponStoreItems[] → .WeaponStoreId e .AttachmentStoreIds[] | Só das 2 armas da mochila, raramente (comando mochila armas → armas.json) |
| Trocar munição / montar acessório | UpdateAttachmentForWeapon(armaLoja, itemLoja) + SaveWeaponCosmetics() | OK no jogo (munição, luneta, silenciador, bipé) |
| Tirar acessório | RemoveAttachmentForWeaponId(armaLoja, acessórioLoja) | OK no jogo em 22/11 |
| Trocar a luneta com a arma na mão (10/12 09h48, Winchester 70, sonda_luneta) | Depois da troca pelo save a arma na mão fica com o modelo velho e sem o contador de munição até guardar e puxar. HS3InventoryManagerComponent:HolsterCurrentEquippedItem(true, true) e 0,8 s depois EquipItemInSlot(mesmo CurrentSlotIndex, false, true) = arma de volta na mão já com a mudança e com o contador | OK. Comando "luneta <arma> <acessório> tirar\|por" (main.lua); tecla no app (luneta.py, padrão H) |
| Espécies de cada chamador | classe B_CallerInstance_<X> na pasta do item (/HS3Weapons/Gear/Callers/Caller_<X>/Data/), CDO: AnimalTags, DetectionRadiusMeter (500), AnimalGender (2 = os dois) | Lido em 22/11 (tools/dev-mod/chamadores.lua). Chamarizes só têm MaxAmount; iscas de urina → espécie pelo nome |
| Licenças (ler) | HuntingLicenseControllerComp.LocalLicenseCache[] (AnimalTag, ClaimedAmount = já usados), IsUnlimitedLicense(tag), AllowedLicenceForCurrentMap; limite em UHuntingLicenceDataAsset.MaxClaims | OK → Scripts\licencas.lua grava licencas.json (app pede a cada 30 s) |
| Comprar licença | PurchaseLicenseForCurrentWorld(tag, false, false) renova mas não cobra; TryAddCurrency negativo não cobra → o mod desconta escrevendo em HS3StoreSaveGame.CurrencyTypeList[Credits].CurrencyAmount | OK (comando licenca <tag> <preço> <ref>) |
| Itens de DLC | HS3StoreItemAsset.ContentIdentifier (ApexPredator, ClassicAmerican, MyNaconGift); compra de item de DLC que você não tem falha | app marca "DLC" |
| Contratos do jogo (ler) | FindAllOf("B_HS3PlayerStateComp_ContractManager_C") → ActiveContracts[], objetivos em CurrentStepObjectives[] | OK → Scripts\contratos.lua grava contratos_jogo.json a cada 10 s |
| Contratos do app na caixa de objetivos do jogo | W_HS3ContractObjectiveStatusList_C + W_HS3HUDObjectiveStatus_C criados com WidgetBlueprintLibrary:Create | OK (Scripts\hud.lua, lê hud.txt; só os da reserva atual) |
| Ícones nítidos | Scripts\nitido.lua: lote de 6, SetForceMipLevelsToBeResident(45, 0), espera 3,5 s guardando só os nomes | OK: 337 ícones em ~4 min |
| Comandos do cão (02/12) | habilidades GA_Command_*_C: habilidade:GiveCommandToCompanions(tag) vale dentro das estruturas (a roda é desligada pelas zonas DA_Open/EnclosedHuntingStructureZoneActionSet). Ir até ponto: HS3PlayerStateComponent_Companion:Server_RequestCompanionsGoTo(FVector). Trazer para o lado: Server_TeleportCompanionToActor(pawn) | OK. O jogo ignora comando com o cão a mais de ~70 m; em "fica" ele ignora também "ir até". Lista atual (02/12, antes do Advanced Dogs): Callback, Follow, GotoLocation, Heel, Retrieve, Stay, Trail, Treat. **Follow = EXAMINE da roda do jogo** (sonda_caes2, 09/12 21h: o usuário deu EXAMINE e LastPlayerRequestedCommand = Companion.Commands.Follow, os 3 cães no estado 3): o cão procura na região, mesmo sem rastro; não é "seguir o jogador" (isso é Heel). Com Labrador + Bávaro + Coonhound em campo: Baying, Callback, Follow, GotoLocation, Heel, Retrieve, Stay, Trail, Treat. **09/12 22h35 (sonda_caes5): GiveCommandToCompanions só vale depois que a roda usou o comando uma vez na sessão** (logo depois de abrir o jogo: "OK" e o cão não faz nada); há só UMA habilidade viva por comando (sem objeto modelo com a tag). O jeito certo: LyraAbilitySystemComponent do PlayerState:TryActivateAbilityByClass(classe GA_Command_*, true) = o jeito da roda; testado nos 3 cães (Labrador, Bávaro, Beagle): vem (estado 1→4), junto (4), fica (8), examinar/Follow (7). Desde a v0.1.427 o mod usa esse e fica com o GiveCommandToCompanions só de reserva. **09/12 22h52 (sonda_caes7/8/9, jogo recém-aberto, sem usar a roda): o jeito da roda também falha** (TryActivateAbilityByClass responde true e os cães ficam parados). **O que funciona de primeira: HS3PlayerStateComponent_Companion:Server_SetCompanionCommandById(tag, ids)**, com ids = GetCompanionIndexFromPawn de cada cão (0, 1, 2): Vem pôs os 3 cães no estado 1; Traz fez o jogo escolher o cão que busca (estado 5, voltou com o bicho na boca), os outros ficaram junto. Desde a v0.1.429 o mod usa esse primeiro (Carinho segue pela habilidade) |

- v0.1.34: Mochila de várias espécies (cada arma cobre um grupo; munição serve se cobrir qualquer espécie escolhida; espécies fora do setup ficam apagadas). v0.1.35: tira o gancho de descoberta (crash 10), concluídos somem da lista 2 min depois de pagos.

## Sondas: como inspecionar um componente sem risco (02/12)

- FindAllOf(classe) e pular os nomes com Default__ (o FindFirstOf pode devolver o objeto modelo da classe, com valores padrão — foi o que enganou a 1ª leitura da arma na mão).
- Listar as propriedades simples com cls:ForEachProperty subindo por GetSuperStruct() (Int/Byte/Bool/Float/Enum/Name, nome de objetos, tamanho de listas). Nada de ler listas de structs dentro de structs.
- O período calmo do mod (90 s depois de entrar na reserva) atrasa as leituras novas: esperar ~2 min antes de concluir que algo não foi lido.

## Mover bicho (estudo "trazer o bando para a tocaia", 05/12)

Sondas em tools/dev-mod/sonda_raposa1–4.lua, raposa-vermelha a ~660 m no Colorado, jogo seguiu normal.
- Raposa = BP_RedFox_AdultMale_a_C → BP_Canine_Base_C → AnimalCharacter. Controlador AnimalAIController (é AIController):
  sem árvore de comportamento (BrainComponent e Blackboard nil). Quem decide é o ControllerBehaviourComponent (C++:
  ForcedBehaviour objeto, nil; AnimalBehaviourPlanners mapa) e o QuadrupedBehaviourComponent (CurrMoveTarget,
  AnimalMoveState, structs). Seguidor de caminho: HS3AnimalCrowdFollowingComponent. EcoSimAnimalComp não expõe nada.
- AnimalBehaviourComponent tem LockMovement/UnlockMovement/BlockMovement/UnblockMovement e NotifyBehaviour(enum). Não testados.
- AIController:MoveToLocation(alvo, 150, false, true, true|false, false, nil, true) (com caminho pela malha) → 0 (falhou)
  a 660 m. Sem caminho (bUsePathfinding false) → 2 (aceito), MoveStatus 3, destino = nosso alvo por ~4 s, mas a raposa
  NÃO andou (0 m) e o cérebro tirou o pedido em seguida. Passar nil no FilterClass funciona (sem erro).
- A conferir: o mesmo pedido com o bicho a < 300 m (longe a malha/movimento podem estar reduzidos), e se
  LockMovement/UnlockMovement ou NotifyBehaviour ajudam o pedido a valer. Nada de escrever CurrMoveTarget/ForcedBehaviour.

### Assumir o controle de um bicho (30/12 12h20-12h28, 3 coiotes, Texas) ✅
- **Funciona:** a cada quadro (16 ms), no jogo: `bicho.CharacterMovement.MaxWalkSpeed = 220.0` e
  `bicho:AddMovementInput({X, Y, Z = 0} (vetor unitário até o destino), 1.0, true)`. Anda em linha reta a 1,65 m/s, sem alerta, com a animação certa
  (fotos de lado), mesmo com o cérebro em "farejando" ou "parado". Para quando se para de empurrar. Sondas: `tools/dev-mod/sonda_guiar2.lua`, `sonda_cerebro.lua`.
- 106 m → 12 m em 56 s. Os outros dois, de 300 e 337 m, vieram sem mexer em mais nada; perderam alguns segundos em obstáculos (linha reta, sem desvio próprio).
- Depois de solto, o bicho volta à vida dele: o primeiro se afastou para 28 m em ~1 min e a chamada do comedouro voltou a agir.
- Por que a chamada do jogo é lenta: a simulação (EcoSim) alterna `AnimalState` 4 (andar, ~12 s) e 2 (passear: 2 s parado, 3 s farejando, em ciclo, ~40 s).
  `ControllerBehaviourComponent.AnimalBehaviourPlanners` = estado → comportamentos (`TimedBehaviour`, `WalkToEcoSimTargetBehaviour`...), um conjunto por bicho.
- Não bastam sozinhos: `MoveToLocation` sem caminho (muda o rumo, mas só enquanto a simulação manda andar) e `DesiredMoveSpeedNorm` escrito.
- A raposa de 05/12 não andou por isso: faltava o empurrão no movimento.
- **No comedouro (`Scripts/conduzir.lua`, 30/12 12h41-12h55, `sonda_conduz.lua` e `sonda_conduz2.lua`):** o caminho vem de
  `NavigationSystemV1:FindPathToLocationSynchronously(pc, de, até, bicho, nil)`. 7 queixadas de 177 m em 1 min 40 s, 5 veados de 242 m em 2 min (3 dormiam),
  3 de 4 porcos de 478 m em 6 min e meio (1 enroscou). 0,1 ms por quadro com 13 animais.
- **Susto conferido:** `QueueEventGunshot(caçador, 400)` a 270 m: os 5 veados a 14 m/s no mesmo instante e o bando solto em 1 s. `QueueEventFoliageSound` a 8 m
  só deixa curioso (estado 1024). Depois de 3 min o comedouro escolheu outro bando, a 508 m.
- **Trote:** `AnimDataComponent.SpeedAnimData` = ciclos `CycleSpeed/SpeedLimit`; o seguinte ao `bIsWalk` é o trote. Longe do caçador (uns 400 m ou mais) o jogo usa
  um andar simplificado de velocidade fixa (1,1 a 2,1 m/s; `BrakingDecelerationWalking` 6), que o `MaxWalkSpeed` não muda.
- **As pernas (30/12 16h, dono: "vieram sem animação nas pernas, apenas deslizando") ✅:** o empurrão move o corpo, não a animação. As fotos do coiote das 12h26 pegaram um
  trecho bom. Medido no osso das patas (`Mesh:GetSocketLocation`, janelas de 0,7 s; fora da vista os ossos só atualizam com `Mesh.VisibilityBasedAnimTickOption = 0`):
  - a animação anda com `AnimInstance.bIsMoving`, que pede as duas coisas: `PathFollowingStatus` 3 (bicho seguindo um caminho) e
    `AnimalBehaviourComp.BehaviourStateValue` = 2 (andar). A simulação alterna 2 com 0 (parado) e 7 (farejando) a cada ~40 s;
  - certo: `Controller:MoveToLocation(ponto adiante, 50, false, false, false, false, nil, true)` + escrever `BehaviourStateValue = 2` a cada quadro + empurrar só
    com `bIsMoving`. No mesmo bando: 25 de 140 janelas deslizando sem escrever, 0 de 266 escrevendo;
  - não adianta: escrever `AnimalState` (2 -> 4), `PathFollowingStatus` = 3, ou só trocar trote por passo;
  - o ponto pedido fica a 2,5 m do canto do caminho; a 6 m ele cortava a curva e prendia em obstáculo;
  - com caminho pedido o bicho anda ao `MaxWalkSpeed` inteiro (315 -> 315), e quem está comendo larga o pasto sozinho;
  - **30/12 22h36 (dono): no comedouro ninguém trota mais.** `ritmo` devolve também `calmo` = `CycleSpeed` do passo, de 60 a 150 cm/s (veado 123, coiote e queixada 60),
    usado do começo ao fim quando o lugar não traz `anda`. O trote ficou para guiados.lua. Desiste depois de 45 min (`VEM_S`).
  - passo da queixada: ciclo 42 cm/s, até 146; ela sozinha anda a 43. Usado: o dobro do ciclo, no máximo 150 (queixada 84 cm/s).
- **250 m (dono, 30/12 16h06):** no comedouro, trote até 250 m dele e caminhada dali em diante. Espreita, ameaça e História seguem no trote até perto da zona.
- **Segurar numa zona (`Scripts/guiados.lua`, `bridge/guiados.py`, 30/12 13h19-13h30, `sonda_guiados.lua`):** 7 queixadas a 186 m em 1 min 20 s; 4 porcos (3 deitados)
  a 165 m em 2 min 40 s, seguros na zona por 3 min (saíram até 88 m e voltaram). Ordem retirada: viram para onde queriam, sem susto.
- **Comendo (estado 256) o jogo puxa de volta ao pasto:** só 1 de 5 veados chegou em 5 min. Com a chamada muda do jogo antes (a mesma que acorda), eles largam o pasto:
  5 de 5, de 267 m, em 1 min 50 s. Bicho certo pelo número: `AnimalCharacter.EcoSimCreatureId` = id do censo.

### Chamado pelo mod (ideia 2, 05/12 13h40–14h05, sondas tools/dev-mod/sonda_chamado1–8 e sonda_equipar1–3) ✅

> 05/12 14h19: ideia DESCARTADA pelo usuário (a tocaia já funciona com o horário certo). Nada disso está no app nem no mod;
> fica só o registro técnico. Conferido no jogo depois (sonda_verificar1): mão no telêmetro, nenhum chamador vivo com
> alcance alterado, nenhum erro do mod.

- Os bichos não têm audição do motor: AIPerceptionComponent só com AISenseConfig_Sight (SightRadius 390 m).
  ReportNoiseEvent não serve. O chamado é do EcoSim (C++ interno, sem função exposta).
- Chamador = B_CallerInstance_<X>_C → B_HS3LureInstance_Base_C → HS3LureInstance (/Script/HS3WeaponsRuntime):
  DetectionRadiusMeter 500, DurationSeconds 30, ProbabilityOfSuccess 1.0, AnimalTags, AnimalGender, idade/pontuação.
  Raposa não está em nenhum chamador (o de predador: coiote, lobo, lince, puma, urso, gato-do-mato).
- Pôr item na mão sem tecla: HS3InventoryManagerComponent:EquipItemInSlot(espaço, false, false) (espaço absoluto:
  GetItemAssetIdFromSlotIndex(i).PrimaryAssetName; na mochila do usuário: 5 veado, 6 alce, 7 predador). Voltar: o
  CurrentSlotIndex de antes. OK, sem efeito colateral.
- Tocar o chamado: LyraAbilitySystemComponent do PlayerState:TryActivateAbilityByClass(GA_Call_<X>_C, true)
  (/HS3Weapons/Gear/Callers/Caller_Deer/Data/GA_Call_Deer.GA_Call_Deer_C; base GA_CallAnimal_C, etiqueta
  Ability.Type.Action.LureAnimal, sem etiquetas bloqueadoras). 2 s depois de equipar → false (ainda equipando);
  5 s depois → true, toca a animação do chamado.
- Resultado: 5 veados-de-cauda-branca a 278–441 m, ~6 s depois do chamado todos trocam o destino para mais perto do
  ponto e andam até ele em trechos (~1 m/s): 278→229, 288→233, 296→237, 301→243, 441→395 m em 55 s. O ponto é onde o
  jogador estava (com a patrulha andando). Perto do fim alguns ficam em alerta (jogador perto/vento).
- HunterInterfaceComponent (jogador no EcoSim): SetNoiseEmissionFactor, SetOdorEmissionFactor, SetVisibilityFactor.
- Chamador de predador (sonda_chamado9, 05/12 13h50): AnimalTags lidas ao vivo = Bobcat, Wolf.Gray, Bear.Black,
  Canine.Coyote, Lynx, Cougar (raposa NÃO está). DetectionRadiusMeter do chamador na mão aceita escrita (500 → 1500)
  e o chamado toca normal. 3 chamados de 30 em 30 s com a patrulha andando: gato-do-mato a 88 m fugiu (alerta) e
  depois do 2º chamado voltou a vir (destino 164 → 134 m); puma 228 → 200 m; urso a 573 m não veio (raio maior sem
  efeito visível nesse teste). Predadores respondem bem menos que os veados.
- Horário real das espécies (sondas tools/dev-mod/sonda_horario1–5, 05/12) ✅: Default__EcoSimDataFunctionLibrary
  (/Script/HS3AnimalsRuntime), funções puras com o HS3GameStateBase: GetFeedingScheduleOfSpecies(gs, {TagName}) e
  GetSleepingScheduleOfSpecies → tabela Lua de LocalUnrealParam; :get() dá AnimalTimeInterval {BeginTime, EndTime}
  (DateTime.Ticks; hora = Ticks % 864000000000 / 36000000000). GetActivityPeriodGameplayTagOfSpecies →
  Animals.ActivityPeriod.Diurnal/Crepuscular/Nocturnal. GetLivingAnimalSpeciesInCurrentWorld voltou vazio pela leitura
  direta do contêiner. Colorado: crepusculares (veados, uapiti, carneiro, urso, lobo, lince-pardo) comem 4,38–9,68 e
  14,28–19,58 e dormem no resto; diurnos (puma, aves, bisão) comem 7,38–16,58; raposa (noturna) come 19,58–4,38.
  Mod: Scripts\horarios.lua grava horarios_<mapa>.json; o app usa no horário das zonas.
- Ideia para a raposa: trocar NO LUGAR uma etiqueta do AnimalTags do chamador na mão (ex.: Wolf.Gray → Fox), sem
  aumentar a lista (regra do TArray). Não testado.
- A conferir: aumentar DetectionRadiusMeter no chamador na mão antes de tocar (trazer bando de mais longe, inclusive
  fora dos ~800 m de atores); repetir o chamado a cada 30 s; se o bando chega até o ponto.

## Bandos no mapa do jogo (sondas tools/dev-mod/sonda_bandos1–3, 06/12) ✅

- O mapa do jogo (W_HS3MapPanel) tem um widget por bando: HerdNavigationIconWidget (BP W_AnimalHerd_Widget_C), 782 no
  Colorado = 782 grupos das zonas (164 de caça grande com 7 zonas + 618 de caça pequena/aves com 1 zona). Contagem por
  espécie igual à de outros mods (lebre 50, lince 10, lobo 13, uapiti 16…).
- Campos (NavigationIconWidget): NavigationActorData {Hash, MapIconDataId (DA_Herd_MapIconData), Transform,
  ExtraTags (Map.Icon.IsDiscoverable, Map.Filter.AnimalZones, a etiqueta da espécie), ParentHash}, IconImage com a
  textura do jogo (T_UI_Animal_Icon_Bobcat etc.). Visibilidade 3 = bando descoberto (263), 1 = escondido (519).
- Hash do widget = grupo das zonas (zonas_<mapa>.json). A posição do ícone é o CENTRO das zonas do bando (média das 7;
  a própria zona na caça pequena), conferido a 1 cm em todos, e não muda (60 s sem mexer nenhum). Ou seja: o jogo NÃO
  dá a posição ao vivo do bando longe do jogador; ao vivo só os bichos a até ~800 m (animais.json).
- NavigationContentComponent.NavigationActorDataMap (54 tipos de ícone) e NavigationActorDataChildsMap (782).
  EcoSimManagerGenuine: RemoteViewerIsEnabled false (visualizador remoto do EcoSim desligado no jogo).
- Save: EcoSimData tem registro 0x42 por bando (índice, espécie) e 0x45 (44 bytes, floats 0–1: parecem as
  necessidades do bando), sem posição. No fim do bloco há pares (x, y, DateTime) em metros (rastros?).
- App: camada "Bandos" do mapa (painel.bandos_mapa, /api/bandos, web/bandos.js) usa as zonas que o mod já exporta;
  nada novo roda no jogo.
- Posição ao vivo do bando longe (sondas sonda_bandos4–9, 06/12 18h38–18h48, com o ok do usuário e save feito):
  - EcoSimSettings (Default__EcoSimSettings): MaxInEngineCreatures 400, por jogador A 50 / B 25 / C 25,
    InEngineLarge/MediumIngressDistance 750 m, Small 300 m, LocalIngressDistance 1000 m, TrackHintsDistance 200 m.
    Só os bichos dentro desses raios viram ator (39 atores, o mais longe a 676 m).
  - O jogo tem CheatManager mesmo na versão publicada. A extensão EcoSimCheats (/Script/EcoSimDebugger) não vem
    criada, mas StaticConstructObject(classe, CheatManager) cria (o coletor de lixo apaga logo se não houver
    referência). LogHerdAnimalInfo("74"/hash do bando) e EnableSnapshotSaving(true) rodam sem erro e NÃO fazem nada:
    nenhuma linha no HS3.log, versão do snapshot parada em 206, pasta Projects\HS3\Saved\EcoSim\Snapshots não
    aparece. As funções de depuração do EcoSim estão vazias na versão publicada. Jogo seguiu normal.
  - Zonas (AnimalZoneBase): GroupID é um número pequeno (74, 83…) e LinkedGroupKeys lista os bandos que dividem a
    zona ([55, 71, 74]). O grupo dos arquivos zonas_<mapa>.json é o hash do ícone, não esse número.
  - Conclusão (pelo Lua): a posição ao vivo de todos os bandos existe só dentro do EcoSim (C++ sem reflexão); pelo
    Lua não dá (ver a leitura de fora logo abaixo, que deu). O que dá pelo Lua: aumentar os raios de
    ingresso do EcoSimSettings (mais bichos-ator, mais longe; pesa no jogo e esbarra nos limites por jogador).
- Lendo a memória do jogo DE FORA (06/12 19h–19h30, usuário: "faça o 1, mesmo que feche o jogo"; save copiado em
  Documents\HS3Companion\backup\save_antes_memoria_2026-12-06). bridge/memoria.py, só leitura (OpenProcess com
  QUERY_INFORMATION|VM_READ + ReadProcessMemory), pedidos em dev\memoria_pedido.json. O jogo seguiu normal. ✅
  - Tabela de bichos LOCAIS (~34, só os perto): registros de 100 bytes: +0 id, +8 id do líder, +12/+16 x,y (f32, m).
  - **Rastro do EcoSim (a reserva toda)**: registros de 24 bytes <ffiiii>: x (m), y (m), ordem, id do bicho
    (CreatureId do censo; -1 = ponto livre), célula (pontos vizinhos têm o mesmo número), 0. Capacidade 500000,
    ~19.400 usados, ~630 bichos (Colorado; aves e bichos pequenos não estão: o jogo cria na hora).
    **É o rastro (por onde o bicho passou), não o caminho planejado** (conferido 06/12 19h55 comparando duas
    leituras): cada bicho tem uma roda de até 50 ordens; o ponto novo entra com a ordem logo ABAIXO do mais novo
    (mod 50: …, 2, 1, 0, 49, 48…) e os mais velhos saem pela outra ponta. O mais novo = começo da sequência circular
    (a ordem anterior a ele não existe; nunca vi a roda cheia) = onde ele está agora: lince à vista 0 m, veados à
    vista 18–81 m. O ponto mais velho costuma cair numa zona do bando (de onde ele saiu; mediana 21 m).
    Andando, a simulação anda ~1,1 m/s reais (mediana de 221 bichos) e deixa um ponto a cada ~70 m (~1 por min).
    Em 66 s, 187 de 630 bichos mudaram. Atualiza para bichos a 9 km do jogador. (A 1ª leitura, "menor ordem =
    agora", errava nos rastros que passaram do 0 para o 49; corrigido em memoria.ordenar_rastro.)
  - Contêiner (endereço muda a cada sessão): X-0x30 ponteiro da lista, X-0x10 capacidade, X = (capacidade 500000,
    usados), X+8 o mesmo ponteiro. O app acha por varredura (padrão + conferência dos registros) uma vez por sessão.
  - App: memoria.Rastro (acha o contêiner por varredura uma vez por sessão: ~130 s no PC do usuário) → simulacao.py
    (lê a cada 5 s, ~0,1 s) → bandos ao vivo, aprender bandos parados, tocaia/Earl na reserva toda, troféus
    acompanhados, mortes e predadores ao vivo (regras em regras-tocaia-hs3.md). Cada bicho do censo vai para o bando
    dele (aprendido) ou para o bando do mapa da espécie com o centro mais perto (até 2,5 km, um para um); posição =
    mediana. Ajustes › bandos_memoria. Em 06/12 com o jogo aberto: 144 bandos ao vivo; do zero, 95 bandos
    aprendidos em 2 rodadas de 1 min.
  - Abate de teste (06/12 20h27, veado 468609): o bicho ABATIDO continua na lista, parado onde caiu (5,7 min depois
    ainda lá; some quando a reserva recarrega). Já as mortes naturais SOMEM: 5 bichos saíram da lista entre 20h24 e
    20h29 e os 5 estavam entre as 12 mortes que o censo do save registrou às 20h28. Então "sumiu = provável morte"
    vale, e o app tira os seus abates da simulação pela lista de abates.
  - Quando o jogo salva (20h28: dormir/passar o dia), a lista cresce (usados 19.439 → 35.228) e rastros são refeitos:
    bichos "pulam" centenas de metros de uma leitura para outra. O app trata pulo > 250 m como recomeço (não é andar).
  - Destino pela simulação é fraco: só o rastro (1 ponto a cada ~70 m). Lince 190083 (20h28): 1 ponto apontando para a
    zona virou oferta de tocaia; ele vagueou e não foi. Desde então "indo" pela simulação pede 2 pontos novos seguidos
    para a mesma zona e chegando mais perto (predador: 3).
  - Se o jogo atualizar e parar: refazer pedidos "rastro" (acha e lê) e "ler" no contêiner; conferir capacidade e o
    desenho de 24 bytes.
  - Quanto o bando fica na zona (07/12 23h50–00h00, jogo aberto, Colorado; 13 leituras da lista inteira com o pedido
    "tabela" — base = ponteiro do contêiner, passo 24, campos x/y f32, ordem/id i32 — das 9h06 às 9h46 do jogo;
    1 h do jogo = ~15 min reais; espécie pelo censo do app):
    - Veado-de-cauda-branca, veado-mula, uapiti, carneiro, bisão comem 4h23–9h41. Das 9h06 às 9h20 só 0–5% das zonas
      de comer/beber esvaziaram (deer 1/36, mula 0/35, uapiti 1/20, carneiro 0/10). Perto do fim do horário a saída é
      gradual: começa ~20 min do jogo antes (bebida primeiro, depois comida, rumo ao descanso) e segue depois do fim;
      das 9h20 às 9h46, 20–35% das zonas esvaziaram (veado 8/37, mula 10/35, uapiti 7/20). Às 9h46 ainda havia 74 de
      85 veados nas zonas de comer. Por bicho: 60–80% seguiam na mesma zona 0,3–0,7 h depois, mesmo cruzando o fim.
    - Predador circula no horário de comer: lobo 2 de 5 zonas de comer/beber vazias em 0,23 h e 4 de 5 em 0,4 h; urso
      3 de 3 em 0,44 h (às 9h06, 33 de 71 lobos fora de qualquer zona). No horário de DORMIR param nas zonas de
      descanso (07/12, 10h20–10h35 do jogo, 5 leituras): lobo 64–66 bichos em 12 zonas de descanso, 0 esvaziaram; urso
      10–11 em 10, 0; raposa (dorme de dia) 13 em 13, 1 esvaziou. Gato-do-mato: 6–7 de 9 fora de todas as zonas; puma
      (diurno) nas de beber.
    - O ponto mais novo do rastro fica 40–100 m atrás de onde o jogo mostra o bicho andando (1 ponto a cada ~70 m);
      parado, igual.
    - A 4ª espreita de 06/12 (bando saiu às 7h36, 2 h antes do fim do horário) foi o caso raro de troca no meio do
      horário. Regras que vieram daqui: margem de ~20 min reais até o fim do horário DA ESPÉCIE (não das horas
      arredondadas da zona), aviso "predador circula", ordem pelo tempo que resta.

## Roupas (como o jogo calcula)

- HS3AttributeSet_Detection: fator = clamp((soma dos atributos das 6 peças vestidas + 150) / 600). Ex.: visual 410 → 0,9333; som 420 → 0,95; cheiro 460 → 1,0.
- FAttributeConfig: Min 0, Max 1, MaxRawAttributeValue 600, CosmeticInfluencers por peça. Número maior = melhor (mais camuflado, mais silencioso).

## Imagens do jogo (diário de campo)

- Retrato do animal: AnimalFieldJournalEntryDataAsset.InfoFrameData1.InfoBrush.ResourceObject → soft; LoadAsset_Blocking → Texture2D (420×500).
- Licença por reserva: SpeciesDefinitionDataAsset.PerLevelLicenseData[mapa].Image → Texture2D 512×512.
- Ícone de arma/item: HS3StoreItemAsset.ItemIcon é PaperSprite → desenhar a BakedSourceTexture com BakedSourceUV/BakedSourceDimension.
- Fotos dos cães (cao_DA_*Definition.png, 512×512 transparente, cão inteiro de lado): o app recorta no rosto (imagens.rosto_cao).

## Rota a pé da emboscada (app, 02/12)

- Sem altura do terreno: custo tirado da imagem do mapa (tools/relevo_build.py, tools/trilhas_build.py → bridge/estradas/). Rocha e neve (cinza) pesam muito; morro marrom (mata de pinheiro na encosta) pesa pouco — com peso alto a rota dava voltas de 1,5 km (ajustado na v0.1.192: relevo marrom (marrom − 0,3) × 0,9, custo r×2 + r⁴×16).
- Desde 02/12 a tarde: relevo e visão medidos no jogo (Scripts\relevo.lua, KismetSystemLibrary.LineTraceSingle) mandam mais que a imagem.
- Trilhas finas claras no meio do marrom (ex.: Colorado, entre lagos) não são detectadas pela cor; só estradas do grafo e trilhas cor de laranja.
- Contra o vento: passo com o vento nas costas custa até 2,5×. Desvia de animais vivos a menos de 150 m, de outros bandos e da zona alvo.

## Chão no teleporte e sexo pelo chamado (07/12, testado no jogo)

- **Chão de verdade** (sonda_chao1/2): `KSL:LineTraceSingle` de cima para baixo para na 1ª coisa: copa
  (`FoliageInstancedStaticMeshComponent` / `InstancedStaticMeshComponent`, ~18 m acima do chão), estrutura
  (`StaticMeshComponent` do `BP_HuntingBlind_*`) ou o terreno (`LandscapeHeightfieldCollisionComponent`). O nome vem
  de `hit.Component` (ponteiro fraco: `:get()` antes de `GetFullName`). O mod agora desce de 1 em 1 m até o terreno e
  só aceita ponto sem nada a menos de 3 m acima (senão procura em volta a 4–16 m). Testado: ponto sob árvores achou o
  chão (−33253 em vez da copa −31377) e o teleporte deixou o jogador no chão; ponto da estrutura da espreita foi para
  4 m fora dela.
- **Sexo pelo chamado** (sonda_chamado_sexo1, sonda_sexo2): o aviso `W_AnimalVocalizationNotification_C`
  (/HS3Animals/UI/HUD/…) recebe em `ApplyPayload` o struct `HS3AnimalVocalizationMessage {MessageDisplayTime, CallType,
  AnimalType, PlayerPawn, VocalizationActor}`. O widget só tem os textos (sem sexo). O ator do bicho tem
  `EcoSimCreatureId` e `CosmeticsComponent.ReplicatedCosmeticInfo.Sex` (0 macho, 1 fêmea). Gancho só guarda o nome
  do ator; o card procura depois. Teste no jogo (sonda_chamado_fake/fake2, 07/12): chamar
  `HandleIncomingPayload` do aviso vivo com um payload montado (VocalizationActor = bicho carregado) faz o jogo criar
  o aviso e o gancho dispara. `ator.CosmeticsComponent.ReplicatedCosmeticInfo.Sex` devolve TrivialObject (não serve):
  o sexo vem do `AnimalCosmeticsComponent` cujo `GetOwner()` é o ator. Resultado: `CreatureId=893930;Sexo=1`.
- **Teleporte da espreita no jogo (07/12, v0.1.318):** de (66486, −50815) mediu 12 candidatos, escolheu o ponto a
  300 m do ponto da espreita e 340 m da zona e teleportou; altura estável (−18005 → −18003), sem queda.

## ⚠️ O que fecha o jogo (não repetir)

- **09/12 (atualização Advanced Dogs, jogo 1.0.0-500.120476, motor 5.7.4.0): os mods de exemplo do UE4SS ligados no
  `ue4ss\Mods\mods.txt`** (KismetDebugger, EventViewer, CheatManagerEnabler, ConsoleCommands, ConsoleEnabler, LineTrace,
  BPML_GenericFunctions, BPModLoader, Keybinds — de uma instalação antiga do UE4SS no PC do usuário) faziam o jogo FECHAR
  ~10 s depois de CONTINUAR (carregando L_Hub → Colorado), sem linha no `UE4SS.log`/`output.txt` nem `crash_*.dmp`.
  Sem UE4SS entrou; com o UE4SS e só o HS3Discovery entrou e o autoteste passou nos 23 grupos, memória "ao vivo".
  Desde a v0.1.389 o app põe tudo do `mods.txt` em `: 0` ao abrir e ao instalar o mod (`instalador.desligar_mods_exemplo`,
  cópia em `mods.txt.antes_app`). O kit do app já vinha com `mods.txt` vazio.
- 09/12: abrir o executável do jogo direto (fora da Steam) abre outra cópia sem a conta Steam, que pede o contrato de
  licença da Nacon e não entra no save. Para focar a janela do jogo, clicar nela; nunca "abrir o aplicativo".

- Passar um PaperSprite direto para Canvas:K2_DrawTexture.
- Desenhar em render target na tela inicial / carregamento. Só em reserva.
- Guardar uma textura (UObject) no Lua para usar em outro tick.
- Hook Client_OnBagRequestFinished → crash ao vender o animal.
- 8 trocas de mochila no mesmo quadro → fila, 1 troca por segundo.
- Comandos velhos no cmd.txt executados na tela inicial → o mod descarta o cmd.txt ao iniciar.
- Falta de memória com a IA local (Ollama) junto com o jogo → IA tirada do app.
- Lista dentro de lista lida repetidamente (ACCESS_VIOLATION 0x34). Regra: não ler TArray/TMap dentro de struct dentro de TArray/TMap em laço frequente.
- Carregar os ícones do mapa (NavigationIconData, /HS3Core/UI/Map/MapIcons/StaticMapIcons/DA_*_MapIconData, campo Icon soft) com LoadAsset_Blocking: ACCESS_VIOLATION 0x10 duas vezes, mesmo com os nomes coletados antes e um por vez. Abandonado: o app desenha ícones SVG próprios.
- Gancho em NavigationPlayerStateComponent:OnNavigationActorDiscoveryStateUpdated (v0.1.32–34): o jogo fechou minutos depois de descobrir um estande (ACCESS_VIOLATION dentro de StaticConstructObject). Gancho tirado na v0.1.35.
- Copiar ou aumentar TArray de structs do jogo pelo Lua (arr[n+1] = arr[1] é cópia rasa): corrompeu memória (mapa grande, 30/11). Nunca fazer.
- Reler NavigationContentComponent.NavigationActorDataMap/ChildsMap logo após uma descoberta (ACCESS_VIOLATION 0xffffffffffffffff em lua_rawget, 30/11, ao ver uma uapiti). Agora as posições são lidas uma vez por reserva e guardadas.
- LoopAsync mexendo no Lua em paralelo com os ganchos do jogo (ACCESS_VIOLATION 0x0 em Lua::get_string, 01/12, marcando vários coelhos de uma vez). O LoopAsync roda numa linha separada que usa o mesmo Lua. Regra: todo laço usa LoopInGameThreadWithDelay (helper loopJogo / _G.HS3_LOOP no main.lua); as teclas (RegisterKeyBind) só ligam uma flag, e o laço do jogo grava o evento.
- 28/12 10h55m31 (v0.1.586, queda no MENU, L_Hub, 61 s depois de os ganchos do mod entrarem): `EXCEPTION_ACCESS_VIOLATION
  0x0000028fde4d1ab0` com o topo da pilha em `UE4SS!RC::Unreal::Hook::Internal::TDetourInstance<...,std::function<void(UObject*,
  FFrame&, void*)>>::Invoke()` (`DetourInstance.hpp:389`) e só quadros do jogo embaixo: **nenhum quadro de Lua**. É o despacho
  de ganchos de função de script do próprio UE4SS. Primeira vez com essa assinatura. Na hora: laços do mod leves e normais
  (`tempos.json`), nenhum comando do app, `output.txt` sem linha nova desde "Hook do chamado ativo" (10h54m30), `state.json`
  com `mapa: L_Hub`, `ok: false`. Causa do gatilho **não sabida**. O dono tinha aberto o jogo e deixado no menu. Não foi o
  Chrome do Playwright (primeira suspeita minha, errada: a queda é dentro do UE4SS). Pistas para a próxima vez: `card.lua`
  registra o gancho do "segure E" calado, na primeira vez que existe um `W_HS3InteractionPrompt_C` (sem linha no registro);
  os ganchos do binóculo e do chamado entram ainda no menu.
  **Hora da queda:** a calma de 60 s depois de o mapa do menu aparecer (10h54m30) acabou às 10h55m30; a queda foi no segundo
  seguinte, o primeiro em que as leituras "depois da calma" rodam no menu (`lerSlot`, e `listarComandosCao` no tique 72).
  O dono lembrou a regra já combinada: **nada do mod no menu; só dentro da reserva e uns segundos depois de entrar.**
  **v0.1.587:** `MUNDO`/`naReserva()`/`noMundo()` no `main.lua`. No menu principal (mapa do rancho sem `HS3StoreSaveGame`) o
  estado leva só o mapa e nada mais é lido (nem `pos.txt`); os ganchos do abate, binóculo, chamado e "segure E" só são ligados
  dentro de uma reserva, 20 s depois de entrar; `lerSlot` e a sala de troféus só com o save aberto há 20 s; os comandos do cão
  só na reserva. Teste em `teste_servidor.py` impede gancho solto ao carregar o mod. Ganchos já ligados continuam ligados se
  o jogador voltar ao menu na mesma sessão (o UE4SS não desliga gancho com segurança).
- 28/12 12h47m18 (v0.1.587, na RESERVA): a MESMA queda (`...Invoke()`, `DetourInstance.hpp:389`, endereço 0x1dee9d27e30). O dono saiu ao
  menu e voltou na mesma sessão; na passagem pela sede, 2 s depois do pouso e no segundo em que o carro nasceu. A v0.1.587 não
  resolveu: a causa não era (só) ler coisas no menu. Conferido na `UE4SS.dll` do kit com o `UE4SS.pdb` e o código do UE4SS (30afe5ff):
  - O texto do erro não traz "reading"/"writing address": é tentativa de EXECUTAR um endereço que o Windows não deixa executar.
  - A linha 389 vem logo depois de `call [this+0x20]` (RVA 0xB50EE2): a chamada da função original pelo **trampolim** do PolyHook.
    O trampolim é `new uint8_t[]` com VirtualProtect RWX (PolyHook, issue 206, aberta): divide a página com dados comuns.
  - O nome do modelo na pilha engana: `ProcessInternal` (2^56) e `ProcessLocalScriptFunction` (2^55) têm o mesmo código e o
    compilador juntou os dois. O instalado é o **ProcessLocalScriptFunction** (o único com uso no `UE4SS.log`).
    Por isso `HookProcessInternal = 0` NÃO adianta. `HookProcessLocalScriptFunction = 0` tiraria o gancho, mas mata os ganchos
    do binóculo, do chamado e do "segure E" (RegisterHook em função de Blueprint só funciona por ele).
  - Não é gancho velho do mod apontando para tela descarregada: o UE4SS procura gancho de Blueprint pelo nome, a cada chamada.
  - **Não sabido:** o que tira a permissão (ou libera a memória) do trampolim, e se sair ao menu e voltar é mesmo o gatilho.
  - `bridge/vigia_ganchos.py`: de meio em meio segundo lê os ganchos instalados (ponteiros em UE4SS.dll+0x1360D30..0x1360E00; nome em
    +0, original em +0x20) e a permissão da página (VirtualQueryEx); só escreve no `hs3companion.log` quando muda
    ("memória dos ganchos: PERDEU A PERMISSÃO"). Bytes iguais = trocaram a proteção; bytes diferentes ou memória devolvida = foi liberada.
  - 28/12 13h50 a 14h05, v0.1.588, teste pelo controle remoto: reserva -> menu -> reserva 3 vezes, com a passagem pela sede e o carro
    nascendo (13h57m17, 13h59m45, 14h02m07): **não caiu**. A queda não é certa a cada volta do menu.
    Lido com o jogo aberto (`dev\memoria_pedido.json`, ler): o trampolim do ProcessLocalScriptFunction fica num bloco de 112 bytes
    (LFH) da memória comum do processo, entre restos de textos antigos; página RWX. Do bloco: 9 bytes do começo da função,
    `ff 25 49 00 00 00` (jmp [rip+0x49]) e, nos bytes 88 a 95, o endereço de volta para o jogo. Se esses 8 bytes forem pisados, o
    jogo salta para um endereço qualquer: dá a mesma queda ("executar" um endereço de dados) sem a permissão ter mudado. Hipótese
    nova, tão boa quanto a da permissão. O vigia (v0.1.589) passa a guardar o bloco inteiro (104 bytes), a cada 0,2 s, e diz
    "BYTES MUDARAM", "PERDEU A PERMISSÃO" ou "MUDOU DE LUGAR". Na próxima queda: comparar o endereço do erro com o "volta para".
  - 28/12 14h12 (medido, `dev\menu_ver.lua`, só leitura): **a v0.1.587 só parava o mod no menu da 1ª vez.** O menu principal e a
    tela de título são o próprio rancho (L_Hub) com o caçador dentro. Voltando de uma reserva ou do casarão, o save continua
    aberto (`HS3StoreSaveGame` válido), o estado saía com `ok = true` e o mod lia tudo ali (mochila às 14h11m01, no menu).
    O que distingue (v0.1.590, `menuNaTela`): no menu e no título `pc:GetViewTarget()` é um `CineCameraActor` e o cursor aparece;
    no menu a janela `W_HS3MainMenu_C` está ativa, no título a `W_HS3Startup_C`. Andando no casarão a vista é o próprio
    caçador (`B_HS3Character_C`) e só o HUD está ativo. Do casarão para o menu o controle e o caçador são os MESMOS objetos.
    Não é prova de que isso causava a queda: nos 3 testes de hoje o mod leu no menu e não caiu.
- 29/12 11h21m42 (v0.1.604, na RESERVA, 5 min depois de entrar, 1,2 s depois de um comando de voz ao cão): a MESMA queda pela 3ª vez
  (`...Invoke()`, `DetourInstance.hpp:389`, `0x0000015cb3e476b0`). Com o vigia ligado, o que ficou **provado**:
  - O endereço do erro é exatamente o do trampolim do `ProcessLocalScriptFunction` anotado às 11h16m26 (`0x15cb3e476b0`, RWX,
    volta para `0x7ff72d28fac9`). O jogo tentou executar o começo do trampolim e o Windows negou (erro sem "reading/writing" =
    tipo 8, execução).
  - O vigia olhava a cada 0,2 s e não anotou NADA entre 11h16 e o "o jogo fechou" das 11h21m45, que vem ~3 s depois da queda
    (o jogo ainda fica vivo gravando o relatório). Logo a página era RWX e os 104 bytes eram os mesmos antes e depois:
    **não foi memória liberada nem bytes pisados; a permissão de execução some e volta em menos de 0,2 s.**
  - Quem pode fazer isso, conferido na `UE4SS.dll` do kit (todas as chamadas, pela tabela de importação, com o `UE4SS.pdb`): a DLL
    só troca permissão em `PLH::MemAccessor::mem_protect` (PolyHook), usada ao instalar ou tirar gancho (abertura do jogo). O
    único `WriteProcessMemory` é o `safe_mem_write` do PolyHook, também só na instalação. Do PolyHook só existem na DLL o
    `Detour` e o `IatHook`. **O UE4SS não troca permissão durante o jogo.** O app só abre o jogo para leitura
    (`PROCESS_QUERY_INFORMATION | PROCESS_VM_READ`). O Lua do mod não tem como.
  - O trampolim vem de `new uint8_t[]` -> `malloc` da `ucrtbase` -> a memória comum do processo (blocos de 112 bytes), a mesma
    de toda DLL do jogo que usa `malloc`. A Microsoft avisa na página do `VirtualProtect` para não trocar a proteção de blocos
    de `HeapAlloc`, porque vários blocos dividem a mesma página: quem tira a permissão de um bloco vizinho por um instante
    (o costume de "deixar gravável, escrever, devolver") tira a do trampolim junto. Na sessão da queda, `InitGameState` e
    `CallFunctionByNameWithArguments` estavam na mesma página (`...47870`, `...47950`).
  - **Não sabido: quem faz a troca.** Não está no UE4SS, no app nem no mod. O vigia (v0.1.605) lista as DLLs de fora dentro do
    jogo e faz uma olhada rápida de 3 ms a cada volta ("PISCOU") para pegar a troca e a hora dela.
  - As 3 quedas foram no `ProcessLocalScriptFunction` porque ele é o gancho mais chamado (toda função de Blueprint do jogo):
    numa janela de microssegundos, só ele passa lá com frequência. O gatilho de cada vez (menu, carro nascendo, cão) é acaso.
  - **Correção (v0.1.605):** o mod não usa mais gancho de função de Blueprint. Binóculo: o card "Animal avistado" na área de
    avisos traz o botão de rastrear, `W_TrackAnimal`, com o número do animal na variável `Animal Id`; o resto é lido do próprio
    animal (`Scripts/avisos.lua`). Chamado: `VocalizationPingListener.Actors` (cada `AVocalizationActor` tem `Animal`).
    "Segure E": já vinha de `GetInputKeyTimeDown`. O instalador põe `HookProcessInternal`, `HookProcessLocalScriptFunction`,
    `HookBeginPlay` e `HookEndPlay` em 0 no `UE4SS-settings.ini` (`instalador.desligar_ganchos_sem_uso`). Ganchos de função
    nativa (`/Script/...`: abate, tecla E das câmeras) trocam o ponteiro da função e não usam trampolim.
  - O que se perde: o card do jogo não guarda o potencial genético. O app completa com o do save (médios e grandes) ou calcula
    pela genética e idade (caça pequena e aves, marcado `potencial_estimado`, fora da calibragem).
  - Risco que fica: `EngineTick` (1 vez por quadro) e `StaticConstructObject` usam trampolim do mesmo jeito, e não dá para
    desligar (o laço do mod e o próprio UE4SS dependem deles). São chamados centenas de vezes menos que o de Blueprint.
  - Relato parecido no UE4SS (#1463, outro jogo): `HookProcessLocalScriptFunction = 0` é o contorno usado lá também.
  - **Teste no jogo (29/12 12h12 a 12h17, v0.1.605):** o jogo abriu com 6 ganchos (sem ProcessLocalScriptFunction, BeginPlay e
    EndPlay). Sonda `dev\sonda_avistado2.lua`: `ApplyPayload` do card "Animal avistado" grava o número do animal em
    `W_TrackAnimal["Animal Id"]` (no molde o valor parado é -1); `HandlePayload` chamado pelo Lua não cria card;
    `zona:SpawnNotificationClass(classe, segundos)` cria. O card criado apareceu em `SpawnedNotificationWidgets` com o número,
    o mod leu sem gancho, o app desenhou a ficha em 0,08 s e ela entrou no lugar do card do jogo. A leitura custa 0,02 ms por
    volta de 50 ms. `FindFirstOf("VocalizationPingListener")` acha `BP_VocalizationPingListener_C` (lista vazia sem chamado).
    Falta ver: marcação de verdade pelo binóculo e chamado de verdade.
  - **29/12 14h24, queda NOVA causada pela v0.1.605** (`EXCEPTION_ACCESS_VIOLATION reading address 0x70`, pilha
    `push_nameproperty` <- `convert_lua_table_to_struct` <- `call_ufunction_from_lua` <- gancho do abate): a espécie do animal
    avistado era guardada como tabela Lua fingindo ser FName (`{ TagName = { ToString = ... } }`). No abate ela vai para o jogo
    (`IsCaliberCompatibleWithAnimal(calibre, especie)`) e o UE4SS lê a tabela como se fosse um nome: fecha, e o pcall não segura.
    Só acontecia com animal marcado no binóculo na mesma sessão e depois recolhido. **Regra: em estrutura entregue a função do
    jogo, campo de nome é sempre `FName("...")`, nunca tabela.** Corrigido na v0.1.606 (`FName(m.especie)` e conferência do tipo
    antes da chamada). A marcação de verdade pelo binóculo funcionou sem gancho nessa sessão (14h15 e 14h23).
  - Cuidado em sonda: `LoopInGameThreadWithDelay` NÃO para quando a função devolve `true` (a sonda 1 ficou rodando até o jogo
    fechar). Em laço de sonda, use uma variável "feito" e saia no começo da função.
  - DLLs de fora dentro do jogo às 12h12: só as da Steam (`gameoverlayrenderer64`, `steamclient64`, `vstdlib_s64`, `tier0_s64`).
    As do driver de vídeo ficam em `C:\Windows\System32\DriverStore` e a lista do vigia ainda as esconde.
- 07/12 12h39 (queda no MENU): ACCESS_VIOLATION lendo 0x18 dentro de uma função de UObject (setup_member_functions),
  vinda de um laço do mod. 0x18 é onde fica o nome (FName) do UObject: GetFName()/GetFullName() num objeto VAZIO
  (ponteiro nulo) lê ali e derruba o jogo; pcall não segura. Era o clima (env.CurrentWeatherCondition:GetFName()),
  que no menu é vazio. Regra: antes de GetFName/GetFullName/GetClass, conferir o objeto com :IsValid(); o clima só
  é lido dentro da reserva.
- 19/12 08:40 (v0.1.483, viagem da Sede para o Colorado): a MESMA queda 0x18 (laço do jogo → 5 pcall →
  setup_member_functions lambda_2). No UE4SS (LuaUObject.hpp) lambda_1 = GetFullName (devolve nil em objeto vazio,
  não cai) e lambda_2 = **GetFName** (lê o nome em +0x18 sem conferir): a queda é GetFName num objeto VAZIO, a 5 pcall
  de fundo. GetClass num vazio cairia em 0x10. Último state.json às 08:40:39 ainda na Sede.
  Caminho que bate (rodava a cada 15 s também na Sede, sem esperar o mapa): loopJogo → periodic → writeEquipamento →
  eq.municao → item → `it.ItemDef:GetFName()`. Na viagem os HS3InventoryItemInstance são desmontados e ItemDef fica
  vazio. Primeira hipótese (procura da estrutura de caça) estava ERRADA: o dono não estava em torre, e aquela linha
  cairia em 0x10. Desde a v0.1.485: IsValid no item e no ItemDef (main e municao.lua), em RowStruct, BehaviourStateEnum,
  info.Animal, dono do chamariz e nos ajudantes classe()/curto(). Regra: **toda propriedade que aponta para objeto
  pode vir vazia; IsValid antes de GetFName/GetClass**, mesmo dentro de pcall e mesmo em objeto achado por FindAllOf.
- 07/12 06:38 (v0.1.315): ACCESS_VIOLATION 0x34 dentro de TArray:ForEach chamado de dentro de outro TArray:ForEach
  (pilha: laço do jogo → 3 pcall → ForEach → ForEach). 90 s depois de um teleporte (fim do calmo) o mod fez tudo no
  mesmo segundo: 12 ícones no mapa do jogo (barracas + paradas da rota), 6 barracas 3D (1 por segundo) e as leituras de
  lista dentro de lista (descobertas do save em exportPois e contratos). O usuário mexia nas paradas da rota (cada
  mudança regrava a lista de ícones do jogo). Desde a v0.1.316: `listasLivres()` no main.lua — leituras de lista dentro
  de lista só 30 s depois do fim do calmo e 15 s depois de o mod mexer no mapa do jogo (`_G.HS3_MAPA_MEXEU`, anotado
  por barracas.lua e barraca3d.lua); barraca 3D uma a cada 2 s; contratos lidos só ao entrar, 6 s depois de um abate e
  quando a assinatura barata (tamanho de ActiveContracts + rastreado) muda; a rota com várias paradas saiu do app.
- 08/12 19:22 (v0.1.377, ao entrar no Colorado): a MESMA queda 0x34 (laço do jogo → 4 pcall → TArray:ForEach →
  TArray). Sequência no output.txt: fim do calmo 19:21:44 (save carregado), 12 barracas 3D uma a cada 2 s até 19:22:06,
  e 15 s depois três leituras pesadas em 3 s: horários (19:22:23), contratos (19:22:24, contratos_jogo.json gravado) e
  pontos e zonas (19:22:26, nunca terminou; descobertas do save = lista dentro de lista). De manhã (07:16) a mesma
  sequência passou: é intermitente. Desde a v0.1.378: 45 s (antes 15) depois de mexer no mapa do jogo, e só UMA
  leitura de lista dentro de lista por vez, com 4 s entre elas (`vezDaLista()` no main.lua: pontos e zonas,
  contagem de descobertas, horários, carreira, troféus, contratos, calibres); clima e moedas (leves) esperam 2 s
  depois de uma pesada (`listaSossegada()`), sem tomar a vez delas.
- 09/12 21:45 (v0.1.421, ao entrar no Colorado depois de reabrir o jogo): a MESMA queda 0x34, 3ª vez (laço do jogo →
  3 pcall → método de TArray). Sequência: jogo aberto 21:41:43, teleporte do app 21:42:53, save carregado 21:44:24,
  12 barracas 3D até 21:44:46 e a queda às 21:45:30–31 = exatamente 45 s depois de mexer no mapa, quando
  `listasLivres()` libera a 1ª leitura pesada. Comandos do cão logo depois de abrir o jogo davam OK e o cão não fazia
  nada (antes de reabrir, funcionavam). Suspeita: logo depois de carregar, a memória tem a cópia velha dos objetos do
  save (menu/rancho) à espera de ser apagada, e o FindFirstOf devolve a mais antiga. Desde a v0.1.422: para
  NavigationSaveData, HS3StoreSaveGame, HS3ReputationSaveSlotChunk, HS3WeaponSaveSlotChunk e HS3CharacterAssetSaveGame
  o FindFirstOf do mod devolve a cópia MAIS NOVA (última do FindAllOf, nunca Default__); e a pausa depois do teleporte
  voltou a 90 s para tudo (pedido do usuário). Se cair de novo igual, a suspeita estava errada.
  **Caiu de novo igual às 22:02 (v0.1.422): a suspeita estava errada.** O relatório dessa vez mostrou ForEach dentro de
  ForEach (lista dentro de lista). Comparando com a entrada que deu certo de manhã (barracas até 11:10:26, "pontos e
  zonas lidos" às 11:11:24 = 58 s depois): as quedas de 08/12 19:22, 09/12 21:45 e 22:02 foram todas no momento do
  exportPois, que nunca terminou. Desde a v0.1.424: o app grava `geo_<reserva>.lua` (posições de pontos e zonas, das
  leituras que deram certo; apagado quando o jogo atualiza) e o mod usa o arquivo em vez de reler
  NavigationActorDataMap/NavigationActorDataChildsMap (3 listas). As descobertas (DiscoverStatusLists, 2 listas)
  continuam sendo lidas. Nos 5 primeiros minutos depois de entrar numa reserva, cada leitura pesada deixa "lendo: X"
  no output.txt ANTES de começar: se cair de novo, a última linha diz qual foi.
  **22:15 (v0.1.424), 4ª queda: o rastro mostrou "lendo: descobertas do save (pontos e zonas)"** (as posições já vieram
  do arquivo do app às 22:15:13): é a lista de DESCOBERTAS (NavigationSaveData.DiscoverStatusLists[nível]
  .DiscoveryStatesList, ForEach dentro de ForEach) que derruba o jogo nos primeiros minutos depois de entrar (a contagem,
  só GetArrayNum, passou às 22:14:46). Desde a v0.1.425: nos 5 min depois de entrar numa reserva o mod não lê essa lista
  (exportPois, contarDescobertas e descobrirZonas); o geo_<reserva>.lua do app traz também o estado/descoberta da
  última leitura, que vale nesse meio-tempo.
- 05/12 15:12 (v0.1.287, patrulha andando no Colorado): "Fatal error: AsyncLoading2.cpp Loading is stuck, flush will never
  finish". No mesmo segundo do último registro do mod: "descobrir: 2 de 2 zonas" (marca zonas como descobertas
  ACRESCENTANDO itens em NavigationSaveData.DiscoverStatusLists[nível].DiscoveryStatesList — lista de structs dentro de
  lista, que a regra do TArray já desaconselha — e o mapa do jogo reage carregando os ícones da zona, os mesmos que
  fecharam o jogo com LoadAsset_Blocking). O mundo carregava em volta (patrulha andando). Rodou ~10 vezes antes no
  dia sem problema: é intermitente. Desde a v0.1.288 a marcação vem DESLIGADA de fábrica (Ajustes) e nunca roda com
  a patrulha/andar automático ativo. Não confirmado 100% (a pilha só mostra o gancho de Tick do UE4SS).
- Escrever propriedade soft pelo Lua (PreviewMesh, 01/12) fechou o jogo. Nunca.
- Carregar classe por caminho suave (02/12, 08:11): KSL:LoadClassAsset_Blocking(KSL:MakeSoftClassPath(...)) numa sonda de balística → ACCESS_VIOLATION 0x70 em push_softobjectproperty (call_ufunction_from_lua). A sonda listava as balas pelo registro de assets (AssetRegistry:GetAssetsByPath) e carregava cada classe. Nunca usar LoadClassAsset_Blocking / MakeSoftClassPath / TSoftClassPtr pelo Lua; não usar o registro de assets para carregar classes. A balística das munições ficou com valores de referência (bridge/balistica.py). Os carregamentos de item por GetSoftObjectReferenceFromPrimaryAssetId + LoadAsset_Blocking (loja, compra, nítido, exportar) seguem seguros.

## ⚠️ Erros do app (não repetir)

- Nome de atributo repetido no companion.py (02/12): a grade de alturas da emboscada foi guardada em self._alturas, nome que cuidar_posicao já usava para a lista das últimas alturas do caçador → unsupported operand type(s) for +: 'dict' and 'list' a cada volta do ciclo (milhares de vezes desde 09:26), travando a gravação das barracas (sem barraca 3D nem ícone novo). Corrigido na v0.1.192 (_grade_alturas). Desde então cada passo do ciclo roda isolado (_passo): um passo com erro não trava os outros e o erro sai com o detalhe no registro.
- Testes no Windows do CI (02/12): o cache de arquivos do app compara a data de modificação e o relógio do Windows anda de ~15 ms em ~15 ms; dois testes seguidos davam a mesma data e o app lia o arquivo velho. O escrever dos testes garante data sempre crescente.

## ⚠️ O que deixa o jogo lento (02/12)

- 06/12 23h14: o plano da espreita partia de onde o caçador estava (km da zona) e pedia ao mod o relevo da rota
  inteira: 9.048 pontos de traço de linha no jogo, ~35 s; nesse tempo barraca 3D e bichos no mapa atrasaram. O plano
  da espreita agora parte do ponto de chegada.
- App (07/12): /api/estado mandava ~96 KB por segundo (54 KB eram os 30 últimos abates, 10 KB estatísticas) e a página
  refazia tabelas e pedia /api/trofeus a cada segundo; zonas (~650 KB) a cada 6 s. Agora abates/estatísticas e zonas
  só vêm quando mudam (versão md5), o HTML só troca quando muda e a sala de troféus atualiza ao abrir a aba / a cada
  20 s. A busca do contêiner na memória (≈130 s de CPU) espera 10 min depois de não achar e cede a vez a cada bloco.

- FindFirstOf varre todos os objetos do jogo a cada chamada; quando o objeto não existe (menu ESC, tela inicial) vai até o fim. O mod chegou a fazer dezenas por segundo (controle do jogador em 30 lugares) e o card de situação procurava a área de avisos 20×/s no menu. Agora o main.lua troca o FindFirstOf global por uma versão com cache: achado vale 10 s (conferido com IsValid), não achado espera 2 s, troca de mapa limpa.
- FindAllOf sempre varre tudo: no hud.lua só quando o pedido muda ou a cada 10 s.
- Leitura completa dos alvejados (CreatureShotMap + acertos de cada animal + FindAllOf("AnimalCharacter")) a cada 4 s engasgava a tela de abate: agora só nos 3 min depois de um tiro novo (contagem barata a cada 4 s) ou com ferido por perto; fora disso a cada 30 s; nunca com a tela de abate aberta.
- Regra: laço de 50 ms (card.lua) não chama FindFirstOf; guarda o objeto e confere com IsValid.

## Armas, munição e acessórios

- Calibre da arma nas CompatibilityTags (Inventory.Ammo.*, comparar por prefixo). Munição: Cosmetics.Weapons.Attachments.Ammo.
- Acessórios: Scope.Type.Normal, FrontBarrel.Suppressor, FrontBarrel.MuzzleBrake, UnderBarrel.Bipod.
- Id na mochila ID_X ↔ loja DA_X_StoreItem ↔ arma equipada B_GunInstance_X_C. Tabela espécie × calibre: DataTable CaliberCompatibility.
- Balística: as classes de bala (AHS3ProjectileBase: MassGram, LaunchVelocityCmS, EnergyLossPerCm…) só carregam pelo caminho do crash 15. O app usa energia de referência por calibre (cargas de fábrica) e perda por 100 m aproximada.

## Arquivos do mod (pasta HS3Discovery)

- Scripts\main.lua (carregado ao abrir o jogo) · exportar.lua, mochila.lua, contratos.lua, hud.lua, nitido.lua, licencas.lua, card.lua (recarregados a cada uso) · barracas.lua (mapa do jogo: barracas e emboscada) · barraca3d.lua · relevo.lua · autoteste.lua.
- Mod escreve: state.json, pos.txt (09/12: "x y z yaw" a cada 0,2 s quando muda, para a seta do mapa), events.jsonl, barraca3d_chao.txt (23/12: id, z, inclinação, lado), cameras\ (fotos das câmeras de trilha, o app apaga depois de tratar), animais.json, equipamento.json, calibres.json, catalogo_v2.json, jogo_dados.json, mochila.json, armas.json, arma_mao.json, cao_comandos.txt, licencas.json, contratos_jogo.json, pois_*.json, zonas_*.json, relevo.txt, visada.txt, autoteste.json, output.txt, img\. App escreve: cmd.txt, hud.txt, barracas_jogo.txt, cameras_jogo.txt (23/12), emboscada_jogo.txt, visada_pedido.txt, cards\ (fichas, sit_pronto.txt, seta.png, anel_00..12.png). Ícones do mod: icones\barraca.png, emb_alvo.png, emb_zona.png, emb_rota.png.
- Scripts de teste: tools/dev-mod/ no repositório; rodam pelo comando script x.lua a partir de HS3Discovery\dev\. Mandar cada sonda com nome novo (nome repetido pode entregar o conteúdo velho). Só rodar sonda no jogo com o usuário pedindo/autorizando.

## App (histórico)

- v0.1.22: visual "painel de campo". v0.1.24: gerador de contratos combinados (bridge/missoes.py). v0.1.26: sem IA.
- v0.1.27: Diário → "Montar a caçada" por espécie. v0.1.28: licenças e balística de todas as reservas.
- v0.1.29: instalável em outro PC (bridge/instalador.py, UE4SS embutido), "Começar do zero", névoa só sob pedido.
- v0.1.30: celular (servidor 0.0.0.0, PIN, QR, layout de celular, botões "?").
- v0.1.31: auditoria, Mochila "o que vai caçar", Diário por reserva, contratos só com armas/munição que você tem, mapa em JPEG leve (bridge/imagens.py).
- v0.1.32/33: passar o tempo; pino corrigido (tirar no jogo tira no app); contratos do Earl por reserva (campo reserva = Texas/Colorado/Polônia; contratos antigos vão para a reserva onde vive o animal, entre as já visitadas); estruturas de caça descobertas na camada Pontos; ícones SVG no estilo do jogo; app Android (android/, WebView em Java; procura o PC na rede por /api/ping, que não pede PIN; chave hs3.keystore; job android do build anexa HS3Companion.apk à release). O app do celular só abre as telas do app do PC: mudança nas telas não pede reinstalar.
- 30/11–01/12: carreiras por save; classes de idade; dilema contrato × PROTEGER na ficha; laços do mod na linha do jogo.
- 02/12: lote grande em bridge/painel.py (+ balistica.py, web/lote.js): emboscada, energia/licença/zonas na ficha, estande, coleção, lucro, dossiês, maturação, gráfico da população, comparar armas, temporada do Earl e preço pelo censo, troféu para compartilhar, avisos falados, cópia automática do save (copias_do_save\saveslot_N\, 12 últimas).
- v0.1.190–192 (02/12): emboscada com rota por trilhas e terreno, ponto com visão, equipamento, plano que acompanha o jogador, zonas abertas e alternativas, rota contra o vento e longe de animais vivos, emboscada no mapa do jogo, aviso falado de chegada à zona.
- 02/12 tarde/noite: tocaia (regras em docs/regras-tocaia-hs3.md), missões de tocaia e urgentes do Earl, campanha do Earl e confiança, relevo/visão medidos no jogo, arma na mão, fotos dos cães pelo rosto, testes automáticos no CI.
- 05/12: aba Troféus (bridge/trofeus_vistos.py, web/trofeus.js, /api/trofeus_vistos): só avistamentos de possíveis troféus (lendário, genética × pontos máx. ≥ ouro, top 3 machos do censo ou potencial ≥ 75%; cervos/carneiros/antílopes/bisões só machos; some quem foi abatido ou sumiu do censo), camada "Troféus vistos" no mapa e Viajar ao ponto de viagem mais perto da zona da espécie (até 400 m do avistamento). Ficha do mapa passou a mostrar a classe de idade.

## Teleporte sem altura (07/12)

- O mod mede o chão no destino com LineTrace; com o destino a ~3 km o terreno não carregou, o traço falha e o mod cancela ("viagem cancelada: sem altura do chão no destino"). Perto (≤500 m) funciona. Solução no app: viagem em etapas (ponto do mapa com altura + saltos de 500 m).
- 07/12 01h07: a grade de alturas (50 m, com aves voando) largou o caçador no céu e ele desmaiou. Teleporte só usa altura exata (ponto do mapa/barraca a até 30 m); caindo (chao=false e a altura desce >8 m) logo após um teleporte, o app pede o teleporte sem altura e o mod mede o chão já carregado.

## Inventário do que dá para ler (07/12, sondas dev\sonda_inventario1.lua e 2, só leitura, jogo seguiu normal)

Lido no jogo, no Colorado, com o jogo aberto. Nada disso o app usa ainda.
- Clima e vento (EnvironmentManagerComponent): data do jogo (Year/Month/Day), Latitude/Longtitude/TimeZone,
  CurrentWeatherCondition (ex.: WeatherCondition_Clear_Calm), previsão do clima (CurrentWeatherForecast.Entries:
  WeatherConditionAssetId + StartDateInTicks/EndDateInTicks, 5 h) e do vento (CurrentWindForecast.Entries:
  DesiredAngle + ticks, 4 h; viu 251→267→283→300→319°). Ticks = FDateTime (100 ns desde o ano 1).
- Jogador: HS3CharacterAttributeSet (Heartbeat 60, MovementSpeed 195, SprintSpeed 278, HunterSense*),
  HS3AttributeSet_Detection (Visual 0,90 · Sound 0,95 · Smell 0,98 = efeito das roupas; InHuntingStructure),
  HS3AttributeSet_Scope (Zoom/MinZoom/MaxZoom, ZeroingDistanceValue). HS3AttributeSet_Weapon fica no PlayerState e
  dá tudo 0 (não serve para comparar armas).
- Nível por XP NÃO existe no HS3: PlayerLevelFunctionLibrary dá XP -1 / nível -1 e MiscPlayerProperty.XP = 0.
  A progressão é a reputação por vendedor: ReputationPerVendor[tag] = { Reputation, ReputationStreak };
  Default__HS3ContractDeveloperSettings: níveis 1–5 a cada 200 (teto 1000), bônus de sequência até 25,
  contrato diário dá 10 (fácil) / 25 (médio) / 50 (difícil).
- Save (chunks, mapa por mapa): PlayerMovement (andou, dirigiu, pulos), AnimalTracks (pegadas achadas por espécie),
  AnimalBagged (abatidos/vendidos/empalhados por espécie; "tiros" vem 0) + WeaponData (abates por tipo de arma e por
  arma), cães (raça, nome, XP 0), HS3ContractsSaveChunk.PerMapReputationContractSaveData[mapa].CompletedUniqueContracts
  (contratos de história já feitos, ex.: DA_Contract_Story_Ranger_COL_06_Wolves).
- Diário de campo: FieldJournalObjectiveSystemSaveSlotChunk.CompletedObjectives é MAPA por reserva (não lista):
  [mapa].CompletedObjectives[] = { AssetId, SubjectKey (espécie/arma), ObjectiveType } (Colorado 40, Texas 32).
  Os objetivos existentes são objetos carregados: FieldJournalObjective_BaggedAnimal (59), _FindAnimalTracks (11),
  _WeaponTypeKills (54), _PlayerMovement (6), _AllGeneratedObjectives (4), com Title em português e marcadores
  ({0}, {Species}, plural). O gerente do jogador declara 87.
- Bichos carregados: AnimalBehaviourComponent (BehaviourStateValue, bIsAlerted, ansiedade, curioso, toca, Vocalization
  EAnimalVocalization). Os nomes dos estados por família (E_Cervidae_BehaviourStates etc.) vêm como NewEnumeratorN:
  número sem nome. A classe do bicho já diz idade/sexo (BP_Elk_AdultFemale_a, BP_BighornSheep_Juvenile_a, _Mature_a).
- Não achado / vazio: HS3QuickHuntSaveChunk (sem caçada rápida), itens colocados (PlaceableItemManager.PlacedActorData
  vazio), vida do carro (0 sem carro carregado), bônus de reputação (listas vazias).

- 07/12 10h: **fecha o jogo**: chamar GetFieldJournalObjectiveProgressText / GetObjectiveTitle num objetivo do diário
  (LowLevelFatalError "Pure virtual not implemented (UBaseFieldJournalObjective::GetFieldJournalObjectiveProgressText)").
  Ler só os campos. Campo que a subclasse não tem (ex.: Amount num WeaponTypeKills) volta como TrivialObject, não nil:
  conferir type(v) == "number".
- Scripts\carreira.lua (07/12, testado no jogo antes de ligar): carreira.json com abates/vendidos/empalhados por espécie,
  abates por tipo de arma, distância a pé (em METROS: o objetivo "Caminhe" pede 1000/10000/50000 e o save tem 299886 no
  Colorado), objetivos do diário com a meta (Amount, RequiredAmountOfKills, WalkingDistance) e os cumpridos por reserva
  (chave gerador|assunto|tipo; bateu 40 no Colorado com o save), contratos de história feitos. 89 objetivos ativos no Colorado.
- Contratos de história: tools/dados/contratos_jogo_export.json (181 contratos) -> bridge/contratos_catalogo.py
  (tools/contratos_catalogo_build.py). Cada vendedor: 5 destravam nos níveis 1–5 de reputação (o guarda tem mais 6 do começo).
  Diário paga 10/25/50 de reputação por dificuldade e +5 de sequência.
- Camuflagem (HS3AttributeSet_Detection): o número SOBE com as peças melhores (soma dos stats da roupa vestida: visual 0,90,
  som 0,95, cheiro 0,98) -> maior = mais escondido, como a Loja mostra. Em 4 leituras seguidas não mudou.
- Clima: estado.clima (main.lua, a cada 30 s): CurrentWeatherCondition:GetFName(), CurrentWeatherForecast.Entries com
  StartDateInTicks/EndDateInTicks (DateTime do jogo; o mod manda em minutos = ticks // 600000000), Year/Month/Day e
  InGameClockSpeed (4: 1 hora do jogo = 15 min reais). Não há campo de temperatura (só a função GetTemperature, não testada).

- Chamado de verdade (07/12 10h42, dev\sonda_chamado_log2.lua): o payload do W_AnimalVocalizationNotification traz em
  VocalizationActor um AVocalizationActor (o som), não o bicho; o bicho está em VocalizationActor.Animal
  (BP_WhitetailDeer_AdultMale_a_C, sexo 0, EcoSimCreatureId 91017). O teste da manhã passou porque o aviso falso recebia o bicho.

- Data do jogo (07/12 10h55): EnvironmentManagerComponent.Year/Month/Day ficam parados (1º/11/2023) mesmo quando o dia
  vira; só CurrentSolarTime anda. Ao reabrir o jogo (11h23) a data veio 2/11: só é atualizada ao carregar. A previsão (CurrentWeatherForecast) também não é renovada depois que a hora dá a volta
  (dormindo): ficou presa na noite do "1º nov". O app não mostra a data e ignora "próximo clima" a mais de 6 h.

- Cão no "trazer" (07/12 11h12, dev\sonda_cao_traz.lua): CompanionState 5 = Retrieve; o bicho na boca aparece em
  HS3CompanionPawn.CompanionPhysicsHandle.GrabbedComponent. Com o bicho na boca, Server_RequestCompanionsGoTo faz o cão
  LARGAR na hora, onde está, e ir ficar no ponto (estado 6 e depois 8 = Stay). Blackboard do cão: MoveLocation,
  AnimalToRetrieve, bIsHoldingObjectInMouth, OwningPlayer, CompanionState… O esconderijo pequeno (não torre) NÃO liga
  InHuntingStructure: para saber se você está numa estrutura, olhar também HuntingStructureActor a até 4 m.
  07/12 17h46: no jogo o "trazer" busca todos os bichos mortos, um por vez. O "ir até" que faz largar fora da
  estrutura troca o comando do cão e acaba essa sequência (no registro: 3 "trazer" seguidos às 16h57–16h59, um por
  bicho). Agora o mod pede "trazer" de novo 3 s depois de largar (o cão aceita "trazer" em "fica": 16h58 funcionou) e
  para quando não tem mais bicho (cão não entra no estado 5 em 10 s), no 10º, ou se o cão pegar de novo um bicho já
  largado (mesmo dono ou a até 4 m de onde largou): aí larga ali e para.

- Teleporte no ar (07/12 12h08–12h17): o chão medido de LONGE (antes da viagem) vem da colisão grosseira do terreno
  ainda não carregado e sai metros errado; o mod trocava a altura certa do app (ponto do mapa/barraca) por essa medida.
  Parar a queda depois não funciona (usuário). Agora: com altura do app e destino a mais de 300 m, vale a do app; o mod
  só mede com você a até 300 m. Sem altura conhecida, o app vai em etapas de 300 m (PASSO_ETAPA). Ir até a barraca:
  10 m a oeste do ponto guardado (a barraca 3D fica no próprio ponto).
- Barraca 3D (07/12 12h10): o apagar (K2_DestroyActor) esperava o calmo de 90 s depois de cada teleporte; agora vale
  10 s depois de entrar na reserva. Criar continua só depois do calmo (criar com a reserva carregando fecha o jogo).
- Barraca 3D flutuando (07/12 12h30): a cada reserva carregada a barraca é recriada e o chão era medido de novo com
  você longe; deu a mesma falha do teleporte (411756: -19448 ao montar, -19212 depois = 2,4 m no ar; fe4eb8 +2,2 m).
  Agora o chão medido com você a até 300 m fica em barraca3d_chao.txt (id, z) e vale nas próximas vezes; sem ele a
  barraca nasce provisória e é assentada (K2_SetActorLocation) quando você chega a 300 m. Para medir com a barraca
  já criada, a colisão dela é desligada durante o traço (senão o traço bate no teto da lona).

## Barraca: viagem pelo mapa do jogo em morro e barraca que "não reaparece" (08/12 06h50, pelo registro)

- A viagem rápida do MAPA DO JOGO para as barracas do app chegava em 4 pontos a 10 m da barraca, na altura da barraca
  + 2,5 m. Em morro o chão a 10 m de lado pode estar 4–5 m acima (Barraca 11: chegada 5,1 m acima da barraca): o
  caçador nascia dentro da terra e desmaiava. Agora `barracas_jogo.txt` leva no 6º campo a chegada exata
  ("x,y,z", onde o caçador ficou de pé) e `barracas.lua` põe os 4 pontos nela (+30 cm). `barraca3d.lua` lê só os 4
  primeiros campos (não muda).
- Barraca montada até 90 s depois de um teleporte só aparece no jogo quando o calmo do mod acaba (criar o objeto com
  a região carregando fecha o jogo: isso não muda). O usuário, sem ver a barraca, comprou de novo: 5 cobranças de
  $300 e 2 barracas. O app agora não cobra outra barraca a menos de 40 m de uma montada há menos de 2 min e avisa
  em texto que ela aparece em até 1 min e meio.

## Altura do teleporte pelo terreno medido (08/12 07h15)

Usuário: "calcule os teleportes pelo terreno e não pela barraca, porque ela pode bugar de novo; veja antes o ponto para
onde vou, para medir o terreno antes de chegar."
- De longe não dá para medir na hora (o terreno não carregou; o traço sai metros errado). Mas o app já tem o terreno
  medido de perto: `relevo_<reserva>.json` (grade de 10 m que o mod mede por onde o caçador anda e planeja; 733 mil
  pontos no Colorado, ~64% da reserva).
- O relevo é bom: contra a chegada de 11 barracas (caçador de pé) a diferença foi de −38 a +5 cm; contra ~1.000
  bichos marcados (veado, bisão, lobo, uapiti), desvio de 11 a 15 cm em chão plano. O caçador de pé fica ~88 cm acima
  do chão (`ALTURA_CACADOR`).
- O relevo é a altura do TERRENO: pedra grande e estrutura ficam acima dele (5% dos carneiros marcados estavam
  dezenas de metros acima). Por isso a regra só SOBE a altura, nunca desce.
- `Companion.chao_medido(x, y)` (interpola os 4 pontos em volta; None se algum não foi medido) e
  `altura_segura(x, y, z)`: z guardado, mas nunca abaixo de chão + 88 cm + 15% do desnível do quadrado (até 1 m).
  `enviar_comando` passa todo "teleport x y z" por aí; `barracas_jogo.txt` (viagem do mapa do jogo) também.
- Os dois teleportes de hoje que desmaiaram (06h37 e 06h43, altura 6501 de um ponto do mapa usada 20 m ao lado
  dele) estavam 10,7 m e 4,9 m ABAIXO do terreno medido: o caçador nascia dentro da terra. A regra nova teria
  mandado 7568 e 6994.
- Ao montar uma barraca o app pede o relevo dos 60 m em volta (com o caçador lá, o terreno está carregado).
- Barracas numeradas pelo menor número livre (1 a 15); as que tinham passado de 15 ganham os números vagos.

## Teleporte para dentro da água (07/12 23h50, visto no jogo)

- Server_SafeFastTravel com o destino dentro de lago/rio: o jogo aceita, e segundos depois devolve o caçador para perto
  de onde ele estava antes da viagem (voltou a ~11 m do ponto de partida, 900 m atrás). O mod registra "teleporte
  para …" normalmente; o app via "você saiu de perto da etapa" e a viagem em etapas parava.
- A viagem em etapas ia em linha reta, salto de 300 m: 2 dos 21 saltos até a Barraca 1 caíam no lago (máscara
  agua2k). Correção: rotas.rota_saltos (A* em grade de 60 m, só pontos secos com folga de ~18 m, salto ≤ 300 m; o salto
  pode passar por cima da água, só não pode parar nela) e companion._proximo_salto. Destino na água: seco mais perto.
- Vau/ponte marcados como passagem NÃO contam como seco para teleporte.
- 08/12 00h05: há pontos SECOS que o jogo recusa: o mod mede o chão ("chão medido de perto"), chama
  Server_SafeFastTravel e o caçador não sai do lugar. Em -318000, 48000 (Colorado) foram 2 pedidos, e a 18 m dali
  (-317180, 46361) mais 4, todos sem efeito; a 118 m antes (-312708, 37416) funcionou. Máscaras de água, relevo e mata
  não mostram nada de especial ali (causa não descoberta; palpite: rocha/malha por cima do terreno). Correção no app:
  8 s sem chegar = ponto recusado; a rota é refeita de onde você está, sem passar a menos de 100 m dele
  (rota_saltos(evitar=…)); até 6 recusas seguidas ou 12 na viagem.

## Idade real dos bichos no save (08/12, lido por fora do jogo nas cópias do save)

- O registro do animal no EcoSimData (tipo 0x43, 55 bytes úteis) guarda a idade só em "anos inteiros × 365" (bytes
  9–12); ela ganha +365 de uma vez para TODOS os bichos na virada de ano. Um ano dos bichos = 3 dias do jogo
  (18 h reais de jogo): eles envelhecem ~122 dias por dia do jogo, ~5 dias por hora do jogo.
- Cabeçalho do bloco (começa com 40 0A 44 00): byte 12 nº de animais; byte 24 contador; depois datas do jogo em
  milissegundos (época Unix): byte 28 início do ano dos bichos, 36 fim do ano (= início + 3 dias), 44 e 52 o dia
  atual à meia-noite, **60 o agora do jogo (data e hora cheia)**.
- **Idade real = idade salva + 365 × (agora − início) / (fim − início).** Conferido: save de 06/12 23h59 (agora
  31/10 10:00, início 30/10) dá +172; 0,7 h de jogo depois o binóculo mostrou +186 (172 + 14); 24 marcações em 2 h:
  diferença de 1 a 2 dias (o "agora" do save vem em hora cheia). É a idade que o binóculo e a ficha do abate mostram.
- Antes o app usava a idade salva: no fim do ano dos bichos todo mundo aparecia até 364 dias mais novo, e a classe
  de idade saía errada (em 08/12: 15 de 73 lobos, 23 de 113 uapitis, 29 de 95 carneiros numa classe abaixo).
- Classes de idade (abates do usuário, idade real em anos): veado-de-cauda-branca troca aos 1, 2, 3, 4 e 5 anos;
  bisão 9 e 12 anos nas duas últimas. A troca cai em virada de ano (populacao.classe_idx usa isso entre duas classes
  já medidas).
- **Idade máxima (morte de velho):** float no byte 13 = idade em dias em que o bicho morre de velho (veado
  2000–2240). Conferido entre os saves de 06/12 e 08/12 (527 dias de vida depois): dos 192 bichos que sumiram sem
  abate, quase todos tinham menos de 527 dias restantes; dos 509 que ficaram, só 13 tinham menos (o menor, 507).
  Guardado no censo como `vida_max` (ainda sem uso na tela). Coelho, lebre e aves passam da idade máxima (o jogo
  cria e apaga esses perto do caçador).
- Outros campos do registro:
  bytes 39 e 43 = dois floats 0–1 (necessidades, não conferido); byte 47 = inteiro que oscila ±3 entre saves.
- Peso: não está no save. Pelos abates, o peso depende da classe e da genética atual (veado macho jovem 46–49 kg,
  fêmea jovem 32 kg; macho adulto jovem 75–85 kg; veterano 111–140 kg).
- AnimalsCosmeticsSaveSlotChunk.AnimalAgeDays é a idade de quando o bicho foi desenhado pela última vez: não serve
  como idade atual.

## Peso, classe e idade de TODO bicho carregado perto, sem binóculo (08/12, sonda dev\sonda_cosmeticos1.lua, jogo normal)

- Cada ator de bicho carregado tem um UAnimalCosmeticsComponent (achado no cabeçalho HS3AnimalsRuntime.hpp do
  CXXHeaderDump): ReplicatedCosmeticInfo = FAnimalCosmeticInfo { AnimalTag, Sex (ETextGender: 0 macho, 1 fêmea),
  LegendaryStatus, AgeGroup (EAgeGroupDetailed 0–5 = classes do app), AgeDays, WeightG, Scale } e GeneticScore.
  Dono do componente = o ator (EcoSimCreatureId). Leitura de campos simples; a mesma que pesoDe e o card já faziam
  só para o bicho marcado.
- Lido no jogo junto à Barraca 19: 15 bichos (9 veados, coelhos, raposa, urso). O macho jovem da zona da espreita
  (id 484261): 58,9 kg, classe 1, 706 dias (o censo corrigido dizia 705). Fêmeas jovens: 32–41 kg.
- O mod passou a mandar isso em animais.json (peso_kg, faixa_idade, idade_dias, sexo, genetica) para cada bicho
  carregado: uma busca FindAllOf("AnimalCosmeticsComponent") a cada 20 s. A espreita usa como dado exato
  (espreita.ao_vivo); o censo do save fica como estimativa para quem está longe.
- O CXXHeaderDump (1275 arquivos .hpp, gerado em 19/11 em Win64\ue4ss\CXXHeaderDump) é o mapa completo das classes do
  jogo: procurar ali ANTES de escrever sonda nova (HS3AnimalsRuntime.hpp, HS3CoreRuntime.hpp, EcoSim.hpp,
  HS3WeaponsRuntime.hpp, HS3VehiclesRuntime.hpp, EnvironmentManagerRuntime.hpp e os *_enums.hpp).

## O save como banco de dados (08/12, sonda por fora do jogo, risco zero)

O save descomprimido tem ~41 MB de propriedades do Unreal. Blocos e o que têm (tamanho em 08/12):
- **AnimalBaggingSaveData.PastBagsPerLevel (9,4 MB): todos os abates recolhidos da carreira** (404 do usuário), cada
  um com AnimalId, reserva (Area), Zone/Region, ScoreInfo (GeneticScore, MaxGeneticPotential, AnimalScoreSummary e
  HuntScoreSummary: entradas {Tag, ScoreModifier, ScoreMax}, ex. Animals.Scoring.Animal.Weight,
  Animals.Scoring.Hunt.Age/License/Movement/Caliber; Credits, XP), AnimalCosmeticInfo (AnimalTag, Sex =
  ETextGender::Masculine/Feminine, AgeGroup = EAgeGroupDetailed::Yearling/EarlyAdulthood/MiddleAdulthood/
  LateAdulthood/Elderly = classes 1 a 5 do app, AgeDays, WeightG, Scale), TimeOfDeath, TimeOfClaim e a lista de tiros
  (arma, munição, órgãos, energia, distância dentro do corpo, vento). O app lê espécie, sexo, classe, dias, peso,
  genética e potencial (populacao.abates_do_save → ABATES_SAVE) para a régua de idade e para o peso por classe.
- **CreatureShotSaveChunk (388 KB): tiros em bichos ainda não recolhidos** (feridos): por CreatureId, cada tiro com
  órgãos atingidos (DamagePerOrganLocation: PermanentDamage, CavityDamage, BloodDamage, bInstantDeath), energia,
  postura do caçador, vento. O app lê (populacao.feridos_do_save → FERIDOS_SAVE) e o mod manda o mesmo número ao
  vivo (mortos.lua, campo `sangue`); os dois batem (sonda dev\sonda_sangue1.lua).
- AnimalCosmeticSaveData (22,6 MB): aparência de cada bicho já desenhado (27 mil): chifre, pelagem rara, escala.
- NavigationSaveData (8,7 MB): descobertas e ícones do mapa. TaxidermyStandsSaveChunk: troféus nos suportes.
  HS3AnimalBaggedEventData / AnimalTracks / PlayerMovement: contadores da carreira (o mod já lê pelo jogo).
  TimeSaveData: data, hora solar. ForecastSaveData: previsão. CompanionSaveData: cães (XP 0).
  VehiclePerMapSaveData: só o modelo do carro e o rádio (sem posição). HS3StoreSaveGame, HS3InventorySaveGame,
  HS3WeaponSaveSlotChunk, LicensesSaveSlotChunk, HS3ReputationSaveSlotChunk, AchievementsSaveChunk.
- O jogo grava o save sozinho a cada 5 minutos durante a caçada: o que sai dali tem no máximo 5 min de atraso.

## Sangramento: o ferido morre ou não morre (08/12, medido nos 404 abates do save)

S = soma do `BloodDamage` (byte) de todos os órgãos de todos os tiros no bicho.
- **S ≥ 250 ou `bInstantDeath`**: cai em até ~16 s do jogo (4 s reais).
- **100 ≤ S < 250**: sangra até morrer em ≈ (262 − S) s do jogo; no relógio real é isso ÷ 4 (no máximo ~40 s).
- **S < 100: não morre do ferimento.** O menor S que matou foi 107; o maior entre os 9 feridos vivos era 73.
- Constantes no app: `populacao.SANGUE_MORRE = 100`, `SANGUE_CAI = 250`, `segundos_ate_morrer()`. O texto que o
  usuário vê sai de `Companion.prognostico_ferido()` ("Não morre deste ferimento: sangramento em N% do que mata").
- Lido dentro do jogo (Lua) dá o mesmo valor do save: 40 no carneiro 1205595, 73 no urso-negro 173780.

## Nota da caçada, item por item (08/12, medido nos 404 abates do save)

`HuntScoreSummary` do abate: entradas {Tag `Animals.Scoring.Hunt.X`, ScoreModifier, ScoreMax}. Máximo 170:
- Age 25 (classe 2 em diante; filhote/Yearling = 0). License 25. Caliber 20. Movement 10 (só com o bicho parado).
- TimeOfSuffering 30/20/10/5/0: até 16 s / 22–38 s / 44–119 s / 121–154 s / mais (segundos do jogo).
- NeededShots 30/20/10/0: 1 / 2 / 3 / 4 ou mais tiros.
- ShotPlacement 30 coração; 20 pulmão ou artéria; 10 coluna, cérebro, fígado, estômago, tripas; 0 só carne.
- `AnimalScoreSummary`: Weight, Horn.Score, Antler.Score ou Tusk.Score (os pontos do troféu).
- No app: `populacao._pontuacao()`, `Companion.pontuacao_abate()` e `pontuacao_resumo()` (rota `/api/pontuacao`).

## Morte de velho (08/12, save)

O float no byte 13 do registro do bicho (`vida_max`) é a idade, em dias, em que ele morre de velho. Um ano dos bichos
= 3 dias do jogo (≈122 dias de vida por dia do jogo, ≈5 por hora). `censo.vida_restante()` e `censo.velhice()` listam
os machos adultos bons que morrem em até 2 dias do jogo; `censo_app.avisar_velhice()` manda um aviso só de texto por
dia do jogo e por reserva.

Quando o bicho some de verdade (comparando 11 cópias do save, 03/12 a 08/12):
- Ninguém morre de velho antes de passar de `vida_max`; depois de passar, some em lotes. Em cópias com 1 dia do jogo
  ou mais de distância, todos os vencidos da primeira tinham sumido na segunda.
- Na virada do ano dos bichos somem todos os vencidos (08/12 00h48 → 03h21: os 38 vencidos e mais 12 que venceram
  nos últimos 30 dias do ano).
- Dentro do ano também há lotes (07/12 23h55 → 00h48: 16 de 22; 08/12 06h16 → 06h21, logo depois de reabrir o
  jogo: 6 de 7). Quem tinha passado há 5 dias de vida ou menos ficou para o lote seguinte.
- Atraso máximo visto entre vencer e sumir: ~110 dias de vida (uns 22 h do jogo). Por isso o app diz "a qualquer
  momento" para quem já venceu, e não uma hora certa.
- Bichos que o jogo cria no meio do ano (reposição) podem nascer já vencidos pela conta (idade em anos inteiros +
  ponto do ano): em 08/12 00h48 havia 9 novos com 188 a 319 dias além do limite; sumiram na virada.
- O "agora" do cabeçalho do EcoSim anda em horas inteiras (é a hora do último passo da simulação, não o relógio).

## O resto do registro do bicho no save: número da zona e região (08/12 07h40, por fora do jogo, 11 cópias)

Registro 0x43 (55 bytes), além do que já se lia:
- **Inteiro no byte 47 = número da zona em que o jogo pôs o bicho** (−1 = nenhuma; logo depois de carregar o jogo quase
  todos estão em −1 e ganham número em minutos). Numeração do próprio jogo: blocos por espécie e, dentro do bloco,
  ~7 números seguidos por região (1448, 1456, 1463… para as regiões 1, 2, 3…): são as 7 zonas de cada bando. Nenhum
  número é usado por duas espécies; bichos do mesmo bando repetem o número (14 no 1448). Em 2 h do jogo, 189 de 708
  trocaram de número (4429 → 4430: a zona seguinte do mesmo bando). É o "para onde o jogo mandou o bicho", com até
  5 min de atraso (o save).
- O save NÃO traz onde fica cada número (as coordenadas das zonas não estão nele; só os hashes das descobertas). O app
  aprende: a cada save lido com o jogo aberto, bicho com número + posição dele dentro de uma zona da espécie = 1 voto
  (`censo_app.aprender_zonas_save`, `dados["zonas_save"]`). Ainda não é usado para decidir nada: primeiro conferir.
- **Inteiro no byte 29 ("bando" no app) = região**, de 0 a 31, a mesma numeração para todas as espécies: o bando é
  (espécie, região). Os inteiros dos bytes 33 e 51 (−1 ou 0 a ~109) batem com os índices dos registros 0x42 (109).
- Floats dos bytes 39 e 43: NÃO mudam em 2 h do jogo em nenhum bicho: são características fixas do bicho, não fome
  nem sede. **Fome, sede e sono não estão no save** (só na memória do jogo aberto).
- Registros 0x45 (110, 44 bytes): por (região, espécie): 2–3 floats fixos por dias, um multiplicador (1,0; às vezes
  1,1) e duas datas do jogo que só mudam de vez em quando. Parecem parâmetros/pressão de caça da população, não o
  estado de hora em hora. Sem uso por enquanto.

## Leituras novas possíveis (08/12, sondas dev\sonda_leituras1.lua e 2, só leitura, jogo seguiu normal)

- **Vento não tem força no HS3.** EnvironmentManagerComponent só tem direção: WindAngle (atual), DesiredWindAngle
  (para onde está virando), OldWindAngle, bIsWindTransitioning, WindTransitionProgression. `env.WindSpeed` (que o
  main.lua tenta ler) não existe: `vento.forca` no state.json é sempre vazio e o app não usa. Sem temperatura.
  InGameClockSpeed = 4 (1 h do jogo = 15 min reais), CurrentSolarTime = hora do jogo.
- **Caçador:** LyraHealthSet.Health / MaxHealth (100/100): dá para ver dano de queda/desmaio. HS3CharacterAttributeSet:
  Heartbeat, MovementSpeed, SprintSpeed. HS3AttributeSet_Scope: Zoom, ZeroingDistanceValue (zeragem atual, ex. 150).
- **Carro:** FindAllOf("HS3WheeledVehiclePawn") → K2_GetActorLocation() dá a posição do carro na reserva (BP_Ford150_C).
  HS3ChaosVehicleHealthComponent: CurrentVehicleHealth e MaxVehicleHealth vêm 0 (o carro não usa vida).
- **Bicho carregado perto** (AnimalBehaviourComponent): além de bIsAlerted e BehaviourStateValue (já lidos),
  bIsAnxietyIncreasing / bIsAnxietyDecreasing, bIsCurious, bInBurrow, bIsSwimming, bIsDead, DesiredMoveSpeedNorm,
  FirstPathCorner (próxima curva do caminho).
- **Rastro de sangue:** classe HS3AnimalBloodTrail existe (0 instâncias sem bicho ferido por perto): ler com um
  ferido perto para ver se dá a trilha. Pistas de zona: HS3AnimalTracksActor (283 no Colorado, ex. BP_Clue_Nest_a_C) com posição.
- **Pontuação do troféu:** 32 ScoringDefinitionAsset (AnimalTag, AnimalSexTag, MapId); as tabelas ficam em listas
  (não lidas nesta sonda). Classes: AnimalScoringFunctionLibrary, *HeadgearScoringMethod, HuntScoreImplementation_NeededMultipleShots.
- Chamariz/isca: HS3BaseDecoy, HS3DecoyComponent, HS3LureInstance (0 instâncias sem nada posto no mundo).
- Não serve: HS3StatsEntry, LevelingPlayerStateComponent, HS3QuickHuntSaveChunk (0 instâncias); HS3VehicleSaveSlotChunk só tem o rádio.

## Não funcionou

- Comandos de console de desenvolvedor (AddCurrency etc.).
- Atalhos de teclado do UE4SS: instáveis → canal de arquivo cmd.txt.
- Carregar HS3InventoryItemDefinition:ID_* pelo AssetManager (volta vazio).
- Exportar ícones do mapa do jogo (ver crash 9).
- Balística lida do jogo (ver crash 15).
- EcoSim IsLocationInsideAnimalZone(pos, CreatureId, tag): respondeu "sim" para todas as zonas testadas (186/186); não serve para saber a zona de um animal. Zonas de cada animal saem pelo grupo das zonas.
- android-actions/setup-android@v3 falhou no GitHub (sdkmanager); o Ubuntu do GitHub já tem o SDK.
- Arma na mão pela barra do Lyra (LyraQuickBarComponent.ActiveSlotIndex/Slots): fica vazia no HS3 (02/12). Usar HS3InventoryManagerComponent.EquippedInstance.

## Pouso seguro do teleporte (08/12, Scripts\pouso.lua; ainda NÃO testado no jogo)

- Ideia da descrição do mod "Save Location" do Nexus (não vimos o código): esperar o terreno do destino carregar e só
  então pousar o caçador, em vez de acertar a altura antes de chegar.
- Como ficou: `teleportar` (main.lua) manda o `Server_SafeFastTravel` 2,5 m ACIMA da altura esperada do caçador de pé
  (`zAlvo`; chão medido de perto + 88 cm, ou a altura do app). `pouso.lua` (recarregado a cada viagem) vigia a cada 0,1 s:
  quando o caçador aparece a até 30 m do destino, `CharacterMovement:StopMovementImmediately()` +
  `SetMovementMode(0)` (MOVE_None: sem gravidade); depois de 0,8 s mede o chão na posição dele (terreno: traço de cima
  atravessando copa/pedra/estrutura até o Landscape; superfície: primeiro obstáculo abaixo de zAlvo − 88 + 1,5 m, que vale
  se estiver a até 1,5 m da altura esperada = você estava de pé ali); 3 medidas seguidas iguais (±10 cm) =
  terreno carregado → `K2_SetActorLocation(chão + 92 cm, sem varrer, teleporte)` e `SetMovementMode(3)` (caindo, para
  assentar os últimos centímetros). No máximo 12 s parado; viagem que não chega em 25 s desiste.
- Evento `pouso` {motivo, chao, terreno, z_esperado, diferenca_cm, espera_s}: o app guarda os 30 últimos em
  `dados["pousos"]` e avisa quando não for "pousou". Chave "Pouso seguro no teleporte" em Ajustes → `pouso.txt`.
- Só vale para o teleporte do app (comando `teleport`). A viagem pelo mapa do jogo até as barracas continua com a
  chegada exata (`barracas_jogo.txt`).
- O que conferir no jogo: se o modo "nenhum" segura o caçador no ar durante a tela de viagem; se o jogo não devolve o
  modo de andar sozinho; se o pouso em pedra/estrutura respeita a chegada da barraca; o `diferenca_cm` de cada viagem.

## Pausa depois de viagem em dois tempos (09/12, v0.1.392) — DESFEITA na v0.1.422 (queda 0x34 às 21:45; o usuário pediu os 90 s de volta)

- Usuário: "precisa ser 90 s de pausa? não pode ser 20, 30?". Os 90 s (`calmoAte`) protegem o que já fechou o jogo:
  barraca 3D criada com a região carregando, ícones no mapa do jogo e leituras de lista dentro de lista (as quedas 0x34
  de 07/12 e 08/12 foram logo DEPOIS do fim do calmo). Isso continua igual.
- Leituras leves voltam antes depois de um teleporte: `leveAte` = 10 s (cão, chão, estrutura; só campos do próprio
  ator, como a posição do caçador, que nunca parou) e `animaisAte` = 30 s (posição dos animais; o jogo está criando os
  da região nova). Ao abrir o jogo, trocar de mapa e passar o tempo (`calmoTudo`) os três andam juntos.
- Antes: o cão sumia do app por 90 s a cada teleporte (continuava no jogo, ao lado do caçador; conferido pela sonda).
- 10/12 08h11 (usuário: "sei dos riscos… queria os cães chegarem mais rápido no app"): o cão ganhou prazo próprio,
  `caoAte` = 15 s depois de entrar na reserva e depois de cada viagem (o resto segue nos 90 s). A causa da queda 0x34 de
  09/12 era a lista de descobertas do save, que segue só 5 min depois de entrar. Se voltar a cair perto dos 15 s,
  a última linha "lendo:" do output.txt não vai mostrar lista: aí suspeitar da leitura do cão (FindAllOf HS3CompanionPawn).

## Acuar (Baying): distâncias do jogo (10/12 11h17, sonda_acuar, só leitura)
`DA_CompanionSettings` (/HS3Companions/DA_CompanionSettings), valores em cm:
- Percepção do cão (`Follow`): faro 80 m (cone de 30° para cada lado), ouvido 250 m, visão 55 m; tiro ouvido a 200 m.
- `OperationalRange` 80 m; `SearchDistance` 15 m; `BayingChaseDistance` 100 m (acima disso o acuar termina: motivo `AnimalTooFar`).
- `BayingMaxTrackAge` = Animals.Tracks.Age.Aging: só rastro novo ou "envelhecendo" serve; rastro velho não.
- Tempo segurando o animal: 1 cão 5–12 s, matilha cheia 10–20 s. O diário do jogo diz que o acuamento é para animais
  grandes ariscos e predadores, "com uma matilha de três cães".
- Fim do acuar (`ECompanionBayingEndReason`): sem rastro de animal acuável perto, animal longe demais, perdeu o rastro,
  sem energia, sem mais tentativas, animal morreu, errou o tiro, acertou o tiro.
- O raio exato em que o cão procura o rastro (`BTTask_FindNearestTrail.SearchRange` da árvore do acuar) não deu para ler:
  a árvore só carrega quando o acuar começa de verdade (com rastro perto). Só a árvore BT_FollowTrail estava carregada.
- 10/12 11h21 (usuário: "testar aumentar: 300 m pra chamar animal, 200 m pra acuar e trazer"): opção "Cães com alcance
  maior (teste)" nos Ajustes. O app escreve cao_alcance.txt e o mod (aplicarAlcanceCao) põe os números no
  DA_CompanionSettings só na memória: faro, ouvido e visão 300 m; OperationalRange, BayingChaseDistance e
  RetrieveDistanceMax 200 m. Desligar escreve os números de fábrica. O traz também depende da curva
  RetrieveDistanceToCompanionLevelCurve (nível do cão): se o cão novo não for longe, é ela que limita.
- Teste 10/12 11h51 (cães em "fica", caçador longe, "cao Callback" direto no mod): com OperationalRange 200 m os 3 cães
  vieram sozinhos de 184 m (estado 1, ~4,5 m/s); de 255 m não ouviram. Os ~70 m medidos em 02/12 eram esse alcance
  (80 m de fábrica). O app passou a usar 300 m ("trabalho") e manda o comando direto até 290 m.
- 10/12 11h57: com 300 m os 3 cães vieram sozinhos de 255 m (chamados pelo app, direto). 12h07 (usuário: "valores menos
  extrapolados, acuar e trazer a no máximo ~150 m do animal; o comando deve servir pra me escutar e pra alcançar o
  animal"): alcance maior passou a 150 m em comando, faro, visão, acuar e traz (ouvido nos 250 m de fábrica).
- 10/12 12h26 (usuário, jogando): o acuar funciona direto, sem rastro antes, bastando o animal estar dentro do raio do
  cão. Pode ser falha do jogo, mas funciona: o "precisa de rastro fresco" (BayingMaxTrackAge, fim "sem rastro de animal
  acuável") não impede o comando quando o animal já está perto.
- 10/12 12h27, ideia do usuário: o "rastrear" serve para o cão marcar aquele alvo; sem rastrear, o acuar vai direto no
  animal mais perto. Bate com o jogo: BTTask_FindNearestTrail grava o animal do rastro (CreatureIdKey/TrailAnimalKey) na
  memória do cão, e BTService_SetBayingTarget usa esse mesmo CreatureIdKey como alvo do acuar. Ainda não conferido no jogo.
- 12/12 09h04 (sonda_colete1, Texas, Labrador + Coonhound): a roupa de cada cão está em
  HS3CompanionPawn.CompanionData (FCompanionSaveData): Names, RawNames, Cosmetics (TArray<FPrimaryAssetId>) e Experience.
  Ex.: Labrador = HS3ClothingDataAsset:D_DogGoggles_RexSpecs_Coyote, D_DogCollar_a_Orange,
  D_DogVest_Browning_ProtectPro_Yellow, D_DogTracker_a_Orange; Coonhound = colete ..._Orange. A cor é o fim do nome.
  Os dois cães vieram com o nome "Bob" (GetCompanionName e Names). Desde a v0.1.442 o mod manda cao.colete e o mapa
  pinta um ícone por cão nessa cor.
- 12/12 09h31 (usuário: "abati um órix e o jogo acusou sem licença, mas tenho licença"): a pontuação do save deu
  License 0/25 nesse abate, mas a licença estava válida (cópias do save: LicensesSaveSlotChunk > PerLevelHuntingLicenses >
  PurchassedLicensesWithCount, Texas ScimitarOryx ClaimedAmount 0 às 09:29 e 1 às 09:31, máx. 4) e o jogo pagou 303
  créditos. Logo antes (09:30 e 09:31) o usuário mandou "pega" (Baying) por voz. Suspeita: regra do jogo para caça com
  cão acuando (HuntingLicenseControllerComp tem IsAllowedToHuntAnimal; o cão tem bOnlyBayableAnimalSpecies). Ainda não
  confirmado. Outros abates com License 0 no save: lobo (05/12), peru (26/11), veado e alce (23-24/11).
- 12/12 09h40 (sonda_acuar2..5; usuário: "veja quais espécies aceitam o comando Acuar"): DA_CompanionSettings.DogTypeResponses
  = TMap<tipo do cão, TMap<ECompanionAnimalType, FCompanionResponseToAnimal>> (faro 65 m, vista 45 m, perto 30 m; vale a
  reação "perto"). ECompanionAnimalType: 0 ave voando, 1 ave de ninho, 2 bicho de toca, 3 ave que anda, 4 caça grande,
  5 caça grande brava, 6 predador. Reação 8 = ChaseAndBay (persegue e acua), 13 = Defend, 9/10 = aponta, 7 = persegue e late.
  Acua (8): Bayer (Coonhound/Foxhound) tipos 2, 3 e 4; Beagler (Beagle) só 2; BloodHound (Bávaro) 3 e 4; Retriever
  (Labrador) e Pointer (Braco) nenhum. Predador e caça grande brava: 13 (defende) em todos. O tipo de cada espécie não
  está nos dados legíveis: SpeciesDefinitionDataAsset só tem HuntingTypeTag (Animals.HuntType.Big / Predators / Small /
  UplandBirds / Waterfowl); quais caças grandes são "bravas" é decidido no código do jogo. A árvore do acuar não fica
  carregada (BTTask_FindNearestTrail = 0 mesmo logo depois de acuar), então a lista bOnlyBayableAnimalSpecies não foi lida.
  O órix foi acuado pelo Coonhound em 12/12 (caça grande, tipo 4).
- 12/12 13h (cópias do save; usuário: "já temos avisos de quantos animais nasceram?"): o jogo não faz nascer filhote um a
  um. Quando o ano do jogo vira (populacao.ano_do_bloco: ini/fim mudam), tira os velhos (os que somem estão a 70-100% da
  idade máxima da espécie) e põe animais novos com idade em anos cheios (365, 730, 1095 dias; às vezes 4-5 anos), com IDs
  novos e espalhados em vários bandos. Colorado 06->08/12: +275 / -258; 08->10/12: +116 / -123. Texas 08->10/12: +48 / -58.
  Fora disso, só um ou outro animal muda. Desde a v0.1.445 o app avisa (censo.renovacoes, 10+ novos numa leitura) e lista
  em Manejo > censo > "Renovações da população".
- 12/12 mapa leve (mapaleve.js): com o Texas carregado o mapa tinha 1.387 ícones (1.108 zonas, 166 bandos, 104 pontos);
  medido num Chrome de teste com essa quantidade, o trabalho do navegador por zoom caiu de ~400 ms para ~62 ms e as peças
  da página de 4.922 para 17. O estilo de cada ícone é lido da própria página (peça escondida) e copiado para o canvas.
- 10/12 20h35 (usuário, jogando no Texas): o "traz" não funcionou num coelho atropelado (morto na estrada), mas
  funcionou num coelho que ele abateu. O cão só busca o animal que o caçador matou (registrado como abate dele); bicho
  morto por carro não conta. Regra do jogo, não do app. Luneta na tecla H funcionou dentro de estrutura (tocaia).

## Primeira entrada no Texas sem o geo (10/12 19h36)
- Entrou 19:36:09; cães no app 16 s depois; alcance aplicado; passou o tempo às 19:37 (cães somem e voltam em 45 s).
- Leitura pesada (pontos e zonas, com a lista de descobertas) às 19:41:22, 5 min 13 s depois: 189 pontos, 1594 zonas,
  sem queda. O app gravou geo_Texas_a.lua às 19:44. Jogo seguiu aberto depois dos 10 min.
- Achado: enquanto as zonas não gravavam, o laço relia os calibres a cada ~30 s (7 vezes entre 19:39 e 19:41). Agora
  os calibres são lidos uma vez por mapa (calibresFeito).


## Cada tiro de cada abate está no save (13/12, por fora do jogo, save de 12/12 com 429 abates)
- AnimalBaggingSaveData.PastBagsPerLevel (Hub 1, Colorado 295, Texas 133) guarda, por abate recolhido, InfoList: um
  ShotUIInfo por tiro que pegou no bicho. Lido por bridge/save_props.py (leitor genérico das propriedades do UE5.4+:
  nome, tipo com parâmetros, tamanho, flags 0x10 bool / 0x01 índice / 0x02 guid / 0x04 extensões) e tiros_save.py.
- Por tiro: WeaponId, ProjectileId, acessórios, bWasShotFromHuntingStand, PlayerStance (Standing/Crouched/Proned),
  altura sua e do bicho, AnimalState (bits do EAnimalState: 1 Idle, 2 Roaming, 4 Walking, 8 Fleeing, 16 Stalking,
  32 Attacking, 64 Charging, 128 Flying, 256 Eating, 512 Sleeping, 1024 Investigating, 2048 KeptAtBay; os bits altos
  0x2000/0x100000/0x200000/0x400000 não são conhecidos), ProjectileOrigin, WindVelocity (Vector2D em cm/s: 0 a 21 m/s).
  "Roaming" (2) tem velocidade ~0 (média 0,04 m/s em 74 abates) e ganha os 10 pontos de "animal parado": é parado.
- Por impacto (SingleHits; espingarda tem vários): DistanceTraveledCm, AnimalLocation, AnimalVelocity, ComponentToWorld
  (rotação do bicho), PenetrationResolution: ResultType (Resolved = a bala ficou dentro, Unresolved = atravessou),
  órgãos com PermanentDamage/CavityDamage/BloodDamage/bInstantDeath, DistanceTraveledInside, InitialVelocity,
  InitialKineticEnergy (J). Raio da bala no corpo e energia por seção até a saída: só em 24 abates (os empalhados).
- Ângulo do tiro para todos: caminho da bala (AnimalLocation - ProjectileOrigin) contra a frente do bicho (eixo +Y do
  corpo girado pela rotação). Bate com o raio da bala nos 23 que têm (0-2°, alguns até 20°).
- AnimalCosmeticInfo do abate: HeadgearMeshL/R (".../Adult/4P/SM_WhiteTailedDeer_4P_c" = 4 pontas daquele lado,
  modelo c; chifres "..._L8_e" = tamanho 8), Scale e MaterialParameters "BC Saturation"/"BC Contrast" (tom do pelo).
- Condição física NÃO existe à parte: dentro da mesma classe de idade, peso e Scale seguem a genética (correlação
  0,98-1,0; dois veados machos adultos com genética 0,34 pesaram 83,4 e 83,8 kg). O tom do pelo é sorteado (não segue
  genética nem idade). Bichos vivos: AnimalsCosmeticsSaveSlotChunk tem Scale em todos e BC Saturation em ~2/3
  (Colorado 16.357 de 26.267, Texas 4.678 de 5.922), lido por populacao._cosmeticos ("pelo").
- Balas gastas: o jogo só guarda tiro que pega. O app conta pela munição da mochila (equipamento.json: Amount +
  Chamber + Spare por arma; cai = tiro; recarregar não muda; comprar aumenta).
  28/12 16h55 (Wildcat .22 do dono): com a reserva em ZERO o jogo tira a etiqueta `...Ammo.Spare` da lista; sobram Size, Amount e
  Chamber. O municao.lua procurava a etiqueta e respondia "reserva já cheia"; o aviso de munição baixa e a conta de tiros também
  pulavam a arma. Agora arma com etiqueta de munição e sem Spare = reserva 0. AddStatTagStack com a etiqueta ausente: falta
  conferir no jogo (o mod relê a lista depois de somar e só diz OK se as balas entraram).
- Líder do bando: não está no save nem nos cabeçalhos (HS3AnimalsRuntime não tem leader); só na tabela de bichos
  locais da memória. 13/12 11h30 (viagem rápida ao acampamento perto de um bando de veado-mula no Texas, pedidos
  lider2–lider6, só leitura): registros de 100 bytes: +0 id (-1 = vaga), +4 estado (bits do EAnimalState), +8 id do
  líder (o próprio id = líder; -1 = sozinho), +12/+16 posição (f32, m), +20/+24 destino, +48 número do grupo.
  Conferido: veados 16691/16692/16694 -> 16689 (fêmea adulta, aponta para ela mesma); macho 16693 afastado -> -1;
  javalis 173229 -> 189611 e 288013 -> 49513; cão-da-pradaria 582875 -> 582879. A tabela tem só os bichos
  carregados (~20 ali). App: memoria.TabelaLocal acha o endereço por varredura (id de um bicho perto + posição dele
  12 bytes depois, tolerância 100 m), uma vez por sessão, e relê a cada 5 s; /api/lideres para conferir.
- 13/12 12h (ideias 3, 4 e 6): bridge/recordes_lider.py. Líder abatido: o app guarda quem segue quem (TabelaLocal, a
  cada 10 s, memória de 2 min); no abate de um líder avisa e acompanha os seguidores por 6 h (espalhamento = distância
  mediana ao centro do grupo pela simulação, memoria.posicoes_reserva, a cada 5 min; novo líder quando eles voltam à
  tabela perto do jogador). censo._foto ganhou a idade média (índice 5) a partir de 13/12.

## Conferência geral de 14/12 (jogo 5.7.4.0, app 0.1.451, autoteste 23 grupos ok)
- O jogo fechou em 13/12 14:53 com "Engine exit requested (reason: ConsoleCtrl RequestExit)": alguém fechou a janela
  preta do console. No PC do dono o UE4SS-settings.ini está com ConsoleEnabled = 1 (o kit vai com 0): fechar essa
  janela fecha o jogo na hora (saída limpa, sem relatório de queda).
- animais.json: logo depois de carregar a reserva o mod listou 5 bichos no ponto (0, 0, 0), sem sexo/peso/genética
  (atores que o jogo ainda está criando; somem em ~1 min). O app agora descarta (extras.limpar_animais).
- Com o jogo fechado, animais.json fica com a lista da sessão anterior: o app só usa a lista para alturas, ficha de
  vida e líder quando o "ts" dela tem menos de 30 s. A procura da tabela do líder na memória saía com bichos de ontem,
  não achava e só tentava de novo 10 min depois (agora 2 min nas 3 primeiras falhas).
- hs3companion.log: 7 de cada 10 linhas eram "voz do cão: reconhecedor pronto" (a renovação a cada 20 s responde
  "pronto"); agora só registra quando muda.
- A busca manual "registros" da memória com ids pequenos (16xxx) bate o limite de cópias antes de chegar à tabela:
  usar limite alto ou a procura do app (achar_tabela_local, sem limite).
- Abrir o jogo de longe: a janela da Steam é do steamwebhelper.exe; em segundo plano dá para clicar em BIBLIOTECA,
  no jogo e em JOGAR pelos elementos de acessibilidade. AppId 2482760.

## Caça pequena: aves, coelhos, lebres, cão-da-pradaria (14/12 13h05–13h21, Texas, sondas dev\sonda_pequenos1–5, só leitura)

Pedido do usuário: "Quero ficar nas caças pequenas… Essa é nossa zona cinzenta no jogo ainda." Jogo aberto pela Steam,
viagem do app até a lagoa com cão-da-pradaria (grupos 204 e 234) e coelhos (grupo 272) perto de (-457000, -193000),
10h48 do jogo (hora de comer dos diurnos). Jogo fechado pelo menu, saída limpa ("LogExit: Exiting.").

- **Zonas (classes do jogo):** `BurrowAccessZone` = cada toca (raio 2 m, zona Animals.Zone.Type.Sleeping.Burrow;
  Texas carregado: 167 de cão-da-pradaria, 25 de coelho), `FeedingZone` da espécie (raio 40 m, uma por grupo, junto
  às tocas), `BirdRoamZone` (patos, raio 10 m), `BirdSpawnZone` (codorna-de-montezuma). Um grupo de cão-da-pradaria
  tem ~8–13 tocas em volta da zona de comer. `AnimalBushBase` (moitas com ave dentro): 0 no Texas carregado.
  `ImposterBirdSpawnZone` (com Population) é do tutorial. O `zonas_<mapa>.json` do mod traz 1 ponto por grupo (o
  ícone do mapa), não as tocas.
- **Bicho carregado é bicho completo do EcoSim:** ator AnimalCharacter com EcoSimCreatureId, peso, idade, sexo,
  genética, escala e pelagem (LegendaryStatus) no AnimalCosmeticsComponent, como os grandes. `animais.json` já traz
  esses dados quando eles estão perto (o mod só pula o "comportamento" deles).
- **Raios:** coelho e cão-da-pradaria viram ator a ~300 m (vistos a 87–152 m); patos a até ~750 m. Pato voando
  longe fica "estacionado" a 4,7 km com z = 0 (MovementMode 5, sem dados de cosmético).
- **Perguntas do EcoSim por espécie** (`/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary`, funções puras):
  coelho e cão-da-pradaria: sai da toca com o cão (FlushableFromBurrow) = sim, anda por baixo da terra = sim;
  codorna: sai da moita (FlushableFromBush) = sim; patos: nada disso. **Nenhuma** espécie pequena deixa rastro
  (Trackable = false) nem é acuada pelo cão (Bayable = false).
- **Comportamento:** enum próprio por tipo (E_Rodents_BehaviourState: SitEating, Idling, InBurrow, EnteringBurrow,
  ExitingBurrow, StandHind…; E_Waterfowl_BehaviourState: Eating, Flying, Sleeping, SwimDabbling…). O valor de
  BehaviourStateValue não bate direto com o índice do enum (não decifrado). bInBurrow existe no componente.
  Na hora de comer, os roedores ficam a 2–15 m da toca mais perto.
- **Não estão no save:** o save de 13h12 (patos carregados) não tem nenhum bando (0x42) nem bicho (0x43) de caça
  pequena; também não há nada de tocas, moitas ou população em outro bloco. Às vezes um ou outro entra num save e sai
  no seguinte: isso gera eventos falsos de "novo"/"morte natural" no censo (Colorado: 607 eventos de pomba, coelho,
  lebre e ganso; Texas: 62). A aba Abates × reserva já tira a caça pequena; o resto do censo ainda não.
- **Número muda a cada vez:** saindo para 2,3 km e voltando (2×), todos os coelhos, cães-da-pradaria e patos voltaram
  com número (CreatureId) novo; nenhum número repetiu em 3 leituras (nem nos 327 eventos do censo). Mas **o mesmo bicho
  volta**: 4 pares com sexo igual, idade igual ou um pouco maior, escala e genética quase iguais (pato 41974 → 74738
  idêntico: 1132 d, 0,639 kg, gen 0,284, escala 0,971; coelho 107577 → 58340: 472→474 d, 1,255→1,259 kg). Ou seja,
  o jogo guarda um estoque de indivíduos por grupo (fora do save, na memória) e dá número novo a cada vez que cria o ator.
  "Impressão digital" para reconhecer: espécie + sexo + escala + genética (+ idade que só sobe).
- A cada visita o grupo de cão-da-pradaria mostrou 4–5 bichos fora da toca e o de coelho 4–5.
- Na tabela local da memória (a do líder do bando) os bichos pequenos aparecem; cão-da-pradaria e coelho saem como
  "sozinho" (sem líder). A tabela vai até ~1 km (LocalIngressDistance): falta medir se ela já traz os pequenos antes
  de virarem ator (300 m).
- O jogo tem efeitos de contrato para caça pequena (não usar sem pedir): `HS3ContractEffect_IncreaseBurrowPopulation`
  (Server_SetBurrowPopulationFactor(grupo, fator)) e `HS3ContractEffect_TriggerBushBirdReplenishment`
  (Server_TriggerBushBirdReplenishment(grupo)): existe população por grupo de tocas e reposição de aves nas moitas.
- Abates do usuário (14/12): 79 de caça pequena (coelho 28, peru 28, ganso 9, faisão 4, pato-preto 4,
  cão-da-pradaria 2, chukar 2, marreca 1, pomba 1). Os 28 perus são de 26–27/11, antes do app guardar peso e pontos.

### Caça pequena no app (14/12 14h40–15h00, Texas, jogo aberto)
- **Tocas no mapa:** `Scripts\tocas.lua` lê `FindAllOf("AnimalZoneBase")` (só caça pequena: BurrowAccessZone = toca,
  FeedingZone = comer, BirdRoamZone/BirdSpawnZone = aves) e grava `tocas_<mapa>.json`. As zonas carregam bem mais longe
  que os bichos: da lagoa (-456163, -194816) vieram 226 zonas (156 tocas de cão-da-pradaria, 25 de coelho, 18 áreas de
  comer, 27 de aves), áreas de comer até 1,4 km. O app junta numa cópia por reserva na pasta da carreira.
- **Fila das leituras:** a leitura a cada 60 s no tick 53 nunca rodava: `ticks % 5 == 3` (contratos) e `% 15 == 4`
  pegam a vez da lista (4 s entre leituras). Só os ticks ≡ 2 (mod 5) fora dessas janelas ficam livres: 2, 12, 27, 32,
  42, 57 (17 e 47 = horários, 37 = carreira). Tocas foi para o tick 27.
- **Escala:** `ReplicatedCosmeticInfo.Scale` agora vai no `animais.json` (`escala`), para a impressão digital.
- **Tabela da memória NÃO vê caça pequena antes do jogo criar o bicho:** a tabela local tinha os mesmos 46 bichos que
  o `animais.json` (35 pequenos). Patos até 689 m (eles já viram ator até ~750 m); cão-da-pradaria e coelho só até
  155 m, e nada perto das colônias 187 e 234 a 590 m na hora de comer (12h do jogo). Ou seja, não adianta procurar
  caça pequena pela memória antes dos ~300 m.

### Pelagens raras de cada espécie (14/12 15h30–15h55, lidas pela memória)
- O UE4SS devolve `nil` para `SpeciesDefinitionDataAsset.Male.AgeGroupData` (TMap com chave enum `EAgeGroupCoarse`):
  não dá para ler pelo Lua (sondas pelagens1–2). `GetClassesToSpawnForDefinition` NÃO foi usado (pode carregar classe
  por caminho, o que já fechou o jogo).
- Lido DE FORA pelo app (memoria.pelagens_especie, pedido "pelagens"): Male em +0xC8 e Female em +0x180 da definição;
  AgeGroupData em +0, elementos de 0x20 (faixa u8 em +0, ponteiro para os dados da faixa em +8); nos dados:
  LegendaryBlueprints em +0x30 (elementos de 0x38, índice do nome da etiqueta em +0), MaxScale/MinScale em +0x80/+0x84.
  Etiquetas (ConvertLegendaryTypeToGameplayTag): Animals.Legendary.Type.Albino / Melanistic / Piebald; Event = None.
- Resultado (web/pelagens_jogo.json, 70 espécies): mamíferos grandes e coelho, lebre-de-cauda-preta e cão-da-pradaria
  têm albino, melânico e malhado; aves (peru, faisão, codornas, patos, ganso, pomba, chukar, marreca) só albino e
  melânico; várias espécies do Alasca e da Polônia não têm nenhuma. Igual para machos e fêmeas de todas as idades
  (só o veado do clube, adulto macho, não tem malhado).
- O mod passou a mandar `lendario` (LegendaryStatus) dos bichos perto no `animais.json`.

## Medalhas da tela de abate (14/12 13h54–14h03, sondas dev\sonda_medalhas1–3)

- As medalhas ficam em `/Script/HS3AnimalsRuntime.Default__HS3AnimalScoreSettings` › `MedalRangeInfoList` (12 itens,
  FMedalInfo: Tag, MedalTier, Range, Name, Image, DisabledImage, Color). Tags: `Animals.Scoring.Animal` (troféu,
  `T_UI_Medal_Animal_<Bronze|Silver|Gold|Platinium>`, escudo com cabeça de veado), `Animals.Scoring.Hunt` (nota da
  caçada, `T_UI_Medal_Hunter_*`, escudo com caçador) e `Animals.Scoring.Genetics` (`T_Icon_Medal_*`, engrenagem com
  taça). Faixas iguais nos três: bronze 0–0,5, prata 0,5–0,75, ouro 0,75–0,9, platina 0,9–1 (fração da nota máxima).
  Imagem = Texture2D (desenha); DisabledImage = material `MI_UI_Medal_*_GrayScale` (não desenhar) e vazia na genética.
- Exportadas para `img\medalha_<Animal|Hunt|Genetics>_<tier>.png` (512 px). O exportar.lua (versão 4) refaz isso
  sozinho e grava `medalhas` no jogo_dados.json.
- **13:54:40, o jogo FECHOU com a sonda_medalhas1** (ACCESS_VIOLATION lendo 0x10 em UObjectBase, logo depois de um
  FlushAsyncLoading): o resolver da sonda chamava `GetClass()` no que o `LoadAsset_Blocking` devolveu SEM conferir
  `IsValid()` antes; a DisabledImage da genética é vazia e voltou um objeto nulo. O exportar.lua não tem esse problema
  (confere `valid(o)`). Regra: depois de `LoadAsset_Blocking`, sempre `o ~= nil and o:IsValid()` antes de qualquer método.
  E rodar sonda só 90 s depois do "save carregado" do output.txt, não depois do clique em Continuar.

## Conferência de 14/12 à tarde (jogo 5.7.4.0, app 0.1.461 → 0.1.463, autoteste 24 grupos ok)

- **Viagem com altura conhecida parava dentro da água (corrigido na v0.1.463).** `ir_ate` recua 20 m "para o lado de
  onde você vem"; na beira de lagoa esse recuo caiu dentro d'água (-454047, -196008, lago do Texas). O mod disse
  "pousou (chão -10686)", 3,4 m abaixo da margem (-10344): **o pouso seguro mede o fundo do lago, não a água**. O jogo
  então mandou o caçador para a cabana (5748, -195803), a 4,6 km. A checagem de água (`rotas.seco`) só valia para ponto
  SEM altura; agora `viajar` passa todo ponto por `fora_da_agua` (ponto molhado vira o seco mais perto, até 400 m).
  Provado no jogo às 18:36: o mesmo ponto virou (-456937, -195234) e o caçador ficou na margem.
- **Escala do bicho não traz informação nova:** `escala = 0,90 + 0,25 × genética`, exato nos 39 pequenos lidos. A
  "impressão digital" ficou espécie + sexo + genética (6 casas, `gen6` no `animais.json`) + idade que só sobe.
- **Bicho pequeno quase nunca volta o mesmo.** Com a regra exata, 0 de 39 bichos da lagoa bateram com os 138 guardados
  de sessões anteriores; e, indo 1 km e voltando na MESMA sessão (18:21–18:26), vieram 58 bichos novos, nenhum igual aos
  39 de minutos antes (nem com folga de 0,0006 na genética). Os 4 pares do estudo das 13h foram andando a pé e voltando
  logo. Ou seja: o jogo sorteia os pequenos de novo a cada vez que a zona é povoada; "já visto" só vale enquanto o
  bicho continua carregado por perto. A tolerância antiga (genética ±0,002) juntava bichos diferentes.
- **Zonas de caça pequena:** 2 das 1.658 vieram em (0, 0) (zona ainda sendo criada); o mod pula e o app limpa. Ler
  todas (277 carregadas, 226 de caça pequena) custa 5 ms; `tocas.lua` com a gravação, 8 ms. ZoneId não se repete.
- `cs.lend > 0` em `main.lua` quebraria se o valor não fosse número; agora confere o tipo antes.
- Saída do jogo pelo menu, duas vezes: "LogExit: Exiting." e 38 pastas em `Crashes` (igual a antes).

## Medalha do animal: a fêmea tem tabela própria (14/12 22h30, abate 16720; v0.1.464) — FALTA conferir no jogo

- Relato do usuário: fêmea de veado-mula do deserto, genética 34,7%, potencial 36,7%, 74,4 kg, **69 pts** de troféu
  (só o item `Animals.Scoring.Animal.Weight`). No jogo deu medalha de **prata**; o app dizia "sem medalha".
- Causa: `exportar.lua` só lia `SpeciesDefinitionDataAsset.Male.MedalThresholds` / `Male.MedalMaximumScore` (veado-mula:
  bronze 92, prata 147, ouro 189, platina 207, máximo 228) e o app usava essa tabela para todo bicho. `Male` (+0xC8) e
  `Female` (+0x180) são o mesmo tipo (`FAnimalGenderData`), então a fêmea tem as faixas dela.
- Correção: `exportar.lua` versão 6 grava também `medalhas_femea` e `medalha_max_femea`; o app escolhe a tabela pelo
  sexo (`censo.medalhas_do_sexo`) no abate, na ficha do abate, na "possível taxidermia" e nos troféus vistos, e refaz
  uma vez a medalha das fêmeas já abatidas (`revisar_medalhas_femeas`). Sem a tabela da fêmea vale a do macho.
- **Conferido no jogo às 22h45 (v0.1.464):** `jogo_dados.json` versão 6 veio com `medalhas_femea` em 66 das 70
  espécies; em 24 a tabela muda com o sexo. Veado-mula fêmea: bronze 0, prata 60, ouro 90, platina 108, máximo 121
  (69 pts = prata, igual ao jogo). Outras fêmeas: cauda-branca 0/100/150/180 (200); uapiti 0/145/217/261 (290);
  urso-negro 0/100/150/180 (200); carneiro-selvagem 82/97/104/111 (115); aoudad 66/77/89/92 (96); órix 124/145/157/164
  (169, MAIOR que o macho); nilgai 0/106/159/191 (213); antilocapra 0/100/150/180 (200); porco-feral 0/60/90/108 (120).
  A revisão passou por 68 abates de fêmeas e a medalha mudou em 42. Lendário, promessas e contratos do Earl continuam pela tabela do macho
  (`medalhas_especie`).
- Nos abates, `ScoreMax` dos itens do animal vem 0 (`pontos_max` = 0 em todos); só os itens da caçada trazem o máximo.

## Último local perdido depois de passar o tempo (14/12 22h42; corrigido na v0.1.465)

- Relato: "App atualizado, jogo reaberto e não me levou pro último local." Às 22:39:53 o usuário passou o tempo
  (`dormir` → `SkipSolarTime` + `calmoTudo(+45 s)`) e fechou o jogo uns 30 s depois; ao reabrir nasceu na cabana e o
  app não pediu o teleporte.
- Causa: durante `leveAte` (10 s normal; 45 s depois de passar o tempo; 90 s depois de entrar/viajar) o mod NÃO grava
  `chao` no state.json. Com `chao` ausente, `cuidar_posicao` gravava o último local com `solo: False` por cima do local
  bom, e na volta local com `solo` falso é descartado (regra da v0.1.39, contra local gravado em queda).
- Correção (app): sem a informação do chão, o local confirmado (`solo: True`) fica guardado por até 3 min.

## Mãe, líder do bando e "pai" no save (16/12/2026)

Conferido em 8 cópias do save do usuário (08/12 a 14/12; 1.913 animais). Só leitura, fora do jogo.

- O censo do save só tem caça grande e média. Raposa, urso, puma e lince estão lá sem mãe nem pai (solitários).
- **Registro do animal (0x43), byte 21 = mãe (real):** sempre fêmea, da mesma espécie e bando, 1 ano ou mais mais velha.
- **Byte 25 = líder do bando na hora do nascimento, não o pai.** O jogo não confere o sexo: em órix e nilgó o líder é
  sempre fêmea. Em 59 de 63 ninhadas nascidas entre dois saves o valor é o líder; todos os filhotes da ninhada têm o mesmo.
  O campo não muda depois, nem quando o líder morre.
- **Byte 37 = marca de líder** (1 = líder; um por bando). **Registro do bando (0x42): byte 0 = id do líder** (109 de 109
  no Colorado, 151 de 152 no Texas), byte 4 = índice do bando.
- Não existe outro campo de pai: só os bytes 0, 21 e 25 do animal apontam para outro animal. Os cabeçalhos do jogo
  (EcoSim, HS3AnimalsRuntime) não têm pai, mãe nem cria; o card do binóculo e a tela do abate não têm família.
- O potencial não é herdado de ninguém (correlação ~0 com a mãe e com o líder).
- Os bichos entram no save com idade salva de 182, 365 ou 730 dias (crias, com mãe e líder) ou com idade "quebrada" e sem
  pais (adultos que o jogo cria para repor o bando). Os ids não são reaproveitados.
- **No app** (`marcos.familia`): mãe, avó e bisavó pela linha da mãe; "pai" só quando o líder gravado é macho adulto do
  mesmo bando, 1 ano ou mais mais velho (`marcos._pai_valido`), ou um líder já morto que o app sabe que era macho da espécie.

## Roupa, chamariz e abertura sem mod (17/12 10h00–10h27, Texas, sondas dev\sonda_roupa1–5 e sonda_chamariz1–3)
Feito para o modo história ("A Linhagem"). Roteiro e regras: `bridge/historia*.py`; projeto no claude.ai (`modo-historia-projeto-hs3.md`).

- **Vestir roupa sem guarda-roupa funciona**, dentro da reserva, sem tocar na mochila. Componente
  `HS3CharacterCosmetics_ControllerComponent` do jogador. Ordem certa (é a do `Scripts\roupa.lua`, comando `vestir`):
  1. `RemoveCosmeticPartByTag({ TagName = FName("Cosmetics.Character.Clothing.Top") }, false)` em cada parte que vai trocar;
  2. 2 s depois, `AddCosmeticPart(id, true)` (carga no tempo do jogo);
  3. 5 s depois, conferir `AppliedCosmeticParts` e gravar com `SaveCosmetics(true)`.
- **Não usar só `AddCosmeticPart(id, false)`:** os dados e o save mudam, mas o desenho do personagem continua o antigo e
  a conta de percepção sai errada (0,35/0,37/0,43 no lugar de 0,55/0,70/0,77).
- Feito do jeito certo, visual, som e cheiro são a média simples das 6 peças do catálogo.
- Só testado com camisa e calça que o caçador já tinha. Falta: peça recém-comprada, gorro no lugar de boné, macacão.
- **Chamariz no chão:** `HS3DecoyComponent` → `AnimalTag` (o grupo, ex.: `Animals.Types.Deer`), `DecoyOwner`, lugar por
  `GetOwner():K2_GetActorLocation()`. `CallerImpactRangeMeter` veio 0. É o `Scripts\chamariz.lua` (comando `chamarizes`,
  só leitura, grava `chamarizes.json`).
- **Quais chamadores e chamarizes o jogo lista para cada espécie** (kit da Mochila, 17/12): Boss Buck = veado-de-cauda-branca;
  Walking Tom = peru; Lone Howler = **coiote** (não lobo); Magnum Floater = **pato** (não ganso); chamariz de uapiti = uapiti.
  Raposa não tem chamador. Predador (chamador): coiote, lobo, linces e puma.
- **Chamador na mão** já sai em `arma_mao.json` (`classe` = `B_CallerInstance_Deer_C`).
- Espaço de objeto de índice N é a tecla N+3 (índice 4 = tecla 7). Teclas de item por controle remoto precisam ficar 0,3 s apertadas.
- **O mod pode não carregar:** numa de três aberturas o `ue4ss\UE4SS.log` terminou em
  `Fatal Error: Post-initialization: Was unable to find 'Engine.Default__GameModeBase' ...` e o jogo abriu sem mod nenhum.
  Fechar e abrir resolveu. O app lê o fim desse arquivo (`compat.ue4ss_falhou`) e avisa em até 1 minuto.
- **Devolver o save com o jogo fechado funciona** e a Steam não reclama: os 4 `.sav` voltaram, o jogo foi até o menu e saiu,
  e os arquivos continuaram idênticos byte a byte. É a base do botão Ajustes › História › Voltar para a cópia.

## 17/12/2026 (tarde): teste do modo história dentro do jogo (v0.1.474 → v0.1.475)

Feito no PC do dono, de longe, com o jogo aberto pela Steam. O que foi conferido de verdade:
- Iniciar história: cópia `historia_copia_<data>` na pasta da carreira, com o mesmo sha256 do save em uso.
- `hud.txt` e a caixa de objetivos do jogo com a linha "História: ...", e o avanço 0/2 → 1/2 → missão seguinte.
- Pagamento da missão no jogo: `add_credits 600: OK (110446 -> 111046)` e `add_rep 20: OK (598 -> 618)`.
- `vestir` (roupa.lua) com peças que o caçador tem: `vestir: OK`, ida e volta; `chamarizes` grava `chamarizes.json`.
- Abate de coelho do Colorado com o caçador no Texas não conta para a missão: vai para "Pelo caminho".
- Os abates do teste foram linhas acrescentadas ao `events.jsonl` (campo `teste_claude`), tiradas no fim.

Achados que viraram correção (v0.1.475):
- **Voltar para a cópia** copiava o save com a data antiga (`copy2`). Passou a gravar com a data de agora (`copyfile`),
  como na devolução feita à mão de manhã, que a nuvem da Steam aceitou sem conflito.
- **Voltar para a cópia** devolvia `eventos_offset` antigo: o app leria de novo os abates feitos depois da cópia.
  Agora pula para o fim do `events.jsonl`.
- **Caixa de objetivos do jogo** mostra ~62 letras e corta o começo da linha. A linha da história é cortada no fim (60).
- **Servidor do app**: fila de conexões de fábrica (5) recusava parte dos ícones ao abrir a página (`request_queue_size = 128`).

Para abrir o jogo de longe (somar ao roteiro da manhã):
- **Nunca abrir o `HS3-Win64-Shipping.exe` direto** (nem por `computer_open_application`): ele sobe sem a Steam, com
  outro perfil (nome do PC no canto) e para na licença. Não aceitar; fechar e abrir pela Steam (Biblioteca › JOGAR).
- Com o jogo já aberto, `computer_open_application` em tela cheia abre uma SEGUNDA cópia. Para focar o jogo, clicar nele.
- A janela do Chrome do Playwright na frente bloqueia teclas em tela cheia: fechar o navegador do Playwright antes.
- Fechar o jogo sem Alt+F4: script em `dev\` com `KismetSystemLibrary:QuitGame(pc, pc, 0, false)`, chamado por `script <nome>.lua` no `cmd.txt`.
- Trocar de reserva: Esc › Voltar à sede do clube › andar até o helicóptero (atrás do ponto de chegada) › E (Viajar) › reserva › Exploração livre › Sim.

## Pegadas lidas na hora (19/12)
- O contador de pegadas é o do próprio jogo (HS3AnimalTracksEventDataSaveSlotChunk.AnimalTracksFoundPerMapData, o mesmo do
  diário de campo; o jogo registra pelo UHS3GameEventHandler_FoundAnimalTrack). Em 19/12 7h40–7h48 a missão 1.2 viu 90 → 91 → 101.
- A leitura de cada minuto (carreira.lua, `ticks % 60 == 37`) espera `listasLivres()`: 45 s depois de mexer no mapa do jogo nada
  é lido. Em 19/12 ficou 5 min sem ler (7h43 → 7h48) e a missão parecia parada em 1/5.
- Desde a v0.1.483: com missão de pegadas da história ativa (o app grava `pegadas_missao.txt` = "1"), o main.lua olha a área de
  avisos (B_NotificationZoneSingle_C.SpawnedNotificationWidgets, sem gancho, como o card de rastro) e, a cada aviso de pegada
  novo (B_AnimalTrackNotification_C; chave = nome + CreatureId + TrackType/TrackAge/Heading), lê a carreira 2, 8 e 20 s depois.
  Gancho direto no "achou pegada" ficou de fora de propósito (ganchos já fecharam o jogo). **A conferir no jogo** na missão 3.1.

## Pergunte ao Earl com o Gemini (21/12)
- Chave do usuário no `config.json` (`gemini_chave`, nunca no repositório). REST `generateContent` (earl_ia.py) e sessão ao
  vivo por WebSocket próprio (earl_live.py, só biblioteca padrão), como o app do engenheiro do AMS2.
- REST com a cota grátis: os `flash` deram 503 ("high demand") ou ficaram 60 s mudos; `gemini-flash-lite-latest` respondeu
  em 1 a 8 s com os ~24 mil caracteres de dados. `thinkingLevel: minimal` só nos `lite` (o 3.8-flash recusa com 400).
- Ao vivo (`gemini-3.1-flash-live-preview`, voz Charon, VAD manual com activityStart/activityEnd): o Earl começa a falar em
  ~1 s e a resposta fica pronta em ~3,5 s. O `turnComplete` só chega no fim da fala (10 a 25 s): o turno é fechado 4 s depois
  do `generationComplete`, e um `turnComplete` atrasado não pode fechar a pergunta seguinte.
- Sessão parada é fechada pelo Google a cada ~1,5 min ("1008: Session closed due to client inactivity"); ping de WebSocket não
  conta. Mandar `clientContent` com `turns: []` e `turnComplete: false` a cada 20 s manteve a sessão (0 quedas em 2,5 min).
  Áudio de silêncio também manteve, mas a pergunta seguinte demorou 25 s para fechar: ficou só como opção (`earl_manter`).
- A sessão liga com o jogo aberto (ou por 5 min depois de uma pergunta escrita). `sessionResumption` guarda a conversa nas religadas.
- O sandbox do Claude não alcança `generativelanguage.googleapis.com`: teste de verdade só pelo app no PC do usuário
  (`POST /api/earl`, `POST /api/earl_teste`).
- Tecla do Earl testada de longe trocando para `Y` e segurando com `hold_key` (botão lateral do mouse não dá para apertar de longe).

## Caixa de objetivos: texto em duas linhas no mesmo objetivo (21/12)
- `W_HS3HUDObjectiveStatus_C.ObjectiveTitleRich` (CommonRichTextBlock) aceita `SetAutoWrapText(true)` e `\n` no texto: o
  objetivo cresce para duas linhas, com um losango só e o progresso à direita. Sem `SetJustification(0)` a 2ª linha fica no meio.
- hud.txt ganhou o 5º campo `c` (continua a linha de cima); o hud.lua junta na linha anterior. Mod antigo ignora o campo.
- `hud.lua` (como os outros módulos de `modulo()` no main.lua) é carregado UMA vez por sessão: mudou o script, reabra o jogo.
  Conferido no jogo às 10h41, missão das perdizes-chukar.

## Atualização do jogo de 21/12 13h03 e o Earl ao vivo (teste das 14h35)
- Jogo atualizado (exe de 21/12 14h29). UE4SS e mod carregaram sem erro; autoteste 24/24; o app pediu sozinho a leitura dos
  dados do jogo ("jogo atualizado"): 57 animais, 70 espécies, 14 cães, 348 itens. Caixa de contratos, barracas 3D, teclas,
  mochila, carreira, horários, tocas e zonas (1766) lidos. "Continuar" agora nasce no ponto de viagem rápida mais perto; o
  mod continua levando ao último local (pouso certo).
- Regra no prompt do tipo `Quando chegar "AVISO DO APP PARA FALAR"...` fez o modelo ao vivo, numa pergunta falada sem fala
  clara, DIZER a etiqueta em voz alta e inventar um aviso (urso a 2245 m). Corrigido: etiqueta `[RECADO DO APP]`, regra de
  nunca ler etiqueta nem inventar recado, pedir para repetir quando não ouvir; e trava no app (`fala_proibida`): fala que
  começa por etiqueta é cortada e não é guardada. `POST /api/earl_teste {"aviso": "..."}` faz o Earl dizer um recado de teste.
- O microfone do PC pega falas do ambiente com a tecla apertada (a transcrição trouxe frases que ninguém disse ao Earl).
- Janela de outro programa (não liberado) no meio da tela aparece mascarada nos prints; o clique em "Sim" do sair do jogo
  funcionou mesmo assim. Enter não confirma o sair.

## Gemini: comentário do tiro, narração e pedidos de moradores (21/12, v0.1.521 a 523)

**Earl comenta o tiro (`earl_ia.earl_comentar_tiro`).** Toque curto na tecla do Earl (solta antes de `TOQUE_S` = 0,35 s) ou o botão
em Ajustes. O app manda só os dados do último tiro (abate ou ferido vivo, o mais recente) como pergunta escrita. No ao vivo, o
`activityStart` só é enviado depois de 0,35 s de tecla apertada: assim o toque curto não vira pergunta vazia. Teste no PC: 2 s.

**Voz do cão pelo Gemini** já existia desde a v0.1.517 (`earl_ia.entender_cao`). Conferido em 21/12 com áudio de voz sintética
("Pega! Pega!"): devolveu "pega" em 1,9 s, com 36 frases na lista. Com microfone de verdade ainda não foi usado (0 vezes no registro).

**Narração da história (`bridge/narrador.py`).**
- Modelos de voz (TTS) pela mesma rota `generateContent`: `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts`,
  `gemini-3.1-flash-tts-preview`. No 3.8 cada fala é uma parte com `speech_metadata` (`speaker`, `style`); duas vozes vão em
  `speechConfig.multiSpeakerVoiceConfig.speakerVoiceConfigs` (no máximo 2 por pedido); uma voz só vai em
  `speechConfig.voiceConfig.prebuiltVoiceConfig.voiceName`. A resposta traz o áudio em `inlineData` (PCM 24 kHz, 16 bits, mono).
- Vozes aceitas no teste: Algieba (narrador), Charon (Earl), Orus, Algenib, Puck, Umbriel, Iapetus.
- Tempo medido: 4 a 9 s para 6 a 27 s de áudio.
- **Cota grátis de voz é pequena:** o `gemini-3.8-flash-tts` recusou (429, cota do dia) depois de 7 pedidos; o lite atendeu em
  seguida. Por isso: cada texto é pedido uma vez e guardado (`%LOCALAPPDATA%\HS3Companion\narracao`, até 100 MB), só os dois
  áudios do card do jogo são preparados antes, e o modelo sem cota no dia vai para o fim da fila.
- O card do jogo nunca espera a voz: sem áudio guardado, sai sem voz. Com áudio, o card fica na tela a duração da voz + 3 s
  (mínimo 15 s, máximo 75 s) e a voz sai pelo `earl_live.AltoFalante`.
- A decisão de 17/12 ("fica só texto") era sobre a voz gratuita do aparelho. Em 21/12 o dono escolheu a narração pelo Gemini.
  A voz do aparelho continua fora (teste em `tools/teste_historia.py`).
- Rota de conferência (só no PC): `POST /api/earl_teste {"narrar": {"falas": [[quem, texto]], "ouvir": true}}`.

**Pedidos de moradores (`bridge/avulsas.py`).** O contrato é o do app; o Gemini escreve só quem pediu (lista fixa de moradores por
reserva) e o motivo. Um pedido para até 8 ofertas. O texto é descartado se tiver número, morador de fora da lista ou nome da história.

**21/12 17h11, v0.1.524: a tecla do Earl tem uma função só** (usuário: "O botão do Earl pode ser um só. Assim eu pergunto direto pra
ele o que quero saber"). Saíram o toque curto e o botão "Comentar o último tiro". Os dados completos do último tiro vão no contexto de
toda pergunta (`ultimo_tiro_em_detalhe`). Tecla solta antes de 0,35 s não envia nada (só o bipe grave).

**Teste dentro do jogo (21/12 17h23–17h27, Colorado, jogo aberto pela Steam):**
- Card do fim da missão com voz: registro "cards da história no jogo: descoberta, missao (com voz)". Na 1ª vez o áudio da descoberta
  não estava guardado: o card saiu sem voz e o áudio ficou pronto em 3,8 s (lite); na 2ª vez os dois cards saíram com voz, o primeiro
  por 21 s e o segundo por 30 s. Sem erro no alto-falante.
- Pergunta escrita "Como foi o meu último tiro?" pelo ao vivo: resposta com os dados certos (26 m, pulmão e fígado, 16 s, animal jovem).
- Tecla (trocada para Y no teste e devolvida ao Mouse4): toque de 0,15 s não gerou pergunta; segurar 3 s gerou uma.
- Nos prints, uma janela de outro programa (mascarada) cobria o meio da tela: só a borda de baixo do card foi vista.

**21/12 19h13, v0.1.526: o Earl não sabia do tiro antes de recolher.** O `alvejados.json` é relido até 4 s depois do acerto, mas:
- não tem `ts` por animal; a ordem dos tiros é `hora` (relógio do jogo, 100 ns desde o ano 1), a mesma conta do `tiro_ticks` do abate;
- o Earl só aceitava `vivo: true`. Animal caído e ainda no chão (`vivo: false` ou `morto`) não aparecia em lugar nenhum até recolher;
- os dados do Earl ficavam 20 s guardados. Agora são refeitos quando há acerto novo, quando o animal cai ou é recolhido.
Caso medido: tiro às 19:11:13, queda ~4 s depois (relógio do jogo a 4x), perguntas às 19:11, recolhido às 19:12:16.

**21/12 19h27, v0.1.527: a voz começa junto com o card da história.** Antes o app tocava a voz ao pedir o card, mas o mod só mostra o
card depois de a tela de abate fechar e o jogador andar 1,5 m. Agora o mod grava `cards\historia_na_tela.txt` ("seq<tab>nº") quando o card
entra na tela, o app começa a voz e responde em `cards\historia_tempo.txt` ("seq<tab>nº<tab>segundos"): o card sai 2 s depois da voz.
Com mod antigo (jogo não reaberto) o arquivo não existe e vale o jeito anterior. O tempo do card passou a usar `os.time()`: contar voltas
do laço atrasa quando o jogo está pesado.

**winmm: nunca usar `ctypes.windll.winmm` em mais de um lugar.** Ele é compartilhado; cada `AltoFalante` definia `argtypes` com a sua
própria classe WAVEHDR, e abrir o 2º (narração) quebrava o 1º: "expected LP_WAVEHDR instance instead of pointer to WAVEHDR", com o Earl
mudo até a conexão ao vivo ser refeita (2 respostas em 21/12). Cada um usa agora `ctypes.WinDLL("winmm")`.

**22/12, v0.1.530: ações por voz (`bridge/earl_acoes.py`).** O Gemini só escolhe a função e os nomes que ouviu; o app acha o item, monta o
plano e usa os mesmos comandos dos botões da Mochila. Ao vivo: `tools.functionDeclarations` no setup, `toolCall` chega, o app faz e
devolve `toolResponse`; o Earl só fala depois disso. Sem conexão ao vivo, a ação vem no campo `acao` da resposta em JSON. Compra e taxa
só com um "sim" em outra fala. Depois da troca o app relê a mochila (`_ea_conferir`).

**22/12 9h49, medido com o Gemini de verdade (jogo fechado: o app recusa sem mexer em nada).** A função escolhida foi a certa e uma
pergunta comum não virou ação, mas faltaram dados que foram ditos: "rifle com munição para uapiti" veio sem o animal e com tipo
"Rifle de ferrolho"; "no espaço 4" veio sem o espaço. O app agora completa pela própria fala (`_ea_completar`); não muda o que o Gemini
preencheu e, com dois números ou duas ações na fala, não adivinha o espaço. "Chamariz de pato": o nome da loja não traz o animal, então o
item é procurado entre os que servem para ele.

**22/12 10h14–10h22, v0.1.531: ações por voz testadas dentro do jogo (Colorado), por escrito, com o Gemini ao vivo.** Entraram e foram
relidas na mochila: rifle para uapiti no 1, espingarda para faisão no 1, chamariz de pato no 4, tirar e pôr telêmetro, tirar e pôr
silenciador, pino no uapiti e tirar o pino, mochila da missão, "desfaz". Resposta em 5 a 10 s; a troca entra em 2 a 6 s depois. Pergunta
comum não virou ação. Falha achada: "chumbo para aves cal. 20" pôs o "médio" (corrigido: na munição pedida pelo nome, palavra a mais
perde). Nos primeiros ~40 s da reserva o mod não relê a mochila (pausa de segurança).

**22/12 12h40: menu com 5 abas e Ajustes em abas (só a página do app).** `GRUPOS`, `PARTE_NOME` e `GRUPO_ICONE` em `app.js` dizem o que
cada aba junta; `body[data-aba]` continua com os nomes de antes (armario, loja, historia, contratos, enciclopedia, manejo, pequena,
trofeus, cacadas) e `irPara(aba)` é o único jeito de trocar de tela. O menu tem `button[data-grupo]`; a faixa `.partes` (uma no painel,
outra no quadro do Earl) mostra as partes, e a última usada fica em `localStorage hs3_parte_<grupo>`. Caçadas: `CAC_PARTES` (5 partes; as
juntadas em `#cac-sub`), `cacAba` aceita os nomes antigos. Ajustes: `ajBloco`, `ajCfg` (opção da configuração) e `ajOp`, com a
explicação no "?". Não criar aba nova no menu: entra como parte de uma das cinco. As regras de CSS que apertavam o menu para 10 abas saíram.

**22/12 15h15–15h22: a tela de abate do jogo, testada por dentro, e a ficha do app nela (v0.1.534, `Scripts/painel_abate.lua`).**
- Dá para abrir a tela de abate sem caçar: no casarão, E no pedestal de um troféu e o botão "i". É a mesma janela, `W_BaggingWindow_V2_C`.
- `FindFirstOf("HS3BaggingWindow_Base")` devolve o MODELO da janela (nunca visível). A de verdade sai de `FindAllOf` + `IsVisible()`.
- Coluna da direita (832 de largura): `Border_95` (cabeçalho, 187) + `WidgetReorderer_0` (4) + `AdditionalInfo` (8 linhas em `DetailParent`,
  864) + `BulletStats` (disparo e gráfico). O jogo anima as peças de dentro (`AnimalHeaderAnim`, `ShotStatAnim`); a opacidade vai nas de fora.
- A imagem entra no Overlay das linhas com margem de cima negativa (-185): cobre o cabeçalho e não empurra o gráfico.
- O jogo reaproveita a mesma janela para outro animal: ao mudar nome, peso ou distância, a ficha do app sai.
- Provado com ficha de teste (abrir, folha de pontuação e volta, fechar, outro animal). Falta provar com abate de verdade, vender e empalhar.
- Para testar de novo: `tools/dev-mod/testar_painel_abate.lua` (com `painel_abate.lua` na pasta `dev\` e `cards\painel_abate.txt` de id 999001).

**22/12 16h–16h20: trocar a pintura da F-150 e a estampa das roupas (testado dentro do jogo).**
- O carro é `BP_Ford150_C`: `VehicleBody` slot 0 = lataria (já vem com material dinâmico do jogo), slot 2 = adesivos; `Wheel_*` slot 1 = aro.
  Parâmetro de cor `BC`, o mesmo da barraca. `Scripts/pintura.lua` troca e volta à original (`/HS3Vehicles/Vehicles/FordF150/T_..._BC`).
- Os dois lados do carro, os para-lamas e as metades do teto usam o MESMO pedaço da imagem, espelhado: texto só no capô.
- `ExportRenderTarget` em RGBA8 grava valor linear (sai escuro): converter para sRGB antes de reaproveitar.
- `SceneCapture2D` criado pelo mod funciona: `CaptureSource = 7` (cor pura), projeção reta (`ProjectionType = 1`), só o carro
  (`PrimitiveRenderMode = 2` + `ShowOnlyActorComponents`), `CaptureScene()` e exportar; apagar o ator no fim. Com imagens em código Gray dá o
  mapa exato pintura → carro (`tools/dev-mod/carro_uv.lua`, versão antiga de `tools/pinturas`). `CaptureSource = 0` com alvo RGBA16f exporta EXR com a luz.
- Roupas: peças `SK_Top`, `SK_Bottom`, `SK_FP_Sleeves`... no próprio caçador, slot 0, parâmetro `BC` (material comum: criar o dinâmico).
  Camiseta Verney-Carron: o peito é a metade direita da imagem. Falta ver o que acontece ao trocar de roupa ou recarregar.
- Falta provar: carro chamado de novo pela garagem ou depois de viajar (o módulo repinta quando o carro ou o material muda).

## Contratos: área da ameaça e card de missão cumprida (22/12)

**Área da ameaça (`bridge/ameaca.py`).** Contrato de predador rondando só conta dentro de um círculo de 800 m, escolhido onde há
predador da espécie agora (`simulacao.bichos` + censo). Sem leitura ao vivo, usa uma zona da espécie e troca depois. O que o bicho
correu depois do tiro (`correu_m`, até 400 m) soma ao raio. Aceito e vazio por 10 min: a área muda, com aviso. Predador com o cão
entra. Ficam de fora animal marcado, troféu, desafio de tiro e espreita. Contrato aceito antes disso segue a regra que mostrava.

**Erro achado:** as contas de área usavam a altura com o centro em z = 0, e o chão do Colorado fica a uns -540 m. O círculo de 800 m
encolhia para uns 590 m, o censo de bando (400 m) e a "Limpeza de corredor" (250 m) não contavam nunca. Área em contrato: medir só no
mapa (`missoes._na_area`).

**Card (`bridge/contrato_card.py`).** Mesmo caminho do card da história (`cards\historia_pronto.txt`; o mod não mudou). História e
contratos passam por uma fila só (`cards_meio_por` / `cards_meio_cuidar`): no mesmo abate vai o contrato e depois a história; o
envio seguinte espera o último card sair. Quem agradece: o morador (frase do mesmo pedido ao Gemini, campo `agradecimento`), senão
o agente ou o Earl. A voz é preparada 20 s depois de aceitar, começando pelos modelos leves (`narrador.MODELOS_LEVES`).
Conferência no PC: GET `/api/contrato_card_teste` (`?voz=1` pede o áudio se faltar). Testes: `tools/teste_contratos.py`.
**Conferido em 22/12 (17h):** as 20 vozes de morador geram som com a chave do dono; o `gemini-3.8-flash-lite-tts` recusou depois de
uns 7 pedidos seguidos e voltou a atender menos de um minuto depois. Card visto no meio da tela, no Colorado.

## Revisão de 22/12 (app 0.1.538): o que o uso real mostrou

Feita com o registro do app (4.331 linhas, v0.1.451 → 538), o `output.txt` do mod, os relatos automáticos de 10 dias e os
dados reais (2,09 MB). Medida: 30 min de jogo simulados com os arquivos reais do mod.

- **Gancho do chamado falha nas primeiras tentativas:** logo que o mundo abre, `W_AnimalVocalizationNotification_C:ApplyPayload`
  já existe mas a função ainda não está ligada (`RegisterHook` devolve "Was unable to register a hook ... UFunction::Func: 0x0").
  O laço de 5 s pega na 2ª ou 3ª vez. Não é erro: o mod agora só avisa se falhar 6 vezes seguidas (30 s).
- **`EnvironmentManagerComponent.WindSpeed` não existe:** sempre voltava vazio (`"forca": null` no `state.json`). Leitura retirada;
  do vento o jogo só dá o ângulo (`WindAngle`).
- **Arquivo ainda sendo gravado (Windows):** `cards\sit_pedido.txt` (pelo mod) e o `saveslot_N.sav` (pelo jogo) dão
  `PermissionError` de vez em quando. O app lê de novo na volta seguinte, sem registrar erro.
- **Vigia do mod (`relatos.VigiaJogo`):** só a linha que começa com a data vira relato. As linhas da pilha do erro e a resposta
  boa das sondas (`script x.lua: ok ...`) ficavam contando como erros separados (4 a 5 relatos por falha).
- **Gravação do `dados_hs3.json`:** são 2 MB e a pasta do app fica dentro do OneDrive. O tempo de sessão e a presença nas zonas
  gravavam uma vez por minuto cada (60 gravações em 30 min); agora esperam até 2 min e saem junto da próxima gravação
  (`salvar_depois`, `GRAVAR_DEPOIS_S`), e o app grava antes de sair ou de se atualizar (`gravar_ao_sair`). Ficou em 17.
  O que importa (abate, pagamento, contrato) continua gravando na hora (`salvar_pendente`).
- **Zonas:** `painel.horas_jogo` era refeito 1.766 vezes a cada cálculo das zonas (100–170 ms); com memória por espécie e tipo
  ficou em ~40 ms. `especies.grupo_de` ganhou memória (`lru_cache`). Ciclos acima de 80 ms em 30 min: de 74 para 3.
- **Leitor do save:** `populacao.ler` leva ~0,9 s numa linha separada. Otimizar renderia só ~15%: deixado como está.
- **Estilo da página:** uma linha solta em `tema.css` (desde a troca do menu) fazia o navegador ignorar a regra `.agenda` logo
  abaixo. Para conferir de novo: nenhum seletor pode ter `;` e as chaves têm de fechar em cada arquivo `.css`.
- **Lua do mod sem o jogo:** `pip install lupa` e `load(texto)` em cada arquivo acusa erro de sintaxe e o limite de 200
  variáveis locais do `main.lua` (o luacheck do CI continua sendo a conferência completa).
- **Reconhecimento da caça pequena (regra 2):** em 1.849 bichos guardados nenhum foi reconhecido de novo (`visitas` sempre 1).
  Os 5 pares com a mesma genética, idade e peso estavam a quilômetros um do outro. `pequenos_vistos` ocupa 443 KB. Decisão do dono.
- **Sobras que ficaram de propósito:** `painel.earl_responder`, `painel.ponto_teleporte_tocaia` e `espreita.candidatos_teleporte`
  só são usados por `tools/teste_tocaia.py`; mexem em regras da Espreita e ficam até uma limpeza própria.

## Dois ou três cães em campo: o abate guardava só o primeiro (22/12, 20h21)

`state.json › cao` é só o primeiro cão da lista; todos estão em `caes`. O abate gravava `cao`, e o contrato "Com o cão: urso"
(pede Bayer) não contou com Bob (Labrador) na frente e Snoopy (Coonhound) acuando. Agora o abate leva `caes` (todos) e `cao` = o que
trabalhou por último (`companion.caes_no_abate`, estados de `Progresso.CAO_ACOES`). Quem confere cão usa `missoes.caes_do_abate(ab)`,
nunca `ab["cao"]` direto. Abate sem o cão pedido agora avisa o motivo. `recontar_com_cao` recupera, ao abrir, abate de versão
anterior quando a ficha mostra um cão do tipo certo visto na hora anterior ao tiro. Testes: `tools/teste_contratos.py`.

## Trocar a munição pelo app não tira a bala que já estava na arma (22/12, 20h46)

`UpdateAttachmentForWeapon` muda a munição montada (o `armas.json` confirma), mas o tiro seguinte pode sair com a anterior.
Comparando cada troca pelo app com o abate seguinte da mesma arma (`events.jsonl`, 22/11 a 22/12), aconteceu em 4 trocas, sempre
com a munição de antes: 22/11 10h22 (30-06), 30/11 16h53 (300 WM), 07/12 00h57 (243) e 22/12 20h46 (300 WM, 52 s depois da troca).
**Causa (sondas `sonda_bala1`/`sonda_bala2`, no jogo, 21h02–21h04):** a arma na mão guarda o calibre dela em
`HS3GunInstance.CachedAmmoTag` e só lê a munição nova quando é puxada. Trocar com ela na mão não muda a etiqueta (nem 3 s depois);
`HolsterCurrentEquippedItem` + `EquipItemInSlot` no mesmo espaço muda. Com a arma guardada a troca vale ao puxar (por isso a maioria
das trocas saía certa). `mochila.lua › M.repuxar` faz isso sozinho no fim da série, só quando a arma trocada está na mão.
Conferido pela etiqueta, sem tiro de verdade.
`sonda_bala3` (21h07): com o binóculo na mão e a arma guardada, a troca vale ao puxar; cada puxada cria uma instância nova da arma
(nome do objeto diferente). `mochila.lua` é relida a cada uso: este conserto não precisou reabrir o jogo.
O app guarda a escolha por 30 min (`municao_trocada`/`municao_do_abate`, campo `municao_escolhida`) e a missão da história aceita as duas.

**Área de descanso:** a folga de 250 m até a área de comer/beber existe porque o bicho corre antes de cair. Quando ele cai numa
área de descanso, a folga passa a ser 80 m + o que ele correu de verdade (`correu_m`).

## Câmera de trilha: foto de qualquer lugar da reserva (23/12, sondas camera1–6 e camera_foto1–6, testado no Colorado)

Dá para fotografar bichos **de verdade** da reserva a quilômetros do jogador, com ele parado e sem nada mudar na tela. Receita que funcionou
(terreno a 4,6 km, urso e lobos a ~2,5 km, alces e veados a ~2–3 km):

1. **Terreno longe.** O mapa é World Partition (células de 512 m; 804 HLOD sempre carregados: sem nada, a foto longe sai só com o relevo de longe).
   Um `Pawn` vazio criado pelo mod (`/Script/Engine.Pawn` + `SceneComponent` como raiz, porque ele nasce sem raiz) com
   `AddComponentByClass(WorldPartitionStreamingSourceComponent)` + `EnableStreamingSource()` carrega o lugar em **1,5 a 2,5 s**.
   Aí o `LineTraceSingle` acha o chão. O próprio jogo faz igual (6 `TargetPoint` com esse componente).
2. **Bichos longe.** `HunterInterfaceComponent` (módulo HS3AnimalsRuntime) no mesmo Pawn. Só pôr o componente **não** basta (60 s sem nada): ele se
   registra na simulação quando o Pawn ganha um controlador. `AIController` criado pelo mod + `Possess(pawn)` → em 3 a 5 s o jogo cria os bichos
   em volta (54 a 3,8 km, além dos 42 perto do jogador, que continuam lá). São os mesmos `EcoSimCreatureId` do censo.
3. **Sem assustar.** `SetVisibilityFactor/SetOdorEmissionFactor/SetNoiseEmissionFactor(0)` e
   `EcoSimUtilsFunctionLibrary:ToggleHunterUndetectable(pawn)` ~0,5 s depois do Possess. Na hora `IsPlayerDetectable` ainda diz true; uns
   segundos depois diz false. **Nunca chamar no Pawn do jogador.**
4. **Grama e textura.** Sem pedir, o chão sai borrado e sem grama. `pc:ClientAddTextureStreamingLoc(pos, 25.0, false)` e ~8 s de espera resolvem os dois.
5. **Foto.** `SceneCapture2D`, `CaptureSource = 2`, 12 capturas em voltas seguidas, alvo formato 10 (sai PNG de 16 bits linear, ~5,8 MB: converter
   para sRGB) ou formato 2 (8 bits). `HideComponent` em cada `NiagaraComponent` a menos de 160 m tira os ícones brancos das pistas.
6. **Fim.** `K2_DestroyActor` na câmera, no AIController e no Pawn: os bichos de longe somem e a contagem volta à de antes (42).

- Do pedido à foto: ~15 a 20 s (a maior parte é a espera da grama). Medido com o jogo travado em 30 quadros/s: 30,0 antes; 29,2 a 29,9 com o
  lugar carregado, os bichos vivos e capturando sem parar. Engasgos: ~100 ms ao gravar cada PNG e um de ~0,3 s ao apagar tudo.
  Não foi medido com o limite de quadros solto.
- **O lugar importa:** dentro da mata fechada a foto sai preta/tapada por galho (o traço não bate em folha). Câmera fixa: clareira, beira d'água, trilha.
- **Noite (18h21 no jogo):** a foto comum (`CaptureSource = 2`) sai quase preta, e um `SpotLightComponent` na câmera (5.000 e 50.000) não resolveu.
  Funciona a cor pura: `CaptureSource = 7` não depende da luz. Em preto e branco, com o longe escurecido, fica igual a câmera de trilha
  infravermelha, e sem os ícones das pistas. `CaptureSource = 6` (relevo) ajuda no sombreado.
- Os ícones brancos das pistas às vezes ainda aparecem na foto colorida mesmo escondendo os Niagara de perto (os criados depois?): refazer o esconde a cada foto.
- `dev\\` do jogo ficou com as fotos de teste (`cam_*.png`).
- Não feito: Texas, multijogador, câmera ligada o tempo todo por muitos minutos.
- **Modelo 3D pronto (sonda_camera7, 23/12 11h37):** o jogo traz `/HS3Core/Props/WildlifeCamera/SM_WildlifeCamera` (material `MI_WildlifeCamera`), uma câmera de
  trilha camuflada. Carrega com `LoadAsset`, como a barraca 3D, num `StaticMeshActor`. Mede 33 × 16 × 39 cm (grande: usar escala ~0,5). A frente é **+Y**:
  com o traço batendo no tronco no rumo `r`, o yaw é `graus(r) + 180 - 90`. O tronco responde ao traço como `FoliageInstancedStaticMeshComponent`; traço a
  1,3 m e a 2,6 m do chão separa tronco de moita. O jogo não guarda o objeto: recriar a cada reserva carregada.
- A lista de arquivos do jogo sai do índice dos `pakchunk*-Windows.utoc` (não é criptografado): dá para procurar qualquer modelo `SM_*` pelo nome.
- **Estaca para campo aberto (sondas camera8 e camera9, 23/12 13h34):** as malhas de poste do jogo carregam do mesmo jeito. As que ficaram boas, com a câmera em
  escala 0,5 a 110 cm do chão e o topo a 145 cm: `/HS3Core/Props/Barn/SM_Barn_FencePost_a` (9 × 9 × 175 cm, escala 1) e
  `/HS3Core/Structures/Fence/SM_BarnFence_Pole_a` (21 × 21 × 123, escala 0,5 × 0,5 × 1,45). `SetActorScale3D` aceita escala diferente por eixo.
  A câmera fica no centro da estaca + metade da largura + 2,2 × escala. Sem serventia: `SM_Fence_3_Pole` (metal, fora de centro) e `SM_Signpost_Pole_a`.
- Foto "de dia" durante a noite do jogo: `DirectionalLight` criado pelo mod com 80.000 (a força do sol do jogo), só enquanto fotografa.
- **Posição entre sessões (sondas camera10–12, 23/12 14h):** o ponto da câmera no tronco, guardado de manhã, foi medido de novo depois de fechar e abrir o jogo:
  chão -10238,4 (era -10238) e tronco a 0,1 cm. Árvore e terreno são fixos. Regra da câmera: guardar x, y, z e rumo exatos ao pôr (você está a menos de 3 m)
  e **nunca medir de novo**; só conferir quando a impressão do jogo mudar (patch).

## Barraca 3D fora do chão: medição das 12 do Colorado (23/12 14h10)

- 10 das 12 estão no chão exato (0 cm no centro). As outras duas são as únicas SEM altura em `barraca3d_chao.txt`: **Barraca 10 (eaba49) +82 cm** (flutua) e
  **Barraca 3 (b4248b) -58 cm** (enterrada). Sem altura guardada, a cada entrada vale a medida de longe (terreno grosseiro) até o caçador chegar a 300 m.
  Alturas certas: eaba49 -33208, b4248b -29641. Não se sabe por que elas não foram medidas ao montar.
- Mesmo com o centro certo, em ladeira a tenda (5 × 6,5 m, sempre de pé) fica com um canto no ar e outro enterrado: Barraca 1 de -136 a +138 cm, Barraca 4 de -97 a +93,
  Barraca 8 de -65 a +50. Conserto possível: inclinar a tenda com o terreno.
- Conserto possível para as sem medida: medir de longe com o `WorldPartitionStreamingSourceComponent` (3 s por barraca, terreno de verdade), sem precisar ir até lá.
- Ao medir em cima de um objeto do mod, desligar a colisão dele (`SetCollisionEnabled(0)`): saindo de dentro dele, o traço passa do terreno e devolve nada.

## Câmera de trilha no jogo: o que valeu na construção (23/12, 14h30–15h12, `cameras.lua`, `lugar.lua`, `bridge/cameras.py`)
- **Tecla E num objeto nosso:** `HS3InteractableComponent` com `InteractionOptions.Text/SubText`. Toque dispara só `HS3GameplayAbility_Interact:OnInteractPressed` (ao soltar);
  segurar dispara só `OnHoldInteractTimeReached`. Nunca vêm os dois. `Server_Interact` não passa pelo gancho. O alvo é `InteractionTarget` da habilidade. O texto próprio do
  "segurar" (`HoldInteractionText`) não aparece num objeto nosso: vai no `SubText`.
- **Ícones brancos na foto:** são o `AnimalTrackClueComponent` (malha Plane) em cima da cama e das pegadas, e não só Niagara. `HideComponent` nos dois, a cada captura.
- **Render target formato 3** (RGBA8 sRGB): o PNG já sai pronto, em 8 bits, sem conversão. O formato 10 saía em 16 bits linear.
- **Noite: flash de verdade.** `SpotLightComponent` no ator da captura, `SetIntensityUnits(1)` (candelas). A 2 m: 20 mil = escuro, 200 mil = certo, 2 milhões = estourado. A força é
  ~45.000 × d² (até 5 m) e 30.000 × d² depois. Longe, o facho sobe 13° e fecha (38°), senão o mato da frente estoura. A cor pura (CaptureSource 7) sozinha deixa rosto e bicho lisos;
  ficou só como um fio de detalhe no fundo. Os 50.000 da manhã falharam por falta de força.
- **O caçador sai inteiro na foto** (modelo completo, com as armas nas costas): a foto de teste mostra ele na frente da câmera.
- **Tempos:** foto de teste 4 s; foto a 1,8 km 11 s; sem ninguém no quadro, desiste e só anota a distância.
- **Posição:** ele olha para o tronco (até 3 m) e a câmera fica virada para ele (15h, decisão do dono). O traço precisa bater também a 2,4 m do chão, para mato não valer como tronco.
- **Barraca 3D:** medida de longe, uma a cada ~4 s, com o terreno carregado só ali; tenda inclinada até 14°. Cantos das 12 do Colorado: antes até 138 cm no ar ou enterrados, depois no
  máximo 25 cm (Barraca 1, ladeira acima do limite) e quase todas até 15 cm. Reabrindo o jogo, elas já nascem na altura certa.
- **Distância (15h16, pedido do dono: "meio perto, quase só na frente dela"):** fotos a 6–50 m. Com lente de 70° o veado já é um ponto a 20 m. Ficou lente de 52°, limite de 25 m de dia
  e 20 m de noite, na hora até 12 m; mais longe espera até 12 s ele chegar perto, ou fotografa se ele começar a sair.
- **Não espantar os bichos:** o ponto que acorda o lugar (Pawn com `HunterInterfaceComponent`) colado na câmera era percebido por ~0,6 s. Agora fica 150 m acima; medido segundo a segundo, ninguém
  corre, nem a 1,4 m da câmera. Dois pontos acordando o mesmo lugar ainda podem assustar: por isso uma foto por vez.
- **Flash em duas forças** (a segunda com 1/14): o app usa a fraca onde a forte estourou (galho perto da lente).
- **Terreno que não carrega** (1 em ~12): depois de 9 s o ponto é refeito uma vez.
- **Foto colorida ao meio-dia testada:** carneiros a 9–14 m e veados a 6–10 m, nítidas.
- Não testado: Texas, multijogador, disparo automático pelo app no PC, quadros por segundo sem o limite de 30.
- **28/12 17h06: 4 câmeras, 5 dias do jogo, nenhuma foto.** Só 4 disparos de verdade desde 23/12, todos "quadro". Causas: uma tentativa por passagem (60 s) com posição 40–100 m
  atrasada e limite de 25 m; passar o tempo não mostra bicho andando; ave e pequeno não estão na simulação; relatório do dia escrito antes de a passagem fechar.
  Desde a v0.1.592: até 5 tentativas por passagem (20 s, 1, 2 e 4 min entre elas), espera de 90 s para quem ainda chega; perto do caçador vale o `animais.json` (posição exata, com
  aves e pequenos); depois de passar o tempo, os pontos novos do rastro (comparados com o rastro de antes) dizem quem cruzou a frente, só no relatório. O evento `camera_foto` leva
  `achados` (dos bichos esperados, quantos o jogo criou ao acordar o lugar): é o que falta para entender a falha da Câmera 4 (nenhum dos 4 veados a menos de 60 m).
- **Trazer o jogo para a frente:** abrir "Hs3-win64-shipping" pela lista de programas com o jogo já aberto pode abrir OUTRA cópia dele (23/12, 15h46: duas), e as cópias brigam pelos arquivos do
  mod (barracas piscando). Se outra janela tomar a frente, parar e avisar. A tela inicial do jogo usa o mapa `L_Hub` sem nenhum save carregado.

## Proteção contra anti-trapaça (23/12, `bridge/protecao.py`)

- Hoje: a pasta do jogo não tem EasyAntiCheat nem BattlEye, e a loja da Steam (app 2482760) não lista VAC (categoria 8) nem multijogador (1, 9, 36, 38).
- O app olha a pasta do jogo (4 níveis, sem `Content` e `ue4ss`) e a loja UMA vez, ao abrir, e só (pedido do usuário). Se achar: `dwmapi.dll` vira
  `dwmapi.dll.desligado`, a leitura da memória para (`memoria.bloquear`) e `instalar`/`ligar_mod(True)` são recusados. Não há "ligar mesmo assim".
- Se o anti-trapaça sair, o mod só volta quando o jogador ligar. O estado fica em `config.json` (`protecao`).
- Limites: atualização do jogo com o app já aberto só é vista na próxima abertura do app; checagem feita no servidor não aparece. Alarme falso: corrigir `CONHECIDOS`.
- Todo caminho novo que instale o mod, ligue o UE4SS ou abra o processo do jogo precisa respeitar a proteção (testes: `tools/teste_protecao.py`).
- Conferido sem o jogo (pasta de mentira). No PC faltam a troca do `dwmapi.dll` com o jogo aberto e a consulta à loja pelo Python.

## Quanto o mod gasta da linha do jogo (23/12, medidor `TEMPO` do `main.lua`, `tempos.json`)

- Tudo no mod roda entre dois quadros do jogo. O `main.lua` agora soma o tempo de cada laço e de cada parte do passo de
  1 s, grava `tempos.json` a cada minuto (o app mostra em `/api/lentidao`, campo `mod`) e escreve `lento: <parte> levou N ms`
  no `output.txt` quando uma parte passa de 50 ms (1 aviso por minuto de cada uma).
- Medido no Colorado, 9 min, 12 barracas e 1 câmera: o mod inteiro gastou ~8 ms por segundo; **60% disso era uma coisa só**.
- **Procurar com `StaticFindObject` um objeto que NÃO está carregado custa ~13 ms na reserva** (o UE4SS olha o jogo
  inteiro); achar um que existe custa 0 ms (100 buscas em menos de 1 ms). `barraca3d.lua` procurava o item da loja
  (`DA_DeployableBlind_Store`, só carregado com a loja aberta) a cada 2 s. Agora espera 20 s quando não acha.
  Regra: nunca procurar por nome, de segundo em segundo, algo que pode não existir.
- `FindFirstOf` de classe que não existe (ex.: `BP_Ford150_C` sem o carro por perto) custou no máximo 2 ms.
- `ImportFileAsTexture2D` da lona (1024 px): 10 ms. Era feito a cada barraca criada; agora uma vez por reserva (fica o
  nome da textura; `StaticFindObject` dela acha na hora).
- Criar uma barraca 3D: até 47 ms (12 vezes ao entrar na reserva, uma a cada 2 s).
- Foto de câmera à noite: 4 gravações de PNG, a pior com 92 ms. É uma travadinha por foto.
- Resto, por segundo: `state.json` 1,5 ms; laço de 50 ms do `card.lua` 1,4 ms; animais perto 0,6 ms; `pos.txt` 0,5 ms.
- Lado do app (`/api/lentidao`): ciclo médio de 12 ms. Passa de 0,5 s só quando o jogo grava (censo, a cada 5 min) e 1,6 s
  uma vez ao entrar na reserva (abre o relevo de 13 MB). Não mexi: é o Python lendo arquivo grande.
- Foto noturna: a "cor pura" (`CaptureSource` 7) era tirada 0,4 s depois da foto com flash e quem se mexia saía com um
  vulto ao lado. Agora é tirada no mesmo instante (volta para `CaptureSource` 2 antes da foto de flash fraco).

## Lista de munição na tela do jogo (26/12, `municao_tela.py` + `Scripts/municao_tela.lua`)

- Pedido (07h34): segurar uma tecla por 1 s, a lista aparece e o mouse fica livre para clicar, como na tela de abate.
- O app lê a tecla (padrão T) e o clique pelo Windows, desenha a lista e escreve `cards\munt_cmd.txt`; o mod lê a cada 0,1 s.
- Mouse solto: `WidgetBlueprintLibrary:SetInputMode_UIOnlyEx(pc, nil, 0, true)` + `bShowMouseCursor`. Nesse modo o jogo não
  recebe clique (não atira). Volta com `SetInputMode_GameOnly`. Se abriu janela do jogo por cima (mais `CommonActivatableWidget`
  ativos do que antes), usa `SetInputMode_GameAndUIEx` e deixa o mouse com ela.
- Linha debaixo do mouse: `WidgetLayoutLibrary` (`GetMousePositionOnViewport`, `GetViewportSize` ÷ `GetViewportScale`).
- Troca: o caminho de sempre (`mochila.lua` › `municao` + `repuxar`), sem esperar o laço de 1 s.
- O mouse volta ao jogo sozinho em 20 s sem resposta do app, na tela de abate ou em qualquer erro.
- Testada no jogo em 26/12 (HELIX e BRX 1 Carbon): abre, acende a linha certa, o clique não atira, troca sem mexer no pente,
  fecha com a tecla, com clique fora, com Esc e sozinha; câmera e andar voltam na hora. Falta só um tiro de verdade.
- Variante de arma: `EquippedInstance` da BRX 1 Carbon (`ID_Beretta_BRX1_C`) é `B_GunInstance_Beretta_BRX1_C`, igual à da BRX 1.
  `painel.arma_na_mao` acha a variante na mochila (e pelo espaço, se houver duas); o comando "abrir" leva o nome cru do mod.
- `SaveInventoryData(true)` para o jogo ~0,8 s; com `false` ("não preciso na hora") para 0 ms e o save sai em ~1 s.
- `exportarTeclas`: cada tecla vem embrulhada (`LocalUnrealParam`); sem `k:get()` tudo vira `nil`.
- No menu o `equipamento.json` sai vazio e só é refeito 90 s depois de o mapa carregar (período calmo). O app usa a última leitura
  boa da mesma carreira (`companion.equipamento`).
- Toque mais curto que a volta de 20 ms: `GetAsyncKeyState` também no bit "apertada desde a última consulta".

## Revisão de 26/12: o que foi medido (PC do dono, jogo aberto no Colorado)

- Ciclo do app: 17 ms em média (1 por segundo). Passa de 0,5 s só quando o jogo grava o save (a cada ~5 min), por causa da
  leitura dos bichos na memória. Mod: nenhuma parte passa de 2 ms em média; `SaveInventoryData(false)` acabou com o tranco de 0,8 s.
- `/api/mochila` era o pedido mais pesado da página: 800 KB e 110 ms a cada 8 s, porque cada uma das ~85 armas do jogador levava
  munições e acessórios completos, e a lista de espécies de cada calibre era refeita 426 vezes. Agora a conta é feita uma vez por
  calibre (76 → 13 ms) e a página recebe o completo só das armas da mochila (130 KB).
- Com o mapa escondido, a página não pede `/api/pos` (5 por segundo), zonas com bicho nem bandos; ao voltar ao mapa pede na hora.
- As duas rotinas de rota (a pé pela água e pelo terreno) usam o mesmo A* (`rotas._astar`); 480 rotas comparadas, todas iguais.
- Estilos: 6 regras repetidas e 163 seletores de classes que não existem mais (chat antigo, coleção, rota com paradas) saíram;
  138 telas fotografadas antes e depois, sem diferença.
- `tools/dev-mod/` guarda as sondas antigas (81 arquivos parecidos entre si de propósito: são o histórico dos testes). Não vão no app.

## Painel do app e mini-mapa desenhados dentro do jogo (26/12 15h10, `tela_jogo.py` + `Scripts/painel_tela.lua`)

> **27/12 23h19, decisão do dono: o mapa do app (tecla M), o mini-mapa e as abas Animais, Caçadas e Ajustes saíram do jogo em
> definitivo.** No painel (Y) ficam só Mochila e Missões. O que esta seção e a seguinte contam sobre mapa e mini-mapa é
> histórico: o código foi retirado. Não propor de novo.

Pedido do dono: "Quero que coloque tudo dentro do jogo... sem precisar dar alt Tab ou ficar janela de navegador por cima. Como os
cards e fichas aparecem". A janela do Edge (seção seguinte) fica só de reserva.

- **Como funciona:** um Chrome/Edge sem janela (`--headless=new --guest`, perfil próprio em `%LOCALAPPDATA%\HS3Companion\perfil_tela`) monta
  a mesma página do painel (`/?mochila=1&tela=1`) e a do mini-mapa (`/?mini=1`). O app conversa com ele pelo protocolo de depuração
  (`--remote-debugging-port=0`, porta lida de `DevToolsActivePort`; WebSocket escrito à mão, sem biblioteca): `Page.startScreencast`
  manda um JPEG a cada mudança da página, o app grava em `cards\ptela_N.jpg` e o mod mostra com `ImportFileAsTexture2D` numa
  `UMG.Image` do HUD (o mesmo caminho da lista de munição). Mouse, roda e teclas são lidos pelo Windows só enquanto o painel
  está aberto (ver "Mouse e teclado" abaixo) e repassados com `Input.dispatchMouseEvent` / `dispatchKeyEvent`.
- **Custo medido no jogo (sonda de 26/12 15h12, 4K, escala do HUD 1,000):** carregar uma imagem de 1950x1410 leva 28–36 ms em PNG e
  **9 ms em JPEG**; 1300x940: 13 ms e 4–5 ms; 475x475 (mini-mapa): ~1 ms em JPEG. Por isso tudo vai em JPEG. `ImportFileAsTexture2D`
  aceita JPEG; `KismetSystemLibrary:CollectGarbage()` pode ser chamado pelo mod.
- **A foto do `Page.startScreencast` ignora `deviceScaleFactor`:** sai sempre no tamanho CSS da página. Então a página é que fica do
  tamanho da foto (até 2200 px de largura, `FOTO_MAX`) e aumenta a própria letra (`--nj-z`, como já fazia em 4K). `Page.captureScreenshot`
  de 2400 px levou 0,47 s sem placa de vídeo: lento demais, só o screencast é usado. O freio das fotos é o "recebi"
  (`screencastFrameAck`), mandado no mínimo 0,09 s depois da foto anterior.
- **Memória:** cada foto vira uma textura nova (2200x1591 = 14 MB) e a antiga só sai na limpeza do jogo. O mod pede a limpeza a cada
  25 fotos do painel e ao fechar; o mini-mapa (0,9 MB por foto, no máximo 2 por segundo) fica por conta da limpeza de um em um minuto do jogo.
- **Tamanho da imagem no HUD:** `SetBrushFromTexture(tex, false)` + `SetDesiredSizeOverride`. O script confere com `GetDesiredSize`
  alguns instantes depois e, se o jogo não tiver obedecido, passa a usar `SetBrushFromTexture(tex, true)` + `SetRenderScale`.
- **O jogo aberto tem o script?** O mod regrava `cards\ptela_mod.txt` a cada 10 s. Sem a marca fresca (jogo ainda não reaberto depois
  da atualização) o app usa a janela do Edge e avisa uma vez. Com a marca e sem resposta em 1,8 s (jogo travado um instante), só não abre.
- **Segurança:** recusa com a tela de abate, com janela do jogo aberta (`bShowMouseCursor`) e sem personagem; fecha sozinho sem o
  "vivo" do app por 12 s; o mini-mapa some sem o contador do app por 5 s. Com anti-trapaça no jogo nada disso liga (`painel_no_jogo_ligado`).
- **Visual:** o navegador sem janela tem a memória dele; o app do PC conta ao servidor o visual escolhido (`config.visual_pc`) e a página
  de dentro do jogo acompanha.
- **`zoom` do CSS e o Leaflet:** com `zoom` num elemento de largura `100vw`, o mapa media a largura sem o zoom e o jogador ficava fora do
  meio do mini-mapa. A largura e a altura do `#mapa` passam a ser a da página dividida pelo zoom.
- **O Edge troca de processo ao abrir (v0.1.564, no PC do dono):** o `msedge.exe` lançado saiu em menos de 1 s e deixou outro
  no lugar; o app achou que o navegador tinha fechado e desistiu em silêncio (o outro ficou vivo, com a porta aberta e a página
  `edge://sync-confirmation-dialog/`). Desde a 0.1.565 quem diz que ligou é a porta respondendo, as conversas locais não passam
  por proxy, toda falha vai para o registro e há nova tentativa em 90 s. Ao fechar, o navegador é fechado pela porta (`Browser.close`).
- **Mouse e teclado (0.1.565):** "entrada crua" do Windows (`WM_INPUT` com `RIDEV_INPUTSINK` numa janela só de mensagens), que
  entrega cópias sem ninguém esperar por nós; a posição vem de `GetCursorPos`. Ganchos (`WH_MOUSE_LL`) ficaram só de reserva,
  porque cada evento do mouse esperaria o Python.
- **O jogo recebe o Esc mesmo com `SetInputMode_UIOnlyEx`** e abre o menu de pausa por cima do painel (visto em 26/12 16h22).
  Desde a 0.1.566 um gancho só do teclado segura o Esc enquanto o painel está aberto e o jogo está na frente (devolve 1); as outras
  teclas passam direto. Fechado o painel, o Esc volta a ser do jogo.
- **Lista de escolha (`<select>`):** o navegador sem janela não tem onde desenhar a lista nativa; a página desenha a dela
  (`.nj-lista`). Com `zoom` no `html`, `getBoundingClientRect` vem em pontos da tela e `left/top` de um `position: fixed` são
  lidos em pontos da página: é preciso dividir pelo zoom (sem isso a lista nascia fora da tela).
- **Testado no jogo em 26/12, 16h20–16h32 (v0.1.565 e 0.1.566, 4K, Colorado):** mini-mapa no alto à esquerda com você no meio,
  some com o painel e com o menu de pausa e volta depois; andar com W com ele à vista; Y abre o painel em 0,26–0,34 s (foto da
  página em ~0,2 s, resposta do jogo em ~0,1 s); cliques nas abas Mochila, Missões, Animais, Caçadas e Ajustes; clique num item
  da lista; roda do mouse; M com o painel aberto troca para o mapa (96% da tela), roda aproxima e arrastar move; lista da Viagem
  rápida; lista de escolha dos Ajustes; fechar com Y, com Esc (primeiro a janelinha, depois o painel), com "Voltar ao jogo" e com
  clique fora. `SetDesiredSizeOverride` valeu (o script não precisou esticar). 175 fotos em 110 s de uso; nenhum erro no
  `output.txt` nem no `UE4SS.log`. Às 16h38, com a permissão de atalhos do sistema na ferramenta de teste: M no jogo abre direto o mapa do
  app dentro do jogo, M de novo fecha, "Mapa do jogo" abre o original e o M seguinte fecha só ele (o do app não reabre).
  **Não testado:** viajar pela lista, escrever numa caixa de texto, jogo em tela cheia de verdade.
- **Print com o que o app desenha no jogo:** o F9 esconde o HUD (onde o painel e o mini-mapa moram). `POST /api/print_jogo`
  (só pedido do próprio PC e com o jogo na frente) guarda a tela inteira em `%LOCALAPPDATA%\HS3Companion\prints` (as 12 mais
  novas), fora do álbum e fora do OneDrive.
- **Conferência de 26/12, 16h45 (v0.1.567):**
  - **O Edge entra sozinho na conta da Microsoft do Windows num perfil novo** e começa a sincronizar (favoritos, senhas, foto
    da conta apareceram em `perfil_jogo` em minutos; `--disable-sync` não impede). O navegador sem janela passou a ser o
    **Chrome quando existe** (Edge só se não houver), em **modo visitante** (`--guest`: sem conta, sem histórico, nada no
    disco) e num perfil novo (`perfil_tela`); o `perfil_jogo` é fechado e apagado ao abrir o app.
  - **No visitante o navegador recusa criar página pelo protocolo** (`/json/new` dá 500, `Target.createTarget` não responde) e
    o modo sem janela não aceita dois endereços na linha de comando ("Multiple targets are not supported in headless mode").
    A segunda página (mini-mapa) nasce de dentro da primeira: `window.open(marca, "_blank", "noopener")` com
    `userGesture: true`, achada depois pelo endereço em `Target.getTargets`. Fechar a última página acaba com o visitante: uma fica sempre.
  - Como o visitante esquece tudo, a aba em que o jogador parou fica no `config.json` (`painel_aba`) e vai no `njAcordar`.
  - **O screencast manda a mesma foto sem parar com a página parada** (51 fotos iguais em 10 s na página do mini-mapa). O app
    compara com a anterior e só grava quando muda: o mod deixou de carregar 2 imagens iguais por segundo com você parado.
  - A espera entre fotos era feita na linha que lê o navegador, e as respostas aos outros pedidos ficavam presas atrás dela
    (até 0,5 s na página do mini-mapa). Agora há uma linha só para as fotos.
  - Ao atualizar, o app saía sem fechar o navegador sem janela (o da versão nova reaproveitava o antigo pela porta). Agora fecha.
  - Sem jogo aberto por 3 min (ou com a opção desligada), o navegador sem janela é fechado e volta sozinho com o jogo.
  - **Mod:** se o jogo refaz o HUD (troca de reserva, ida à sede), a imagem do mini-mapa é outra e ele não reaparecia; o script
    agora zera o que sabia ao criar a imagem. Testado no jogo de mentira (`falso_ctl.txt` com `hud_novo`).
  - **`salvar_json` com dois pedidos ao mesmo tempo:** os dois gravavam o mesmo `.tmp` e o segundo `os.replace` dava
    `FileNotFoundError` (visto no registro às 17h02, quando o app do PC mandou o visual e o modo Noite juntos). Agora há uma
    trava para gravar, e a página manda um pedido depois do outro.
  - **Testado no jogo com a 0.1.568 (17h17–17h22):** Chrome 159 sem janela em modo visitante ligou em 1,5–2 s; `perfil_jogo`
    apagado; painel abre em 0,28–0,38 s; reabre na aba em que parou; M troca para o mapa e fecha; 3 min e meio depois de fechar
    o jogo o navegador foi fechado e voltou sozinho ao reabrir; depois de "Voltar ao menu principal" e CONTINUAR na mesma
    sessão do jogo (HUD refeito) o mini-mapa reapareceu.
  - **Uma volta de 962 ms do `painel_tela.lua` (17h31, jogo no menu de pausa, uma vez em ~1h30 de uso):** só esta parte do
    mod passou de 62 ms na sessão; não deu para saber o passo. É a parte que mais abre arquivo recém-gravado (o app regravava
    `ptela_mini.txt` a cada segundo e o mod o abria 10 vezes por segundo). Desde a 0.1.572 o mod abre esse arquivo a cada 0,5 s,
    o app só o regrava a cada 3 s quando nada muda, e cada passo que pode demorar (arquivo, imagem, procura de janelas) escreve
    `painel no jogo: lento em <passo>: N ms` no `output.txt` se passar de 50 ms. Se voltar a acontecer, o registro diz onde.
  - A página montada para o jogo gravava a aba "Mochila" ao nascer, por cima da aba guardada (o painel abria na Mochila
    depois de atualizar o app); e escrevia o tamanho dela no registro como se fosse a janela do app. Corrigidos (0.1.570/571).
  - O aviso de versão nova dizia "não precisa fechar o jogo" quando só o `painel_tela.lua` mudava, mas ele fica na memória
    do jogo (`modulo()`). `tools/novidades_auto.py` agora conta como fixo todo script carregado com `modulo("x.lua")` (0.1.573).
  - **Mochila não era lida ao entrar na reserva:** o app pedia 8 s depois de entrar e o mod descarta `mochila ler` nos
    primeiros ~90 s (`calmoAte`); a aba Mochila dizia "atualizada há 9 min". O app agora pede de novo a cada 20 s até a
    leitura dessa entrada chegar, no máximo 5 min (0.1.574).
  - **Achado e não mexido:** depois de "Voltar ao menu principal" e CONTINUAR sem fechar o jogo, o app NÃO levou de volta ao
    último local (ao abrir o jogo do zero, levou). Falta ver o que o mod informa na tela de título para o app notar a saída.
  - **Tempos do mod no jogo (50 min, `tempos.json`):** "painel e mini-mapa no jogo" 0,14 ms por volta (1,4 ms por segundo, pior
    volta 26 ms ao abrir o painel); laço de 1 s inteiro 5,4 ms em média. **Não mexi:** `exportPois` (parte "pontos, zonas e
    calibres") leva 30 a 48 ms a cada 2 min; é a leitura das descobertas do save, que já fechou o jogo antes (09/12).
- **Testes sem o jogo:** `tools/teste_tela.py` roda o `painel_tela.lua` de verdade num jogo de mentira (`tools/jogo_falso_painel.lua`,
  precisa do programa `lua`) conversando com o `tela_jogo.py` pelos arquivos de `cards`.

## Painel do app por cima do jogo (26/12, `mochila_jogo.py` + `web/no_jogo.js`)

- Abas (26/12 11h26, "use telas que temos com as abas"): as mesmas 5 do app (`GRUPOS` em app.js) numa faixa no alto (`njGrupos`),
  mais os Ajustes (só as abas No jogo, Voz e Earl e Geral); as partes de cada aba ficam onde o app as põe. Link que abriria outra
  janela do navegador (álbum) é barrado no painel.
- Barra de título do Edge: `SetWindowRgn` no retângulo do filho `Chrome_RenderWidgetHostHWND` (a página), com a linha em
  `SetThreadDpiAwarenessContext(-4)`. **Testado no jogo em 26/12: não some com a barra.** No painel saíram o título e os botões,
  mas a faixa escura (~29 px) continua desenhada; na janela do mini-mapa a barra ficou inteira, com o X.
- Mini-mapa (`Mini`, página `/?mini=1`): outra janela do Edge, `WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`
  (os cliques passam para o jogo, nunca pega o teclado), mostrada com `SW_SHOWNOACTIVATE`. Testado no jogo: aparece, o jogo
  continua com o teclado (andar com W) e ela some com o painel aberto. A barra de título fica para cima da borda da tela
  (janela em `y - altura da barra`), por isso o mini-mapa mora sempre no alto. Se o estilo não pegar ou der erro, a janela é
  fechada e o mini-mapa desiste até religar em Ajustes.
- A janela nova do Edge nasce no outro monitor (escala 100%) e muda de tamanho ao ir para o monitor do jogo (150%): o mini-mapa
  saiu pela metade (v0.1.560). A janela e a página são medidas juntas e o tamanho é pedido de novo até a página ficar certa
  (v0.1.561). Ao nascer, ela aparece grande por um instante antes de ser escondida (`--window-size` não é respeitado).
- Janela reaproveitada depois de o app se atualizar continua com a página da versão anterior: ao iniciar, o app fecha as janelas
  que sobraram (painel e mini-mapa) e a próxima abertura carrega a página nova (v0.1.560).
- Testado no jogo em 26/12 (v0.1.563): mini-mapa à direita e à esquerda, médio e grande; some com painel e menu Esc; painel com
  Mochila, Manejo, Diário, Caçadas, Contratos, Ajustes e Viagem rápida (abas trocadas pelo pedido "ir"); "Trazer o carro" recusa
  longe de um ponto de viagem (829 m da torre). Registros sem erro.
- O app pode mandar o painel aberto mostrar uma aba: `POST /api/mochila_jogo {acao: "ir", qual: "manejo"}` (também
  "cacadas/recordes", "ajustes", "viagem"); a página vê em `config.painel_ir` do `/api/estado`.
- Tecla do mapa (M): `RegisterHotKey` pega a tecla para o app, então o jogo não a recebe. Só fica presa com o jogo na frente, na
  reserva, com o mouse preso (`GetCursorInfo`: com menu ou mapa do jogo aberto o ponteiro aparece e o M é do jogo) e sem tela cheia.
- "Mapa do jogo": esconde a janela, solta a tecla e aperta a tecla do mapa do jogo (`IA_Shortcut_Map` de `teclas_jogo.txt`).
- O mesmo toque é visto pelo app (teclado) e pela página: quem chega em segundo lugar, em até 0,4 s, só recebe a resposta.
- `zoom` no `<html>` com Leaflet: `#mapa` leva o zoom inverso, senão o clique erra o lugar.

- Tecla padrão Y. Uma segunda janela do Edge/Chrome (mesmo perfil da janela do app) abre `/?mochila=1`: a mesma página, com
  `NO_JOGO` ligado e só o grupo Mochila (Mochila, Loja, Caminhonete). O mod não participa; não pede reabrir o jogo.
- A janela é achada pelo título ("Mochila no jogo"), posta sempre por cima (`HWND_TOPMOST`) no meio da janela do jogo
  (70% x 90%) e, ao fechar, só escondida (`SW_HIDE`). Escondida, a página não faz pedidos (`document.hidden` fingido por foco).
- Pegar a frente de um processo de fundo: tecla vazia (`keybd_event(0)`) + `SetForegroundWindow`; se não der, minimizar e restaurar.
- A tecla fecha pelo app e pela página; a página avisa quando você escreve num campo (`POST /api/mochila_jogo`: fechar, escrevendo, parou).
- Tela cheia exclusiva: `SHQueryUserNotificationState` = 3 → avisa e não abre.
- `zoom` no `<html>` pela largura (1300 px = 1): em 4K fica legível. Alturas em `vh` precisam ser divididas por `--nj-z`.
- Testada no PC em 26/12: abre por cima, pega e devolve a frente; munição, acessório, trocar, tirar, montar automática, setups,
  "Setup anterior", recarregar, Loja, Caminhonete e licença funcionam com o jogo aberto.
- Criada em monitor de outra escala, a janela era aumentada 1,5 vez pelo Windows ao mudar de tela: o tamanho é pedido de novo até
  ficar certo em duas conferências. O Edge não avisa `focus` ao reexibir a janela: a página também acorda com mouse, tamanho e
  `hasFocus()`.

## Desinstalador (27/12/2026)
- Ajustes › Ajuda › Desinstalar o app. Regras e listas do que sai em `bridge/desinstalador.py`; testes em `tools/teste_desinstalar.py`.
- Apaga só pelo nome o que o app criou; o que não conhece fica e aparece na tela final. O save do jogo não entra em nenhuma lista.
- UE4SS só sai se não houver outra pasta em `ue4ss\Mods` além de `HS3Discovery` e `shared`.
- Depois de confirmar, `_GRAVANDO` fica preso de propósito: ninguém regrava config.json enquanto o app sai.
- O perfil da janela (`perfil_janela`) só sai depois que a janela fecha: o app espera até 2 min, abre a pasta e termina.
- O `.exe` não se apaga sozinho (o Windows não deixa apagar um programa aberto): a pessoa apaga no fim.
- O pedido de confirmar só vale com `Origin` da própria página, para um site qualquer não conseguir desinstalar.
- Provado no Windows do GitHub com o exe de verdade e um jogo de mentira, com e sem o progresso (execução 52121710476).

## Trazer o carro, F8 (27/12/2026, `Scripts/carro.lua`)

- `HS3PlayerStateComponent_Vehicle` herda de `HS3PlayerStateComponent_SpawnActor`: `SpawnedActors` é a lista dos carros chamados
  na garagem desde que a reserva foi carregada (`MaxAmountOfSpawnedActors` = 1). Ela **começa vazia** a cada entrada na reserva.
  **Correção de 28/12 (medido duas vezes no Colorado):** a cada entrada na reserva o jogo cria sozinho o último carro, sempre
  na **vaga da sede de caça** (-231418, -233396 no Colorado, a ~43 m do ponto "Sede de caça"), e **só quando o jogador chega
  perto da sede**. Longe dela (acampamento a 4,6 km) a lista ficou vazia por 5 min e não existia nenhum `BP_Ford150_C` no mundo;
  viajando para 20 m da sede, o carro estava na lista em menos de 20 s. Ele **não volta para onde foi deixado**: deixado ao lado
  do acampamento, saindo ao menu e voltando, não estava lá (2 min parado a 20 m do lugar) e estava de novo na vaga da sede.
  Depois de criado, `Server_TeleportSpawnedVehicle` traz de qualquer distância (testado a 4,6 km, v0.1.584 e v0.1.585). A distância exata do gatilho
  não foi medida. A primeira leitura de 28/12 ("é questão de tempo, o save ainda carregando") estava **errada**: a linha
  "save carregado" do mod só marca a primeira leitura do slot, e o dono tinha andado até o casarão entre os dois F8.
  `carro.lua`: lista vazia responde `sem_carro` na hora; só com `espera` no comando (o app manda quando a sede está a até
  400 m) aguarda 10 s (evento `procurando`). Em 27/12 a lista ficou vazia a sessão inteira: ele não tinha passado pela sede.
  Conferido no jogo na v0.1.585: longe da sede o card diz "Passe pela sede de caça primeiro" com a distância ("a 4,6 km").
- Onde o jogo põe o caçador ao entrar na reserva (28/12, 5 entradas): no ponto de viagem rápida mais perto de onde ele saiu
  (saindo a 20 m do acampamento, nasceu no ponto do acampamento). É o "voltar ao último local" do app que leva de volta, 20 s
  depois, para o lugar guardado; esse lugar não é regravado nos 45 s depois de uma viagem do app (sair do jogo logo depois de
  viajar faz o app levar de volta ao lugar anterior).
- **Passar pela sede ao entrar** (`carro_pela_sede`, ligado de fábrica, chave no mapa do app; pedido do dono em 28/12): ao entrar
  na reserva o app espera 20 s, viaja para 20 m da sede, pergunta ao mod a cada 2 s se o carro existe (`carro_tem` → evento
  `carro` com `tem`/`nao_tem`, só leitura) por até 30 s e então faz a volta ao último local (ou para onde o jogo pôs o caçador,
  se não havia último local). Não viaja se a reserva não tem sede com altura conhecida ou se o caçador já nasceu a até 80 m dela.
  O último local não é regravado durante a passagem (`pausa_pos_ate`).
- Junto da sede de caça do Colorado não há agente, acampamento, torre nem barraca a 60 m (o mais perto estava a 900 m): o F8 é
  recusado ali pela regra do ponto de viagem. Não faz falta, o carro nasce a 45 m.
- `Server_TeleportSpawnedVehicle` com a lista vazia não faz nada e não dá erro. O mod registrava "carro trazido: OK" quatro vezes
  seguidas sem carro nenhum no jogo. Agora lê a lista antes, confere a posição do carro 1,2 s depois e manda o evento `carro`
  (`veio`, `pedido`, `sem_carro`, `nao_saiu`, `sem_chao`, `erro`, `sem_jogador`); sem carro, um card no jogo explica.
- O último carro usado em cada reserva está em `VehicleSaveData.VehicleSaveData` (mapa: nível → `VehicleId`,
  ex. `HS3VehicleDataAsset:FordF150_DefinitionData`).
- **Não funciona, fecha o jogo:** `Server_SpawnActorFromDataAsset(ficha, transform)` (27/12 23h24; `pcall` em volta não segura).
  Causa, pelo registro da queda: `LowLevelFatalError HS3PlayerStateComp_SpawnActor.h linha 70, "Pure virtual not implemented"`:
  a função existe só como molde na classe-mãe e o componente dos carros não a implementa. Nunca vai funcionar por aí.
- Não testado: `Server_SpawnActor(classe, transform)`, a outra função da classe-mãe. Pode ter o mesmo fim: só testar com o ok do dono.

## Pinturas da F-150 desenhadas em 3D (28/12/2026, `tools/pinturas`)

- Os pacotes do jogo (`Content\Paks`, IoStore versão 8) não têm senha; compressão Oodle, blocos de 64 KB (`pyooz` abre). Sem trazer
  os 13 GB: o índice (`.utoc`) diz o trecho de cada arquivo e o mod copia só esses pedaços (`tools/dev-mod/f150_ler.lua`, leitura).
- `SM_FordF150Raptor_Body`: 137.025 pontos e 133.274 triângulos. Peça 0 = lataria, 4 = vidros, 6 = para-choques e chassi, 7 e 13 = cabine.
  Rodas em `SM_FordF150Raptor_Tire_*` (0 = pneu, 1 = aro). O segundo lado do carro usa a mesma imagem com U + 1.
- **Espelhados** (uma imagem para os dois lados): portas, para-lama da frente, colunas, retrovisor e teto (metade a metade).
  **Imagem própria em cada lado:** capô, laterais da caçamba, tampa e frente. Texto só nestes.
- O azul do material original marca o que é pintura; o canal azul do ARM (metal) também.
- As pinturas antigas usavam um mapa medido em 5 fotos, com até 2 cm de erro nas dobras: daí os serrilhados e traços desencontrados.
- Acabamento com a luz do jogo (28/12, Colorado, 15h40): `Clear Coat Roughness` 0,5 com verniz baixo vira uma névoa cinza e lava as cores.
  `ClearCoat` 0,8 / `Clear Coat Roughness` 0,15 / `Roughness` 0,45 serve para todas, camufladas também.
  Com `Roughness` 0,5 a 0,65 a Preto fosco perdia o desenho na sombra (só aparecia onde batia sol); ficou em 0,3 / 0,25 / 0,45.
- Garagem: escolher o carro no menu já o deixa no mundo; "Recuperar veículo" (E) confirma. Sem confirmar, ele some segundos depois.

## Testes pelo controle remoto do PC (28/12/2026)
- **Nunca** trazer o jogo para a frente com o comando de abrir aplicativo apontado para `HS3-Win64-Shipping.exe`: ele abre **outro** jogo
  (3 extras em 28/12, 9h08 a 9h09, e queda da placa de vídeo às 9h17, "GPU Crash dump Triggered"). Abrir só pela Steam, uma vez.
- Vários jogos abertos escrevem no mesmo `state.json`: o app lê ora um, ora outro.
- Depois de uma queda dessas a Steam pode continuar mostrando "Rodando" sem o jogo responder; só o PARAR da Steam libera o JOGAR.
- O app, ao se atualizar, reabre a janela dele na frente do jogo: instalar a versão **antes** de abrir o jogo para testar.

## Comedouro e atração (29/12/2026, medido no jogo, Colorado) ✅

- `/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary:AttractAnimalToLocation(pos, raio_m, duração_s, chance, tags, sexo, idade mín, máx, pontos mín, máx)`
  **funciona** e não faz som. Chamadores: sexo 2, idades 0 e 0, pontos 0 e 0 (0 = sem limite), 30 s, chance 1,0. Corrige a nota de 05/12
  ("sem função exposta").
- 6 uapitis dormindo a 250 m levantaram na 1ª chamada; 45 s depois a ~200 m; o primeiro parado a 16 m em ~7 min; 3 em volta em ~11 min.
  Vão em trechos, comendo no caminho. O jogo dá a cada um um destino a ~15 m do ponto: nunca chegam a 10 m.
- **`FGameplayTagContainer` NUNCA em tabela Lua** (`{ GameplayTags = { ... } }`): fecha o jogo (17h47, `lua_rawget` em
  `convert_lua_table_to_struct`). No UE4SS, `push_arrayproperty` mede `lua_rawlen(L, 1)` (a tabela de fora, não a lista) e tira o item errado da
  pilha. Vale para qualquer lista dentro de estrutura. Usar o objeto do jogo: `AnimalTags` do CDO do chamador, que é copiado por `CopyCompleteValue`.
- Atraídos, eles gritam o tempo todo (`EAnimalVocalization` 1, corte): 17 em 95 s. `AnimalBehaviourComp.bCanExecuteVocalization = false` cala;
  o jogo religa a cada mudança de estado: de 0,1 em 0,1 s ainda foram 7 em 227 s. A cada quadro (15 ms) e com `Vocalization = 255`: 0 em
  120 s, alternado minuto a minuto com o silêncio antigo. Alarme é 4 e 5 (deixar passar): aparece com caçador e cães a 10 m do ponto.
- 25 min depois da 1ª chamada, 5 uapitis a 5, 8, 13, 13 e 15 m do ponto (o destino de ~15 m não é um limite).
- Teleporte para ladeira forte: o pouso acerta o chão, mas o caçador pode escorregar e desmaiar.
- **Veados também vêm** (19h04, 5 veados-mula a ~85 m): em pé na 1ª chamada, 6 a 16 m do ponto em ~65 s. 36 gritos em 6 min sem o silêncio.
- O silêncio forte não atrapalha a atração: outros 6 veados-mula, de 85 m a ~30 m em 1 min, nenhum grito de chamado (19h16). Depois fugiram
  em bando, com 2 gritos de alarme, a 340 m do caçador (causa não vista). Bicho que acabou de fugir quase não responde à chamada.
- **Comedouro (v0.1.614):** funil = `/Engine/BasicShapes/Cone` com Pitch 180, cano = `Cylinder`, os dois com
  `Kitchenset_a/MI_Kitchenset_Metal_a` por `StaticMeshComponent:SetMaterial(0, mat)`. O jogo não tem funil.
- **Tecla F3 (29/12 20h):** monta 10 m à frente, um toque, como o F5 das câmeras. App e botão do mapa pedem `comedouro_lugar <ref> <x> <y> <z> <giro>`;
  o mod mede o chão (evento `comedouro_lugar`) e só então o app cobra. Antes cobrava primeiro, e numa ladeira o dinheiro se perdia. F4 não: Alt+F4.

### Comedouro de urso e de lobos (29/12 21h-22h, Colorado, de madrugada no jogo) ✅
- `B_UrineSprayInstance_Wolf` tem `AnimalTags` só com `Animals.Types.Wolf.Gray`. `B_CallerInstance_Predator`: lince-pardo, lobo, urso, coiote, lince e puma.
  Nenhum item tem só urso: `StaticConstructObject(classe da isca de lobo, pawn)` e trocar o `TagName` do elemento da lista DA CÓPIA por `FName(...)`
  funciona; o item do jogo fica como era.
- **Item fora da mochila não está na memória.** `LoadAsset` do caminho `....Default__X_C` não carrega nada; `LoadAsset("...X.X_C")` (a classe) carrega, e aí o
  `Default__` aparece. O comedouro até a v0.1.615 só chamava porque o dono tinha os dois chamadores na mochila.
- **Queda às 21h24 (sonda, não o mod):** o item carregado foi guardado numa variável e usado 30 s depois; o jogo já tinha descartado
  (`FindProperty` → `GetInternalIndex`, ACCESS_VIOLATION 0xffff...). Buscar e carregar de novo a cada uso.
- 5 lobos dormindo a ~320 m do ponto: de pé na 1ª chamada, vieram juntos em trechos de ~0,7 m/s com paradas; ~195 m em 5 min, 1 uivo.
- Urso a 218 m do ponto: levantou em ~10 s e veio em trechos, com paradas. O outro, a 644 m (fora dos 400), não se mexeu.
- Peças: tambor `MilitaryProps_a/SM_Barrel_2` com Pitch -90, `Animals/Elk/AdultMale/SM_Elk_AdultMale_Corpse_a` (uapiti já aberto), `Clues/Carcass/SM_Carcass_*`.

### A chamada serve para qualquer espécie (30/12 8h38-9h36, Texas, de manhã no jogo) ✅
- Cópia da isca de lobo com o `TagName` trocado por uma espécie só (como no urso). Todas as testadas vieram, sem queda em ~100 chamadas.
  Raio pedido: 400 m. Aoudads a mais de 800 m não mudaram de rumo.
- Ritmo até o ponto: carneiro ~60 m/min (216 m → 3 m em ~4 min), aoudad ~55 nos primeiros 3 min (114 m → 11 m em 5 min), antilocapra 115 m → 11 m em ~1,5 min,
  nilgai ~30, órix ~30, coiote ~17, porco-feral 7 a 13 (235 m → 15 m em 27 min), queixada ~6, lince-pardo ~5 m/min.
  Chegada vista: carneiro, aoudad, antilocapra, nilgai e porco. Órix, coiote, lince-pardo e queixada: vindo, chegada não vista. Puma e lince: não testados.
- `Animals.Types.Sheep.Bighorn` (sem o `.Texas`) e `Animals.Types.Canine.Coyote` (sem `.Plains`) funcionam: a etiqueta mãe pega as filhas.
- Etiqueta mãe do grupo inteiro também serve (9h53, um ponto só, três chamadas alternadas a cada 90 s): `Animals.Types.Sheep` trouxe carneiros (9 de 9, ~1 min) e
  aoudads (260 → 102-182 m em 11 min, subindo encosta), `Animals.Types.Antelope` trouxe 8 de 8 nilgais (~110 m, em 5 a 9 min) e `Animals.Types.Feline` o lince-pardo
  (259 → 153 m em 11 min). O comedouro usa essas (0.1.618). `Animals.Types.Pronghorn` sozinha: não testada (a testada foi a da antilocapra completa).
- **Duração não muda o ritmo:** 30 s repetidos a cada 30 s = 300 s de uma vez (nilgai e aoudad, bandos diferentes).
- **Presos ao comedouro desmontado (30/12 11h53, coiotes, Texas):** 2 coiotes ficaram 20 min a 4 e 13 m do comedouro desmontado às 11h31, com o novo
  (184 m dali) chamando a cada minuto. Sem chamada nenhuma desde 12h01, largaram às 12h05 (4 a 5 min depois da última). O novo voltou a chamar às 12h13 e em menos de
  1 min os 3 coiotes viraram para ele, de 126 a 390 m. Ou seja: a chamada nova renova o destino antigo. O comedouro espera 6 min (0.1.623).
  Não há função para soltar o bicho. Chamada com idade mínima e máxima (dias): sem sinal claro de que funcione.
- **Quem já foi chamado fica preso ao primeiro ponto:** chamado para outro lugar, não mudou de rumo em ~6,5 min (órix, nilgai, carneiro).
- Todos os scripts de sonda dividem os mesmos globais (`NOME`, `DURA`...): dois rodando juntos se atrapalham.
- Malhas inteiras de animal (`HS3Animals/Animals/<espécie>/<idade>/SM_..._a`) servem de enfeite: `roll = 90` pendura, `pitch = 90` deita.
- Material com imagem nossa (lona da barraca, parâmetro `BC`) também no cubo do motor: bloco de sal. Água da tina: disco fino com `Props/Car/MI_Car_Glass`.

### NUNCA criar item do jogo com o personagem de dono (30/12 11h05, braço gigante) ✅
- Sintoma (dono: "o boneco parece que mudou de escala" ao puxar a arma): da clavícula aos dedos, cada osso com o dobro do anterior (mão 16x, arma presa nela 32x), em 1ª e 3ª pessoa.
  Só com arma de fogo na mão; guardada, chamador, GPS e telêmetro normais. Nada no registro.
- Causa: o comedouro copiava a isca de lobo com `StaticConstructObject(classe, personagem)`. O item criado assim se comporta como equipado e, quando a arma liga a camada
  `ABP_HS3Character_RifleAnimLayers_C`, troca as poses de mão (`LeftHandPoseRelaxed_Override` e as outras) por `MM_UrineBottle_Relaxed_Static`, que somada à pose do rifle dobra a escala.
- Prova no jogo (11h11): sem cópia 1x; cópia no nível do mapa 1x; cópia no personagem 16x; limpa de novo 1x.
- Correção (0.1.620): dono da cópia = `pawn:GetOuter()` (o nível). A chamada funciona igual: 5 puxadas normais com o comedouro chamando e 3 coiotes a caminho.
- Medir escala de osso: `malha:GetSocketTransform(FName("hand_r"), 0).Scale3D`. Propriedades de uma camada de animação: `GetClass():ForEachProperty`, subindo por `GetSuperStruct()`.

### Barraca com acessórios (30/12 12h14, Texas) ✅
- Peças presas num ator nosso: `a:AddComponentByClass(StaticMeshComponent, false, tf, true)`, depois `SetMobility(2)`, `SetStaticMesh` e
  `a:FinishAddComponent(c, false, tf)`. Andam, inclinam e somem junto com o ator. O ator tem escala 0,65: posição e escala da peça divididas por ela.
- Fogo do jogo: `Default__NiagaraFunctionLibrary:SpawnSystemAttached(NS_Campfire, componente, FName("None"), pos, rot, 0, false, true, 0, false)`.
- Luz de lampião no jogo: `PointLight` em candelas (`IntensityUnits` 1), de 3 a 5 perto, 50 a 80 nos postes; raio 300 a 1500.
- `CreateRenderTarget2D`/`SceneCapture2D` de noite saem pretos sem holofote (6.000.000 cd): a foto não tem a exposição automática da tela.

## Chamariz (29/12/2026, 19h00-19h42, Boss Buck, `Animals.Types.Deer`, Colorado) ✅
- **Atrai sozinho, sem chamador e sem grito de chamado.** 4 veados-de-cauda-branca (fêmeas) comendo a ~175 m, caçador a 80 m do chamariz: andaram para
  ele em trechos e ficaram a 3, 7, 10 e 11 m em ~6 min; ~1 min depois começaram a sair. Só vozes calmas (tipo 3), nenhum sinal de ansiedade.
- Não é na hora: no teste anterior nada mudou nos primeiros 2 min. Alcance máximo e o vento: não medidos.
- Não desvia quem foi chamado: com o chamariz a 100 m do ponto da chamada, os 5 veados foram ao ponto.
- **Não esconde o caçador:** com ele a 3 m do chamariz, os veados chamados ficaram ansiosos a ~30 m, chegaram a 11 m e fugiram para ~300 m.
  Sem comparação justa sem o chamariz (os bichos já estavam assustados).
- Mais tarde, sem chamada ativa, 3 veados-mula foram para o chamariz; um deu o grito 7 (agressão) a ~14 m, correu, e segundos depois o caçador
  estava na sede (desmaio). Provável investida, não vista na tela. Créditos iguais antes e depois do teste seguinte.
- `CallerImpactRangeMeter` = 0 no chamariz posto. `QueueEventDecoyStart/Cancel` (o mesmo efeito sem o boneco) nunca foi chamado pelo mod.
- Pôr pelo controle remoto: tecla do espaço por 0,4 s, mira no chão (silhueta verde, "Colocar"), botão do mouse apertado 0,4 s sem mover. Volta
  sozinho para o caçador quando ele sai de lá.

## Chão que perde a textura (30/12 14h15-14h20, Texas, só leitura: `sonda_chao.lua`, `sonda_chao2.lua`)
- Quadrados borrados perto da câmera, com borda reta, que vão e voltam com o caçador parado: quadro de textura virtual cheia (despejo e refeitura de ladrilhos).
- O chão é `RVT_Terrain` (textura virtual montada na hora, 16384 x 16384 ladrilhos de 256). `r.VT.PoolSizeScale` = 0,5, `r.VT.PoolAutoGrow` = false,
  `r.VT.Residency.UpperBound` = 0,95. Não há `Engine.ini` do usuário: os valores são do próprio jogo.
- O mod não executa comando de console, não muda variável gráfica e nenhuma peça dele escreve em `RVT_Terrain` (587 escrevem, todas do jogo: pegadas, tocas, pistas).
- (Descartado às 14h35) Causa que parecia provável: defeito do motor UE-309761 (5.5 a 5.7, fechado pela Epic sem correção): ladrilhos do chão ficam em baixa depois de um salto grande da
  câmera. Ele tinha chegado por teleporte do app 1 min antes; a viagem rápida do jogo é o mesmo salto.
- Testado ao vivo, 14h21-14h27 (`sonda_console.lua`, `sonda_refaz.lua`), nitidez medida nas fotos; tudo devolvido ao original:
  `r.VT.PoolSizeScale` 1 e 2: continua. `RuntimeVirtualTextureComponent:Invalidate` (60 m em volta, 0 ms): melhora (2,6 -> 4,8) e volta a borrar em 10 s; a segunda vez não
  mudou nada. `r.VT.AVT.AgeToFree` 60, `MaxPageResidency` 95, `MaxAlloc/FreePerFrame` 4: continua. O medidor `r.VT.Residency.Show` não desenha neste jogo.
- **14h35, dono: "o chão borra acompanhando o jogador".** Não combina com UE-309761 (blocos parados): falta o nível fino, em volta da câmera. `r.Streaming.PoolSize` 1000 -> 4000
  com e sem refazer o chão: continua (14h37-14h38; devolvido). Imagens criadas pelo mod: 7, uns 40 MB sem compressão.
- **14h46, dono: a causa é a opção gráfica do jogo. FSR e TAA deixam o chão borrado perto.** Trocou no menu do jogo; não é do mod. Ele não disse qual opção fica nítida.
  O arquivo do jogo, salvo às 14h45, ficou em `AmdFSR` com `FSRQualityMode` 2 (59% da resolução; antes 1, 67%).

## Leveza, bicho virando para trás e grito (30/12/2026, 17h10-17h47, Texas)
- **O que pesava era o app.** A tabela do líder do bando (`TabelaLocal`) muda de lugar quando os bichos em volta mudam. Andando, a busca na memória do
  jogo nunca terminava: `/api/lideres` respondeu "procurando" em 100 s de 100 s, e o app travava ~0,4 s a cada 2 a 4 s. Agora: 2 bichos, 25% do tempo no
  máximo, só parado há 1 min, 10 min entre buscas, 3 tentativas por sessão. `tools/teste_leveza.py`.
- O mod gasta ~2% da linha do jogo; conduzir 4 bichos não mudou os quadros (59,9 com e sem). Travadas únicas de até 62 ms: chamada da isca (agora só para quem
  está deitado) e 3 peças do comedouro no mesmo quadro (agora separadas por 0,3 s). Chegando de viagem ou em terreno novo, até 400 ms são do jogo carregando.
- Atraso do app maior que 6 s = `em_reserva()` falso: a lista de comedouros, barracas e guiados era regravada vazia e tudo era desmontado e refeito.
- **Virar para trás:** a simulação troca o destino do bicho pelo dela. `GetController():GetImmediateMoveDestination()` diz o destino atual: diferente do nosso
  em mais de 2 m, `MoveToLocation` no mesmo quadro. Antes, queixada 4,2% do tempo de costas e 5 viradas em 25 s; depois, de 0 a 1,2%, quase tudo na largada.
  Já no comedouro: destino fora da roda = `StopMovement` (sem a trava 2 de 3 queixadas saíram em 35 s; com a trava, nenhuma).
- **Som do bicho:** evento `/Game/FMOD/Events/SFX/ANIMALS/<Nome>`, em `AnimalContextEffectComponent.StateComponent.Event`; parâmetro `AnimalAction`: 3 corte,
  5 acasalamento, 6 social, 7 território. `CreateAudioEventForAnimalAction({TagName})` toca (visto a 80 m), mas a mais de ~140 m o jogo não cria o som
  (alcance dele: 1 a 120 m). De longe: `FMODBlueprintStatics:PlayEventAttached` sem tocar, `AttenuationDetails` com alcance maior, `SetParameter`, `Play`.
  O dono ouviu (17h43) os gritos entre 316 e 399 m. Escrever `Vocalization` só mexe a boca; as pernas seguem andando.

## Sinal do grito na tela e dia de cada reserva (30/12/2026, 18h06-18h30, Texas)
- **Sinal (o dono viu, 18h10):** `VocalizationActor` criado em cima do bicho; `IndicatorDescriptor` com dono e dado = `VocalizationPingListener`, peça = raiz do ator,
  `IndicatorWidgetClass` = `VocalizationWidgetClass` da escuta; `Init(escuta, descritor, tipo, bicho, false)`; `LyraIndicatorManagerComponent:AddIndicator`.
  Copiado de um grito natural (`sonda_sinal1.lua`). Os de verdade somem em 10 s; o nosso não entra em `Actors` e ficou na tela até ser tirado
  (`RemoveIndicator` + `K2_DestroyActor`): `grito.lua` faz isso em `limpar`.
- **Dia:** o contador do app é um só para as reservas. `PastBagsPerLevel…TimeOfDeath` dá o dia da reserva de cada abate; cruzado com o contador do abate,
  cada dia do contador deu um único dia da reserva em 39 de 40 casos do Colorado e do Texas. `bridge/dia_reserva.py` e `diaR` em `app.js`.
  Prazos e contas (missões, defeso, manejo) seguem no contador; só o que aparece na tela é traduzido.

## Comedouro visto de longe (30/12/2026, 19h13-19h28, Texas)
- As peças não têm distância máxima de desenho (`LDMaxDrawDistance` 0, sem `CullDistanceVolume`; `r.ViewDistanceScale` 1). A 236 m o comedouro estava lá, atrás de um
  arbusto na linha de visão (`sonda_longe2.lua` fotografa dos olhos do caçador e mede o que tapa).
- **Montar de longe:** de 250 a 800 m, com `LG.acordar` (terreno carregado só ali) por 2,5 s antes de medir e até a última peça. Testado a 400 e a 640 m: 26 peças em 13 s,
  assentadas no chão; a passada mais lenta foi de 28 ms. Sem terreno em 20 s, desiste por 5 min.
- Estaca de 3 m com fita laranja (`comedouro_fita.jpg` no material da lona): 8 peças a mais por modelo. Chave `comedouro_fita`, escrita como "1 fita" em `comedouro.txt`.

## A chamada mexe com bicho sem corpo (30/12/2026 23h12-23h27, Texas, caçador parado a 1,9 e 2,9 km) ✅

- Dono, 23h07: "e caso os comedouros continuassem chamando bandos próximos a ele mesmo eu estando longe?". Funciona: `AttractAnimalToLocation` age na
  simulação, sem ator nenhum. Mesma função do comedouro (`comedouro.lua` `M.chamada`), raio 450 m, cada ponto chamado a cada ~40 s. 0 quedas.
- Linha de base de 2 min antes: nilgais e aoudads estavam se AFASTANDO dos pontos. Depois da chamada: 9 nilgais 348 -> 20 m em ~14 min; 10 carneiros
  279 -> 20 m em ~9 min; 8 aoudads 326 -> 161 m em 14 min (e foram embora quando a chamada parou). Bandos não chamados seguiram o rumo deles.
- A altura do ponto pode estar errada em dezenas de metros (usei -16400 num chão de -8028): a simulação só usa x e y.
- Acordar o lugar (receita das câmeras) criou 27 bichos com corpo onde havia 0. **O ponto que acorda tem de ficar a 150 m do chão (`ACIMA`)**: a 70 m, com os
  carneiros a 20 m, o bando inteiro fugiu.
- `camera_foto` com os números dos nilgais: 24,7 s, 9 achados, 7 a até 26 m da câmera, 2 no quadro (16,5 e 23,9 m), ninguém fugiu. Caçador a 2,9 km.
- Não medido: quadros por segundo, Colorado, lince/queixada/porco/urso/lobo, multijogador, e isso ligado por horas.

## Alcance da chamada de longe (31/12/2026 7h46-8h25, Texas, caçador a mais de 3 km) ✅

- 3 antilocapras a 434 m, indo embora, chamadas com raio de 450 m: saíram do raio e se perderam (674 m). O mod só chama uns 90 s depois de uma
  viagem (`calmoAte`), e nesse tempo o bando anda. Regra: raio = último do bando + 150 m. **Sem limite nosso de distância (ordem do dono de 30/12 12h41).**
- Uma chamada de 300 s a cada 240 s funciona tanto quanto a de 30 s a cada 40 s: antilocapra 376 -> 142 m e aoudad 312 -> 120 m em ~12 min; a curta, 300 -> 11 m em 15 min.
- Alcança 604 m (4 antilocapras, 604 -> 340 m em 19 min) e ~850 m (5 nilgais, 856 -> 762 m em 5 min). A ~1060 m, com raio de 1200 m, um bando
  de antilocapras não virou. Parado (dormindo) a 400 m: não se mexeu em 25 min.
- Sem chamada, o bando vai embora em seguida: antilocapra 142 -> 612 m em 4 min.
- 31/12 10h23-10h55 (v0.1.640, caçador a 6,4 km): 3 antilocapras de 215 m a ~10 m em 13 min, juntas, e 19 min ou mais paradas no comedouro. Com o lugar
  acordado, a condução (`conduzir.lua`) leva quem está ali para a frente da lente: foto a 7 m na 2ª tentativa. Objeto nosso só aparece na foto se já foi criado:
  o comedouro é montado com o lugar acordado (`comedouro.lua` `M.paraFoto`).
- Quem come para de fazer rastro: o último ponto fica a até uns 50 m de onde o bicho está. "Chegou" = 55 m.
- **Trote com o caçador longe (`Scripts/puxar.lua`, 31/12 11h41, `sonda_trote_longe.lua`):** com o lugar do comedouro acordado (`LG.acordar` + `chamarBichos`, a 150 m
  do chão), o jogo cria com corpo os bichos a até ~640 m dali, e `conduzir.lua` anda com eles como perto do caçador: 2,1 m/s (velocidade fixa do modo
  simplificado), chão certo embaixo, 450-543 m para menos de 300 m em 128 s. A simulação acompanha o corpo e continua dali quando o lugar dorme. O laço do
  mod ficou em 30 voltas/s antes e durante (jogo em segundo plano). Sem isso a simulação faz 10 a 30 m por minuto.
- **31/12 11h39 (dono): comedouro no trote até 300 m e caminhada natural dali em diante** (`anda = 30000`, `manso`), perto e longe. Vale no lugar da regra de 30/12 22h36.
- **Parar aos 300 m não basta (31/12 12h15-12h27, v0.1.643):** 3 antilocapras de 737 a 300 m em 3 min 51 s, e depois 10 min rondando entre 304 e 351 m sob a
  simulação. Com o lugar acordado até a chegada (trote até 300 m, caminhada natural dali): 291 m até menos de 40 m em 6 min 9 s (`sonda_puxar.lua`), 1,1 m/s.
- **Quem já comeu não obedece à chamada (31/12 12h34-12h57):** trazidas até o comedouro, as 3 antilocapras foram embora 3 min depois do lugar dormir (29 -> 135 m);
  trazidas de novo e chamadas a cada 60 s, também (43 -> 220 m em 12 min). Outro bando, que ainda não tinha vindo, obedeceu à mesma chamada (858 -> 340 m em 6 min).
  Por isso `puxar.lua` mantém o lugar acordado a visita inteira, e a câmera pede a ele o enquadramento (`M.enquadrar`).
- **v0.1.645 no jogo (31/12 13h21-13h40, caçador a 6,4 km):** 3 antilocapras de 178 m ao comedouro em 3 min 39 s, e a visita de 15 min inteira a 6-14 m dele. Outra câmera
  fotografou ao mesmo tempo, com os dois lugares acordados. Um coiote enroscou num obstáculo a 589 m e ficou 7 min: agora desiste em 75 s sem avançar.

## Teste do controle dos animais pelas ordens do app (02/01/2027, 13h47-14h10, Texas, v0.1.647)
- **Espreita com a ordem escrita pelo app (antes só com ordem à mão):** 6 nilgais a 312 m da zona chegaram todos em 2 min 50 s, ficaram mais de 3 min a até 84 m
  dela com o caçador a 530 m, e a ordem saiu quando ele chegou a 25 m do ponto.
- **Viagem que cai no próprio ponto da espreita** (torre que também é ponto de viagem): "chegou" valia na hora e o bando nunca era buscado. Agora a ordem só
  acaba com o bando na zona, um susto ou 15 min (`guiados._guia_entregue`).
- **Bando dormindo a mais de 400 m da zona** era escolhido e não levantava (5 coiotes a 517 m). `ACORDA_M` 400 -> 850, o alcance medido da chamada.
- **Centro da Torre de observação 4:** pouso "sem chão firme a tempo", caçador preso no piso. A viagem da Espreita agora chega a 20 m (`companion._ao_lado`).
- **Visão das estruturas** (pedido `visada` + `relevo` escritos à mão, 24 lugares a 100 e 150 m de cada uma): 9 de 9 têm de 9 a 22 lugares com visão livre (4 de 5
  traços) e chão plano (menos de 20% de inclinação). O olho sai de cima do telhado, e o traço pode não ver arbusto: conferir de dentro.
- **Earl ao vivo:** a conversa guardada vence no Google (1008 "session expired") e religar com ela cai em 1 s. Sem limpar o `handle`, foram 1.168 tentativas na noite de 31/12.
- **Ronda de ameaça (14h38, v0.1.649, ordem gerada pelo código do app e escrita à mão, sem contrato aceito):** 1 lince-pardo dormindo a 408 m do acampamento
  foi até lá em uns 7 min (0,9 m/s), com o caçador a ~400 m. O lugar da ronda podia ficar a até 1,5 km do predador, longe demais para ele vir: agora até 750 m,
  senão é o meio do círculo (`ameaca.RONDA_M`).
- **Mesa do Earl sem predador:** a temporada reserva 2 das 4 vagas. Com 2 contratos aceitos de outra espécie, as 2 livres são sempre da espécie da temporada.
