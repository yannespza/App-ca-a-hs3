-- Autoteste de compatibilidade (só leitura): confere se tudo do jogo que o app usa ainda existe.
-- Roda pelo comando "autoteste" (o app manda quando o jogo atualiza, ou pelo botão em Ajustes).
-- Grava autoteste.json: { versao_mod, ts, em_reserva, grupos = { nome = { ok, falhas = [..], pulado } } }
-- Nada aqui chama função do jogo: só procura objetos e lê se a propriedade/função existe.
local M = {}

local function ok(o) return o ~= nil and o:IsValid() end

-- existe o membro (propriedade ou função) no objeto?
local function existe(o, m)
    local okc, v = pcall(function() return o[m] end)
    if not okc or v == nil then return false end
    if type(v) ~= "userdata" then return true end
    local okv, val = pcall(function() return v:IsValid() end)
    if okv then return val == true end
    return true      -- TArray/TMap/struct: não têm IsValid, mas existem
end

-- cada grupo = uma função do app; "inst" = classe procurada com FindFirstOf (só existe dentro da reserva),
-- "obj" = objeto fixo (StaticFindObject), "membros" = propriedades/funções que o app usa
local GRUPOS = {
    leitura = { inst = { HS3PlayerController = {}, HS3StoreSaveGame = { "CurrencyTypeList", "LevelSpecificCurrencies" },
                         HS3ReputationSaveSlotChunk = { "ReputationSaveDataPerMap" }, EnvironmentManagerComponent = { "CurrentSolarTime" } } },
    binoculo = { obj = { "/HS3Animals/UI/HUD/B_AnimalSpottedNotification.B_AnimalSpottedNotification_C:ApplyPayload" } },
    abate = { obj = { "/Script/HS3AnimalsRuntime.AnimalBaggingHandlerComponent:Client_ShowBagPopupWithInfo" } },
    dinheiro = { obj = { "/Script/HS3CoreRuntime.Default__HS3StoreFunctionLibrary" }, objm = { TryAddCurrency = 1 } },
    reputacao = { inst = { HS3PlayerControllerComponent_ReputationManager = { "Client_AddReputationForVendor" } } },
    pino = { inst = { NavigationPlayerStateComponent = { "QuickWaypoint", "Server_AddQuickWaypoint", "Server_ClearQuickWaypoint", "Server_SafeFastTravel" } } },
    dormir = { inst = { EnvironmentManagerComponent = { "SkipSolarTime" } } },
    mochila = { inst = { HS3InventoryManagerComponent = { "CachedInventoryList", "GetNumSlotsForType", "GetSlotIndexFromTypeIndex", "AddItemAsset", "SaveInventoryData" },
                         HS3WeaponSaveSlotChunk = { "AppliedWeaponStoreItems", "UpdateAttachmentForWeapon", "RemoveAttachmentForWeaponId", "SaveWeaponCosmetics" } } },
    licencas = { inst = { HuntingLicenseControllerComp = { "LocalLicenseCache", "PurchaseLicenseForCurrentWorld" } } },
    contratos = { inst = { B_HS3PlayerStateComp_ContractManager_C = { "ActiveContracts" } } },
    hud = { obj = { "/HS3Core/Contracts/Menu/W_HS3HUDObjectiveStatus.W_HS3HUDObjectiveStatus_C", "/Script/UMG.Default__WidgetBlueprintLibrary" },
            inst = { W_HS3ContractObjectiveStatusList_C = { "ObjectivePanel" } } },
    card = { obj = { "/Script/Engine.Default__KismetRenderingLibrary" }, objm = { ImportFileAsTexture2D = 1 },
             inst = { W_HS3DefaultHUDLayout_C = {} } },
    mapa = { inst = { LevelNavigationDataAsset = {}, NavigationSaveData = { "FogOfWarLists", "DiscoverStatusLists" } } },
    veiculo = { inst = { HS3PlayerStateComponent_Vehicle = { "Server_TeleportSpawnedVehicle" } } },
    -- 02/12 (antes do Advanced Dogs de 9/12): comandos do cão pelo app. As habilidades só existem com o cão em
    -- campo: sem elas o grupo fica "pulado" (opcional), não falha
    cao = { opcional = true,
            inst = { HS3PlayerStateComponent_Companion = { "Server_RequestCompanionsGoTo", "SetLastPlayerRequestedCommand" },
                     HS3GameplayAbility_CompanionCommand = { "CommandTag", "GiveCommandToCompanions" } } },
    -- relevo e visão da tocaia (traços no chão)
    relevo = { obj = { "/Script/Engine.Default__KismetSystemLibrary" }, objm = { LineTraceSingle = 1 } },
    -- barracas e marcas da tocaia no mapa do jogo
    mapa_itens = { inst = { NavigationContentComponent = { "NavigationActorDataMap" } } },
    -- 08/12 (antes da atualização de 9/12): o que ficava de fora. "objs" = objeto fixo com os membros DELE
    -- barraca 3D: cria um ator com a malha da tenda do jogo e a lona do app
    barraca3d = { obj = { "/Script/Engine.StaticMeshActor", "/HS3Core/Structures/CanvasWallTent/SM_CanvasWallTent_a.SM_CanvasWallTent_a" },
                  objs = { ["/Script/Engine.Default__GameplayStatics"] = { "BeginDeferredActorSpawnFromClass", "FinishSpawningActor" },
                           ["/Script/Engine.Default__KismetRenderingLibrary"] = { "ImportFileAsTexture2D" } } },
    -- leitura dos ícones e fotos do jogo (Ler dados do jogo, ícones nítidos, mapa)
    imagens = { objs = { ["/Script/Engine.Default__KismetRenderingLibrary"] = { "ExportRenderTarget" },
                         ["/Script/Engine.Default__KismetSystemLibrary"] = { "LoadAsset_Blocking", "GetSoftObjectReferenceFromPrimaryAssetId" } } },
    -- feridos e abatidos no mapa (opcional: o registro de tiros só existe depois do primeiro tiro)
    feridos = { opcional = true, objs = { ["/Script/HS3AnimalsRuntime.Default__CreatureUtilsFunctionLibrary"] = { "IsCreatureAlive" } },
                inst = { CreatureShotSaveChunk = { "CreatureShotMap" } } },
    -- agenda das espécies (comer, dormir, período)
    horarios = { objs = { ["/Script/HS3AnimalsRuntime.Default__EcoSimDataFunctionLibrary"] =
                 { "GetLivingAnimalSpeciesInCurrentWorld", "GetFeedingScheduleOfSpecies", "GetSleepingScheduleOfSpecies", "GetActivityPeriodGameplayTagOfSpecies" } } },
    -- cards de som, zona e pegada (os blueprints só carregam com o jogo andando: ausência é aviso)
    situacoes = { obj = { "/HS3Animals/UI/HUD/W_AnimalVocalizationNotification.W_AnimalVocalizationNotification_C:ApplyPayload",
                          "/HS3Core/UI/Interaction/W_HS3InteractionPrompt.W_HS3InteractionPrompt_C:OnCurrentHoldTimeUpdated" } },
    -- 14/12: tocas e áreas de comer da caça pequena (opcional: as zonas só existem carregadas perto do caçador)
    tocas = { opcional = true, inst = { AnimalZoneBase = { "ZoneId", "GroupID", "CreatureTag", "ZoneRadius" } } },
    -- sala de troféus (opcional: só existe depois da primeira taxidermia)
    trofeus = { opcional = true, inst = { TaxidermyStandsSaveChunk = { "PerLevelStandsSavedData" } } },
}

function M.rodar(ctx)
    local saida = { versao_mod = ctx.versao, ts = os.time(), grupos = {} }
    local pc = FindFirstOf("HS3PlayerController")
    local pawn = nil
    pcall(function() pawn = pc.Pawn end)
    local mapa = ""
    pcall(function() if ok(pawn) then mapa = pawn:GetFullName() end end)
    saida.em_reserva = mapa ~= "" and not mapa:find("Hub") and not mapa:find("Lobby")
    for nome, g in pairs(GRUPOS) do
        local r = { ok = true, falhas = {} }
        local function falha(txt) r.ok = false; r.falhas[#r.falhas + 1] = txt end
        for _, caminho in ipairs(g.obj or {}) do
            local o = nil
            pcall(function() o = StaticFindObject(caminho) end)
            if not ok(o) then
                -- blueprint (/HS3...) só existe depois que o jogo carrega: ausência é aviso, não falha;
                -- classe C++ (/Script/...) tem que existir sempre
                if caminho:sub(1, 8) == "/Script/" then falha("objeto " .. caminho)
                else r.avisos = r.avisos or {}; r.avisos[#r.avisos + 1] = "ainda não carregado: " .. caminho end
            else
                for m, _ in pairs(g.objm or {}) do
                    if not existe(o, m) then falha(caminho .. ":" .. m) end
                end
            end
        end
        for caminho, membros in pairs(g.objs or {}) do
            local o = nil
            pcall(function() o = StaticFindObject(caminho) end)
            if not ok(o) then falha("objeto " .. caminho)
            else
                for _, m in ipairs(membros) do
                    if not existe(o, m) then falha(caminho .. ":" .. m) end
                end
            end
        end
        local faltouInstancia = false
        for classe, membros in pairs(g.inst or {}) do
            local o = nil
            pcall(function() o = FindFirstOf(classe) end)
            if not ok(o) then
                faltouInstancia = true
                if saida.em_reserva and not g.opcional then falha("instância " .. classe) end
            else
                for _, m in ipairs(membros) do
                    if not existe(o, m) then falha(classe .. "." .. m) end
                end
            end
        end
        -- fora da reserva vários objetos não existem: o grupo fica "pulado" (não é falha)
        if faltouInstancia and (not saida.em_reserva or g.opcional) and r.ok then r.pulado = true end
        saida.grupos[nome] = r
    end
    ctx.writeFile(ctx.DIR .. "autoteste.json", ctx.json(saida))
    ctx.log("autoteste: pronto")
end

return M
