-- Comedouro (29/12, dono: "vamos começar com 1 apenas, o tambor de grãos... para atrair uapiti e veados").
-- Testado no jogo em 29/12 (17h53, Colorado): 6 uapitis deitados a 250 m vieram na 1ª chamada. Só roda com comedouro.txt = "1" (chave em Ajustes, desligada de fábrica).
--  * comedouros_jogo.txt (o app escreve): "#versao <v> <reserva>" e, por TAB: id, x, y, z, giro, isca (0 a 100), modelo;
--  * modelos: milho (tambor de grãos: uapiti e veados), urso (tambor deitado) e lobo (carcaça presa), 29/12 21h20; porco (barril: porco-feral e queixada),
--    antilope (feno, ração, sal e água: nilgai, órix, antilocapra e carneiros) e felino (caça pendurada: lince, puma e coiote), 30/12;
--  * monta o tambor com malhas do próprio jogo, sem colisão; o jogo não guarda nada disso no save;
--  * regras do dono (17h06 e 17h21): o chamador sem o som, só o comando, um tipo por vez (uapiti, veados, uapiti...);
--    a qualquer hora, alcance 400 m (21h20; antes 300); a cada 30 s com o milho cheio, espaçando até 1 min no fim; para enquanto houver
--    animal que já chegou (menos de 20 m: o jogo leva cada um até uns 15 m do ponto, nunca aos 10 m pedidos). Sem milho não chama e os grãos somem.
--  * a chamada é AttractAnimalToLocation, a função do jogo com os mesmos parâmetros do chamador e da isca de cheiro
--    (EcoSimUtilsFunctionLibrary). O objeto é enfeite: quem atrai é a chamada.
local M = {}

local PROPS = "/HS3Core/Props/"
local MESA = 130                 -- altura do estrado (cm)
local PERTO = 25000              -- monta só com você a até 250 m: de longe o chão medido sai errado (lição da barraca 3D)
local INCLINA_MAX = 60           -- diferença de altura entre os pés (cm)
local ITENS = "/HS3Weapons/Gear/"
-- cada modelo chama um tipo por vez, com a lista de espécies de um item do próprio jogo. especie = a lista é trocada por esta
-- numa cópia avulsa do item (o jogo só tem lista com urso junto dos outros predadores)
local TIPOS = {
    milho = {
        { nome = "uapiti", tag = "Animals.Types.Elk", item = "Callers/Caller_Elk/Data/B_CallerInstance_Elk" },
        { nome = "veados", tag = "Animals.Types.Deer", item = "Callers/Caller_Deer/Data/B_CallerInstance_Deer" },
    },
    urso = { { nome = "urso", tag = "Animals.Types.Bear", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Bear.Black" } },
    lobo = { { nome = "lobos", tag = "Animals.Types.Wolf", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf" } },
    porco = {
        { nome = "porcos", tag = "Animals.Types.Pig", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Pig.Feral" },
        { nome = "queixadas", tag = "Animals.Types.Peccary", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Peccary.Collared" },
    },
    -- a etiqueta mãe pega as filhas: Antelope = nilgai e órix; Sheep = carneiros e aoudad; Feline = linces e puma
    antilope = {
        { nome = "nilgais e órix", tag = "Animals.Types.Antelope", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Antelope" },
        { nome = "antilocapras", tag = "Animals.Types.Pronghorn", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Pronghorn" },
        { nome = "carneiros", tag = "Animals.Types.Sheep", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Sheep" },
    },
    felino = {
        { nome = "linces e puma", tag = "Animals.Types.Feline", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Feline" },
        { nome = "coiotes", tag = "Animals.Types.Canine.Coyote", item = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf", especie = "Animals.Types.Canine.Coyote" },
    },
}
local RAIO_M, CHEIO_S, FIM_S = 400.0, 30, 60       -- o chamador do jogo usa 500 m
local COMENDO = 2000             -- animal a menos de 20 m: chegou, não chama (medido em 29/12: param a 15-16 m)
local ALCANCE_CHAMA = 80000      -- só chama com você a até 800 m: além disso o jogo não cria o bicho, e não dá para saber quem chegou

-- medida = tamanho final em cm (lado que falta acompanha os outros); x, y = lugar no comedouro; chao = apoia no terreno
local PECAS = {
    { nome = "estrado", malha = "Pallet_a/SM_Pallet_a", medida = { x = 120, y = 102 }, x = 0, y = 0, base = MESA },
    { nome = "tambor", malha = "Barrel_h/SM_Barrel_h", medida = { z = 88 }, x = 0, y = 0, sobre = "estrado", giro = 126 },
    -- 29/12 19h (dono: "tem algum cano fino e um funil?"; escolheu o acabamento 1 na foto, "cuidar pra não ficar grande demais"):
    -- o jogo não tem funil; é o cone do motor de ponta para baixo e um cilindro fino, com o metal escuro da cozinha do jogo
    { nome = "funil", pasta = "/Engine/", malha = "BasicShapes/Cone", medida = { x = 28, y = 28, z = 20 }, x = 0, y = 0, base = MESA, desce = 10, pitch = 180, centro = true, metal = true },
    { nome = "cano", pasta = "/Engine/", malha = "BasicShapes/Cylinder", medida = { x = 5, y = 5 }, x = 0, y = 0, chao = true, vao = 26, ate = 16, metal = true },
    { nome = "saco1", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 82 }, x = 112, y = -52, chao = true, giro = 26 },
    { nome = "saco2", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 82 }, x = 124, y = 16, chao = true, giro = 96 },
    { nome = "saco3", malha = "BarnPropsSmall_b/SM_Wheat_Bag_2", medida = { maior = 76 }, x = 114, y = -44, sobre = "saco1", afunda = 13, giro = 70 },    -- o saco é abaulado: encostado, flutua
    { nome = "balde", malha = "Buckets_a/SM_Bucket_a", medida = { z = 26 }, x = -93, y = -60, chao = true },
    -- 29/12 (dono: "achei que fosse ficar com uns grãos embaixo dele"): o jogo não tem peça de grão. O monte é a esfera
    -- do motor, achatada e meio enterrada; os soltos são as pedrinhas do chão. Os dois com a textura comedouro_milho.jpg
    { nome = "monte", pasta = "/Engine/", malha = "BasicShapes/Sphere", medida = { x = 30, y = 132, z = 132 }, x = 0, y = 0, chao = true, pitch = 90, centro = true, milho = true },
    { nome = "soltos1", pasta = "/HS3Core/GrassTypes/", malha = "Pebbles/SM_Pebbles_a", medida = { maior = 170 }, x = 0, y = 0, chao = true, milho = true },
    { nome = "soltos2", pasta = "/HS3Core/GrassTypes/", malha = "Pebbles/SM_Pebbles_b", medida = { maior = 200 }, x = 6, y = -8, chao = true, giro = 100, milho = true },
}
for i, k in ipairs({ { -1, -1 }, { 1, -1 }, { 1, 1 }, { -1, 1 } }) do
    table.insert(PECAS, i, { nome = "mourao" .. i, malha = "FireWood/SM_Log_c", x = 62 * k[1], y = 54 * k[2], chao = true, pe = { 46 * k[1], 38 * k[2] } })
end
M.PECAS = PECAS

-- 29/12 20h57 (dono: "um modelo de comedouro para urso e outro para lobos... se basear na vida real"; 21h20, vendo as fotos: "podem
-- ser esses"). Medidas em cm a partir do centro. de/ate/g = tora ou cabo entre dois pontos; meio = z é o centro da peça;
-- reto = z contado do chão do centro (sem isso, do chão embaixo da peça); esc, alt, maior, med = tamanho; isca = some quando acaba.
local LOG, CARC, ROCHA = "FireWood/SM_Log_a", "/HS3Animals/Clues/Carcass/SM_Carcass_", "/HS3Core/Rocks/River/SM_RiverRock_"
-- em = {x, y}: o z conta do chão desse ponto (fruta dentro do caixote, milho dentro do pneu)
local CIL, ESF, METALP = "/Engine/BasicShapes/Cylinder", "/Engine/BasicShapes/Sphere", "Kitchenset_a/MI_Kitchenset_Metal_a"
local OPUNTIA = "/HS3Core/Foliage/OpuntiaEngelmannii/SM_OpuntiaEngelmannii_Mature_"
local CUBO, N, D, G = "/Engine/BasicShapes/Cube", "/HS3Animals/Animals/", "/HS3Core/Foliage/", "/HS3Core/GrassTypes/"
local CARNE = {
    -- tambor de aço deitado, preso a um tronco, com toras enfiadas no buraco da tampa (só o urso puxa) e toras fechando um lado
    urso = { vira = 217, pecas = {
    { "MilitaryProps_a/SM_Barrel_2", x = 0, y = 0, z = 50, meio = true, pitch = -90 },
    { LOG, de = { -28, -58, 9 }, ate = { -28, 58, 9 }, g = 20 }, { LOG, de = { 27, -56, 9 }, ate = { 27, 60, 9 }, g = 20, roll = 90 },
    { "/Engine/BasicShapes/Cylinder", x = 46.6, y = 0, z = 54, meio = true, pitch = -90, med = { 27, 27, 1.2 }, mat = "SteelShelf_a/MI_SteelShelf_Metal_a" },
    { LOG, de = { 5, 3, 58 }, ate = { 132, -22, 36 }, g = 10 }, { LOG, de = { 5, -4, 50 }, ate = { 118, 8, 20 }, g = 9, roll = 80 }, { LOG, de = { 5, 0, 60 }, ate = { 104, 24, 64 }, g = 7, roll = 160 },
    { "FireWood/SM_Log_b", de = { -80, 0, -25 }, ate = { -80, 0, 165 }, g = 28 },
    { "Ropes_a/SM_Rope_Hanged_c", x = -80, y = -20, z = 78, reto = true, giro = 0, alt = 66 },
    { "/Engine/BasicShapes/Cylinder", x = -20, y = 0, z = 50, meio = true, pitch = -90, med = { 65, 65, 3.5 }, mat = "Kitchenset_a/MI_Kitchenset_Metal_a" }, { "/Engine/BasicShapes/Cylinder", x = 20, y = 0, z = 50, meio = true, pitch = -90, med = { 65, 65, 3.5 }, mat = "Kitchenset_a/MI_Kitchenset_Metal_a" },
    { "/Engine/BasicShapes/Cylinder", cabo = true, de = { -20, -24, 73 }, ate = { -76, -12, 104 }, g = 1.8, mat = "Kitchenset_a/MI_Kitchenset_Metal_a" }, { "/Engine/BasicShapes/Cylinder", cabo = true, de = { -20, 24, 73 }, ate = { -76, 12, 104 }, g = 1.8, mat = "Kitchenset_a/MI_Kitchenset_Metal_a" },
    { "/Engine/BasicShapes/Cylinder", x = -80, y = 0, z = 104, meio = true, med = { 31, 31, 3.5 }, mat = "Kitchenset_a/MI_Kitchenset_Metal_a" },
    { LOG, de = { -120, 62, 10 }, ate = { 84, 80, 10 }, g = 24 }, { LOG, de = { -110, 66, 31 }, ate = { 62, 78, 31 }, g = 21, roll = 120 }, { LOG, de = { -100, 68, 49 }, ate = { 30, 76, 49 }, g = 18, roll = 40 },
    { "/Engine/BasicShapes/Sphere", x = 100, y = 2, z = 0, meio = true, med = { 112, 96, 62 }, milho = true, isca = true },
    { "Food/SM_Bread_b", x = 96, y = -26, z = 29, meio = true, pitch = 10, roll = -20, esc = 1.25, isca = true }, { "Food/SM_Bread_a", x = 122, y = -12, z = 28, meio = true, giro = 40, pitch = -20, esc = 1.25, isca = true },
    { "Food/SM_Bread_b", x = 84, y = 16, z = 33, meio = true, giro = 80, esc = 1.25, isca = true }, { "Food/SM_Bread_a", x = 110, y = 20, z = 32, meio = true, giro = 120, esc = 1.25, isca = true },
    { "Fruit/SM_Fruit_a", x = 104, y = -4, z = 36, meio = true, isca = true }, { "Fruit/SM_Fruit_a", x = 132, y = 10, z = 26, meio = true, isca = true }, { "BarnPropsSmall_b/SM_Apple", x = 112, y = -34, z = 25, meio = true, isca = true },
    { "Fruit/SM_Fruit_a", x = 80, y = -34, z = 25, meio = true, isca = true }, { "Fruit/SM_Fruit_b", x = 90, y = -10, z = 36, meio = true, giro = 30, isca = true }, { "Fruit/SM_Fruit_d", x = 128, y = -30, z = 20, meio = true, isca = true },
    { "Food/SM_SmokedSausage_b", x = 100, y = 10, z = 38, meio = true, pitch = 90, giro = 50, isca = true }, { "Food/SM_SmokedSausage_c", x = 118, y = 2, z = 35, meio = true, pitch = 90, giro = 130, isca = true },
    { "PaintBucket/SM_PaintBucket_a", x = 0, y = -84, alt = 40, giro = 40 },
    { "ForestCabinProps/SM_Bucket_a", x = 72, y = -86, z = 20, meio = true, pitch = 78, giro = -25, alt = 40 },
    } },
    -- uapiti morto (malha do jogo) preso a uma estaca, com toras e pedras em cima, para não ser arrastado
    lobo = { vira = 180, pecas = {
    { CARC .. "Big_Ground", x = 0, y = 0, z = 3, esc = 1.9, isca = true },
    { "/HS3Animals/Animals/Elk/AdultMale/SM_Elk_AdultMale_Corpse_a", x = 0, y = 0, z = 4, isca = true },
    { LOG, de = { -165, -45, 5 }, ate = { 62, -30, 96 }, g = 20, isca = true }, { LOG, de = { -160, 40, 5 }, ate = { 84, 2, 80 }, g = 17, roll = 90, isca = true }, { LOG, de = { 135, -120, 8 }, ate = { -70, 20, 104 }, g = 18, roll = 40, isca = true },
    { ROCHA .. "b", x = 105, y = -40, maior = 52 }, { ROCHA .. "a", x = 112, y = 40, maior = 58, giro = 50 }, { ROCHA .. "c", x = 60, y = -118, maior = 50 }, { ROCHA .. "b", x = 88, y = 92, maior = 40, giro = 120 },
    { "FireWood/SM_Log_b", de = { 10, 175, -30 }, ate = { 10, 175, 105 }, g = 18 }, { "Ropes_a/SM_Rope_Hanged_c", x = 22, y = 172, z = 30, reto = true, giro = 90, alt = 66 },
    { "/Engine/BasicShapes/Cylinder", cabo = true, de = { 10, 168, 52 }, ate = { 2, 74, 34 }, g = 2, mat = "Kitchenset_a/MI_Kitchenset_Metal_a", isca = true }, { "/Engine/BasicShapes/Cylinder", x = 10, y = 175, z = 52, meio = true, med = { 21, 21, 3 }, mat = "Kitchenset_a/MI_Kitchenset_Metal_a" },
    { CARC .. "Big_Bones", x = 165, y = -70, z = 14 }, { CARC .. "Small_Bones", x = 160, y = 60, z = 14, giro = 60 },
    { "ForestCabinProps/SM_Bucket_a", x = 128, y = 132, alt = 44 },
    } },
    -- 30/12 8h11 (dono: "comedouros para javalis e queixada, pode ser o mesmo"; 8h37, vendo a foto: "gostei de tudo na verdade"): barril
    -- furado preso por corrente a uma estaca (o porco rola e o milho cai), cacto, sacos, caixote de frutas, pneu com milho, carrinho, toco e tronco
    porco = { vira = 180, pecas = {
    { "Barrel/SM_Barrel_e", x = 0, y = 0, z = 36, meio = true, pitch = -90, giro = 90 },
    { CIL, cabo = true, de = { 2, -50, 36 }, ate = { 8, -62, 15 }, g = 2, mat = METALP }, { CIL, cabo = true, de = { 8, -62, 15 }, ate = { 16, -80, 2 }, g = 2, mat = METALP },
    { CIL, cabo = true, de = { 16, -80, 2 }, ate = { 26, -108, 1.5 }, g = 2, mat = METALP }, { CIL, cabo = true, de = { 26, -108, 1.5 }, ate = { 18, -134, 2 }, g = 2, mat = METALP },
    { CIL, cabo = true, de = { 18, -134, 2 }, ate = { 5, -150, 15 }, g = 2, mat = METALP },
    { CIL, x = 4, y = -152, z = 16, meio = true, med = { 9, 9, 4 }, mat = METALP }, { CIL, x = 4, y = -152, z = 14, meio = true, med = { 5, 5, 78 }, mat = METALP },
    { CIL, x = 28.5, y = -28, z = 56.0, meio = true, pitch = -55, med = { 4.5, 4.5, 1.2 }, mat = METALP }, { CIL, x = 35.6, y = -10, z = 32.9, meio = true, pitch = -95, med = { 4.5, 4.5, 1.2 }, mat = METALP },
    { CIL, x = 27.4, y = 8, z = 59.0, meio = true, pitch = -50, med = { 4.5, 4.5, 1.2 }, mat = METALP }, { CIL, x = 34.9, y = 26, z = 36.0, meio = true, pitch = -90, med = { 4.5, 4.5, 1.2 }, mat = METALP },
    { CIL, x = 29.9, y = 34, z = 18.8, meio = true, pitch = -120, med = { 4.5, 4.5, 1.2 }, mat = METALP },
    { ESF, x = 62, y = 4, z = 0, meio = true, em = { 62, 4 }, med = { 96, 150, 22 }, milho = true, isca = true }, { ESF, x = 40, y = -84, z = 0, meio = true, em = { 40, -84 }, med = { 60, 70, 12 }, milho = true, isca = true },
    { ESF, x = -30, y = 96, z = 0, meio = true, em = { -30, 96 }, med = { 70, 84, 13 }, milho = true, isca = true },
    { OPUNTIA .. "b", x = -95, y = 190 }, { OPUNTIA .. "c", x = 30, y = 215, giro = 70 },
    { "BarnPropsSmall_b/SM_Wheat_Bag_1", x = -62, y = -100, alt = 80, giro = 20 }, { "BarnPropsSmall_b/SM_Wheat_Bag_2", x = -40, y = -172, esc = 0.85, giro = 70 },
    { "Crate_b/SM_Crate_b", x = 95, y = 135, giro = 68 },
    { "Fruit/SM_Fruit_a", x = 86, y = 126, z = 27, meio = true, em = { 95, 135 }, esc = 1.3, isca = true }, { "BarnPropsSmall_b/SM_Apple", x = 104, y = 130, z = 27, meio = true, em = { 95, 135 }, esc = 1.3, isca = true },
    { "Fruit/SM_Fruit_b", x = 92, y = 142, z = 28, meio = true, em = { 95, 135 }, esc = 1.3, isca = true }, { "Fruit/SM_Fruit_d", x = 103, y = 148, z = 27, meio = true, em = { 95, 135 }, esc = 1.3, isca = true },
    { "Fruit/SM_Fruit_a", x = 88, y = 154, z = 27, meio = true, em = { 95, 135 }, esc = 1.3, isca = true }, { "BarnPropsSmall_b/SM_Apple", x = 97, y = 118, z = 27, meio = true, em = { 95, 135 }, esc = 1.3, isca = true },
    { "BarnPropsSmall_b/SM_Apple", x = 134, y = 112, z = 4, meio = true, em = { 134, 112 }, esc = 1.3, isca = true }, { "Fruit/SM_Fruit_a", x = 126, y = 98, z = 5, meio = true, em = { 126, 98 }, esc = 1.3, isca = true },
    { "JunkyardProps_a/SM_RustyWheel_a", x = 105, y = -120, esc = 1.15 }, { ESF, x = 105, y = -120, z = 17, meio = true, em = { 105, -120 }, med = { 46, 46, 18 }, milho = true, isca = true },
    { "Wheelbarrow/SM_WheelBarrow_a", x = -70, y = -290, giro = 60 }, { "TreeTrunks/SM_TreeTrunk_a", x = 70, y = -205, giro = 30 },
    { LOG, de = { -165, -170, 13 }, ate = { -150, 120, 13 }, g = 28 },
    } },
    -- 30/12 8h37 (dono: "nilgai, órix, antilocapra, acho que pode ser o mesmo", e carneiros e aoudad): fardos de feno, cocho de caixotes
    -- com ração, bloco de sal no toco e no chão, tina de água, sacos e balde
    antilope = { vira = 180, pecas = {
    { "Haybales_b/SM_HayBale_Round_a", x = -120, y = 150, esc = 0.85, giro = 65 }, { "Haybales_b/SM_HayBale_Cubic_a", x = -105, y = -60, esc = 0.62, giro = 12 },
    { G .. "DeadStrands/SM_DeadStrands_a", x = -40, y = 95, esc = 0.7 }, { G .. "DeadStrands/SM_DeadStrands_a", x = -50, y = -20, esc = 0.6, giro = 120 },
    { "Crate_b/SM_Crate_b", x = 45, y = -64, giro = 90, pitch = 0 }, { "Crate_b/SM_Crate_b", x = 45, y = 2, giro = 90 }, { "Crate_b/SM_Crate_b", x = 45, y = 68, giro = 90 },
    { ESF, x = 45, y = -64, z = 22, meio = true, em = { 45, -64 }, med = { 40, 58, 18 }, milho = true, isca = true }, { ESF, x = 45, y = 2, z = 22, meio = true, em = { 45, 2 }, med = { 40, 58, 20 }, milho = true, isca = true }, { ESF, x = 45, y = 68, z = 22, meio = true, em = { 45, 68 }, med = { 40, 58, 18 }, milho = true, isca = true },
    { "TreeTrunks/SM_TreeTrunk_a", x = 60, y = 165, giro = 20 }, { CUBO, x = 60, y = 165, z = 51, meio = true, em = { 60, 165 }, giro = 25, med = { 25, 25, 25 }, sal = true, isca = true },
    { CUBO, x = 98, y = 118, z = 9, meio = true, em = { 98, 118 }, giro = 50, med = { 22, 22, 18 }, sal = true, isca = true },
    { "Barrel/SM_Barrel_e", x = 35, y = -190, z = -8, meio = true, em = { 35, -190 } }, { CIL, x = 35, y = -190, z = 39.6, meio = true, em = { 35, -190 }, med = { 56, 56, 0.5 }, mat = "Car/MI_Car_Glass" },
    { "BarnPropsSmall_b/SM_Wheat_Bag_2", x = -75, y = -170, esc = 0.85, giro = 70 }, { "BarnPropsSmall_b/SM_Wheat_Bag_1", x = -100, y = -215, alt = 80, giro = 20 }, { "ForestCabinProps/SM_Bucket_a", x = 88, y = -128, alt = 36, giro = 40 },
    } },
    -- 30/12 (dono: "lince, puma e coiote, o mesmo para os três"; 9h43: "não gostei do veado... preferia a carcaça de uapiti em tamanho
    -- menor"): varal com lebre, faisão e coelho pendurados, e o uapiti morto do comedouro de lobos, menor
    felino = { vira = 180, pecas = {
    { LOG, de = { -20, -120, -30 }, ate = { -14, -112, 175 }, g = 12 }, { LOG, de = { -20, 120, -30 }, ate = { -26, 112, 175 }, g = 12, roll = 80 }, { LOG, de = { -14, -150, 166 }, ate = { -24, 150, 170 }, g = 9, roll = 40 },
    { CIL, cabo = true, de = { -8, -58, 170 }, ate = { -8, -58, 124 }, g = 1.2, isca = true }, { N .. "CottonTailRabbit/Adult/SM_CottontailRabbit_Adult_a", x = -8, y = -58, z = 100, meio = true, roll = 90, giro = 90, isca = true },
    { CIL, cabo = true, de = { -8, -8, 170 }, ate = { -8, -8, 112 }, g = 1.2, isca = true }, { N .. "Pheasant/AdultMale/SM_HS1_Pheasant_AdultMale_a", x = -8, y = -8, z = 82, meio = true, roll = 90, giro = 90, esc = 0.75, isca = true },
    { CIL, cabo = true, de = { -8, 48, 170 }, ate = { -8, 48, 128 }, g = 1.2, isca = true }, { N .. "Jackrabbit/Adult/SM_Jackrabbit_Adult_a", x = -8, y = 48, z = 98, meio = true, roll = 90, giro = 60, isca = true },
    { CARC .. "Big_Ground", x = 62, y = 5, z = 2, esc = 1.2, isca = true }, { N .. "Elk/AdultMale/SM_Elk_AdultMale_Corpse_a", x = 62, y = 5, z = 3, esc = 0.6, isca = true },
    { D .. "DeadWood/SM_DeadWood_b", x = 20, y = 95, esc = 0.8, giro = 60 },
    { CARC .. "Small_Bones", x = 140, y = -128, z = 1, giro = 40 }, { CARC .. "Small_Ground", x = 135, y = -118, z = 1, giro = 10, esc = 1.4 },
    { ROCHA .. "a", x = 30, y = -118, maior = 46, giro = 50 }, { ROCHA .. "c", x = 10, y = 130, maior = 40 }, { ROCHA .. "b", x = 118, y = 105, maior = 34, giro = 120 },
    { D .. "Stumps/SM_Stump_a", x = -70, y = 185, esc = 0.9, giro = 40 },
    } },
}
for _, modelo in pairs(CARNE) do for i, p in ipairs(modelo.pecas) do p.nome = "p" .. i end end
M.CARNE = CARNE
local function pecasDe(b) return b.tipo == "milho" and PECAS or CARNE[b.tipo].pecas end

local LG = nil
local function ok(o) return LG.ok(o) end

-- vetor local -> mundo com a rotação do Unreal (graus)
local function gira(v, pitch, yaw, roll)
    local sp, cp = math.sin(math.rad(pitch)), math.cos(math.rad(pitch))
    local sy, cy = math.sin(math.rad(yaw)), math.cos(math.rad(yaw))
    local sr, cr = math.sin(math.rad(roll)), math.cos(math.rad(roll))
    return v[1] * cp * cy + v[2] * (sr * sp * cy - cr * sy) - v[3] * (cr * sp * cy + sr * sy),
        v[1] * cp * sy + v[2] * (sr * sp * sy + cr * cy) + v[3] * (cy * sr - cr * sp * sy),
        v[1] * sp - v[2] * sr * cp + v[3] * cr * cp
end
M.gira = gira

local function primeiraLinha(caminho)
    local f = io.open(caminho, "rb")
    if not f then return "" end
    local s = f:read("*l") or ""; f:close()
    return s
end

local function lista(DIR, nivel)
    local l = {}
    local f = io.open(DIR .. "comedouros_jogo.txt", "rb")
    if not f then return l end
    if (f:read("*l") or ""):match("^#versao%s+%S+%s+(%S+)") ~= nivel then f:close(); return l end
    for linha in f:lines() do
        local id, x, y, z, g, c, t = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t(%d+)\t?(%a*)")
        if id then l[id] = { x = tonumber(x), y = tonumber(y), z = tonumber(z), giro = tonumber(g), milho = tonumber(c), cheio = tonumber(c) > 0, tipo = TIPOS[t] and t or "milho" } end
    end
    f:close()
    return l
end

local montados = {}         -- id -> { chao = {altura por peça}, atores = {nome do ator por peça}, topo = {} }
local falhou = {}           -- id -> motivo (não tenta de novo nesta entrada)
local nivelVisto = nil

local function lugar(b, x, y)
    local r = math.rad(b.giro)
    return b.x + x * math.cos(r) - y * math.sin(r), b.y + x * math.sin(r) + y * math.cos(r)
end

-- mede o chão embaixo de cada peça; nil = terreno não carregou; false = lugar torto demais
local function medir(pawn, b)
    local c, menor, maior = {}, nil, nil
    if b.tipo ~= "milho" then
        c.centro = LG.terreno(pawn, b.x, b.y, b.z + 1500)
        if not c.centro then return nil end
        for _, k in ipairs({ { 110, 80 }, { -110, 80 }, { -110, -80 }, { 110, -80 } }) do
            local x, y = lugar(b, k[1], k[2])
            local z = LG.terreno(pawn, x, y, b.z + 1500)
            if not z then return nil end
            menor, maior = math.min(menor or z, z), math.max(maior or z, z)
        end
        return maior - menor <= INCLINA_MAX + 15 and c
    end
    for _, p in ipairs(PECAS) do
        local x, y = lugar(b, p.x, p.y)
        local z = LG.terreno(pawn, x, y, b.z + 1500)
        if not z then return nil end
        c[p.nome] = z
        if p.pe then menor, maior = math.min(menor or z, z), math.max(maior or z, z) end
    end
    if maior - menor > INCLINA_MAX then return false end
    c.mesa = maior + MESA
    return c
end

-- 29/12 19h49 (dono: "faça como as câmeras"): F3 monta com um toque só; por isso o app pergunta se o chão serve antes de cobrar
function M.conferir(ctx, ref, x, y, z, giro, tipo)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    local pc, pawn = LG.jogador()
    local c = nil
    if pc then c = medir(pawn, { x = x, y = y, z = z, giro = giro, tipo = TIPOS[tipo] and tipo or "milho" }) end
    local erro = nil
    if c == false then erro = "O chão à sua frente é inclinado demais. Procure um lugar mais plano."
    elseif not c then erro = "Não deu para medir o chão à sua frente. Ande um pouco e tente de novo." end
    ctx.emit("comedouro_lugar", { ref = ref, ok = erro == nil, erro = erro })
end

-- pinta de milho ou de sal com o material da lona da barraca, que aceita imagem nossa (parâmetro "BC", provado na barraca 3D)
local LONA = "/HS3Core/Structures/CanvasWallTent/MI_CanvasWallTent_01.MI_CanvasWallTent_01"
local imagens = {}          -- arquivo -> nome da textura aberta
local function pintar(comp, pc, DIR, arq)
    local img = LG.ator(imagens[arq])
    if not img then
        img = StaticFindObject("/Script/Engine.Default__KismetRenderingLibrary"):ImportFileAsTexture2D(pc, DIR .. "icones\\" .. arq)
        imagens[arq] = ok(img) and LG.caminho(img) or nil
    end
    local lona = LG.malha(LONA)
    if not ok(img) or not lona then error("textura " .. arq .. " não abriu") end
    local mid = comp:CreateDynamicMaterialInstance(0, lona, FName("None"))
    mid:SetTextureParameterValue(FName("BC"), img)
    mid:SetScalarParameterValue(FName("Detail Base Color Amount"), 0.0)
end

local METAL = "/HS3Core/Props/Kitchenset_a/MI_Kitchenset_Metal_a.MI_Kitchenset_Metal_a"

local function por(pc, b, p, c, topo, DIR)
    local malha = LG.malha((p.pasta or PROPS) .. p.malha .. "." .. p.malha:match("[^/]+$"))
    if not malha then error("malha " .. p.malha .. " não carregou") end
    local cx = malha:GetBoundingBox()
    local mn, mx = { cx.Min.X, cx.Min.Y, cx.Min.Z }, { cx.Max.X, cx.Max.Y, cx.Max.Z }
    local t = { mx[1] - mn[1], mx[2] - mn[2], mx[3] - mn[3] }
    if t[1] < 0.1 or t[2] < 0.1 or t[3] < 0.1 then error("malha " .. p.malha .. " sem tamanho") end
    local pitch, roll, giro, ex, ey, ez = p.pitch or 0, 0, b.giro + (p.giro or 0), nil, nil, nil
    local z = p.base and c.mesa - (p.desce or 0) or (p.sobre and topo[p.sobre] - (p.afunda or 0)) or c[p.nome]
    local toco = nil                                -- ponto da malha que cai no lugar da peça
    if p.pe then                                    -- pé: tora (deitada no eixo X da malha) do chão, 28 cm enterrada, até embaixo do estrado
        local dx, dy, dz = p.pe[1] - p.x, p.pe[2] - p.y, c.mesa - (z - 28)
        local n = math.sqrt(dx * dx + dy * dy + dz * dz)
        pitch, giro, z = math.deg(math.asin(dz / n)), giro + math.deg(math.atan(dy, dx)), z - 28
        ex, ey, ez = n / t[1], 13 / t[2], 13 / t[3]
        toco = { mn[1] * ex, (mn[2] + mx[2]) / 2 * ey, (mn[3] + mx[3]) / 2 * ez }
    else
        local m = p.medida
        if p.ate then                               -- cano: de um palmo acima do milho até dentro do funil
            z = z + p.vao
            m = { x = m.x, y = m.y, z = math.max(10, c.mesa - p.ate - z) }
        end
        local e = m.z and m.z / t[3] or m.maior and m.maior / math.max(t[1], t[2]) or ((m.x / t[1] + m.y / t[2]) / 2)
        ex, ey, ez = m.x and m.x / t[1] or e, m.y and m.y / t[2] or e, m.z and m.z / t[3] or e
    end
    -- o meio da base da malha cai no lugar da peça, esteja onde estiver o pino do modelo
    local ox, oy, oz = gira(toco or { (mn[1] + mx[1]) / 2 * ex, (mn[2] + mx[2]) / 2 * ey, (p.centro and (mn[3] + mx[3]) / 2 or mn[3]) * ez }, pitch, giro, roll)
    local x, y = lugar(b, p.x, p.y)
    local pos = { X = x - ox, Y = y - oy, Z = z - oz }
    local a = LG.criar(pc, "/Script/Engine.StaticMeshActor", pos, function(q)
        pcall(function() q.StaticMeshComponent:SetMobility(2) end)
        q.StaticMeshComponent:SetStaticMesh(malha)
    end)
    pcall(function() a.StaticMeshComponent:SetCollisionEnabled(0) end)      -- os bichos não esbarram nem travam
    a:SetActorScale3D({ X = ex, Y = ey, Z = ez })
    a:K2_SetActorLocationAndRotation(pos, { Pitch = pitch, Yaw = giro, Roll = roll }, false, {}, true)
    if p.metal then
        local mt = LG.malha(METAL)
        if mt then pcall(function() a.StaticMeshComponent:SetMaterial(0, mt) end) end
    end
    if p.milho then pintar(a.StaticMeshComponent, pc, DIR, "comedouro_milho.jpg") end
    topo[p.nome] = z + t[3] * ez
    return LG.caminho(a)
end

-- peça dos outros modelos
local function porCarne(pc, pawn, b, p, c, DIR)
    local caminho = p[1]:sub(1, 1) == "/" and p[1] or PROPS .. p[1]
    local malha = LG.malha(caminho .. "." .. p[1]:match("[^/]+$"))
    if not malha then error("malha " .. p[1] .. " não carregou") end
    local cx = malha:GetBoundingBox()
    local mn = { cx.Min.X, cx.Min.Y, cx.Min.Z }
    local t = { cx.Max.X - mn[1], cx.Max.Y - mn[2], cx.Max.Z - mn[3] }
    local L = { x = b.x, y = b.y, giro = b.giro + CARNE[b.tipo].vira }
    local e, pitch, giro, roll, x, y, z, meio
    if p.de then
        local dx, dy, dz = p.ate[1] - p.de[1], p.ate[2] - p.de[2], p.ate[3] - p.de[3]
        local n = math.sqrt(dx * dx + dy * dy + dz * dz)
        pitch, giro, roll, meio = math.deg(math.asin(dz / n)), L.giro + math.deg(math.atan(dy, dx)), p.roll or 0, 0.5
        if p.cabo then pitch, e = pitch + 90, { p.g / t[1], p.g / t[2], n / t[3] }      -- cilindro: o comprido é o Z da malha
        else e = { n / t[1], p.g / t[2], p.g / t[3] } end                                -- tora: o comprido é o X
        x, y = lugar(L, (p.de[1] + p.ate[1]) / 2, (p.de[2] + p.ate[2]) / 2)
        z = c.centro + (p.de[3] + p.ate[3]) / 2
    else
        pitch, giro, roll = p.pitch or 0, L.giro + (p.giro or 0), p.roll or 0
        local s = p.esc or p.alt and p.alt / math.max(t[3], 0.1) or p.maior and p.maior / math.max(t[1], t[2], t[3]) or 1
        e = p.med and { p.med[1] / t[1], p.med[2] / t[2], p.med[3] / t[3] } or { s, s, s }
        x, y = lugar(L, p.x or 0, p.y or 0)
        meio = p.meio and 0.5 or 0
        local cx2, cy2 = x, y
        if p.em then cx2, cy2 = lugar(L, p.em[1], p.em[2]) end
        z = (not p.em and (p.meio or p.reto) and c.centro or LG.terreno(pawn, cx2, cy2, c.centro + 300) or c.centro) + (p.z or 0)
    end
    local ox, oy, oz = gira({ (mn[1] + t[1] / 2) * e[1], (mn[2] + t[2] / 2) * e[2], (mn[3] + t[3] * meio) * e[3] }, pitch, giro, roll)
    local pos = { X = x - ox, Y = y - oy, Z = z - oz }
    local a = LG.criar(pc, "/Script/Engine.StaticMeshActor", pos, function(q)
        pcall(function() q.StaticMeshComponent:SetMobility(2) end)
        q.StaticMeshComponent:SetStaticMesh(malha)
    end)
    pcall(function() a.StaticMeshComponent:SetCollisionEnabled(0) end)
    a:SetActorScale3D({ X = e[1], Y = e[2], Z = e[3] })
    a:K2_SetActorLocationAndRotation(pos, { Pitch = pitch, Yaw = giro, Roll = roll }, false, {}, true)
    if p.mat then
        local mt = LG.malha(PROPS .. p.mat .. "." .. p.mat:match("[^/]+$"))
        if mt then pcall(function() a.StaticMeshComponent:SetMaterial(0, mt) end) end
    end
    if p.milho or p.sal then pintar(a.StaticMeshComponent, pc, DIR, p.sal and "comedouro_sal.jpg" or "comedouro_milho.jpg") end
    return LG.caminho(a)
end

local function desmontar(id, ctx)
    for _, nome in pairs((montados[id] or {}).atores or {}) do LG.apagar(nome) end
    montados[id] = nil
    ctx.log("comedouro " .. id .. " desmontado")
end

-- ------------------------------------------------------------ atração
local function daLista(tag, tipo)
    for _, t in ipairs(TIPOS[tipo]) do if tag == t.tag or tag:sub(1, #t.tag + 1) == t.tag .. "." then return true end end
    return false
end

-- há bicho vivo, dos que este comedouro chama, que já chegou? (o abatido no chão não conta, senão o comedouro pararia até você recolher)
local function alguemComendo(b)
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        local perto = false
        pcall(function()
            if not ok(a) or LG.distancia(a:K2_GetActorLocation(), b.x, b.y) > COMENDO then return end
            perto = daLista(a.SpeciesTag.TagName:ToString(), b.tipo) and not a.AnimalBehaviourComp.bIsDead
        end)
        if perto then return true end
    end
    return false
end

-- o item do jogo, carregado se preciso: quem não tem o item na mochila ainda não o tem na memória, e só a CLASSE carrega (o
-- Default__ não). Buscar sempre de novo: o jogo descarta item sem uso em ~1 min, e a referência guardada fecha o jogo (29/12 21h24).
local function achar(item)
    local base, nome = ITENS .. item, item:match("[^/]+$")
    local o = StaticFindObject(base .. ".Default__" .. nome .. "_C")
    if not ok(o) then
        pcall(function() LoadAsset(base .. "." .. nome .. "_C") end)
        o = StaticFindObject(base .. ".Default__" .. nome .. "_C")
    end
    return ok(o) and o or nil, base .. "." .. nome .. "_C"
end

-- números do chamador do jogo: sexo, idades, pontos, tempo de efeito e chance (na ordem da função)
local numeros = {}
local function lerChamador(t, ctx)
    if numeros[t.nome] then return numeros[t.nome] end
    local o, r = achar(t.item), {}
    if not o then return nil end
    for i, k in ipairs({ "AnimalGender", "MinAgeDays", "MaxAgeDays", "MinScore", "MaxScore", "DurationSeconds", "ProbabilityOfSuccess" }) do
        pcall(function() r[i] = o[k] end)
        if type(r[i]) ~= "number" then return nil end
    end
    ctx.log("comedouro: chamador de " .. t.nome .. " = " .. table.concat(r, " "))
    numeros[t.nome] = r
    return r
end

-- 29/12 17h47: o jogo fechou na primeira chamada. O UE4SS erra lista dentro de estrutura montada em tabela Lua
-- ({ GameplayTags = { ... } }): mede a tabela errada, perde a lista e estraga a pilha dele. Por isso as espécies vão no
-- objeto pronto do próprio chamador (AnimalTags), que ele copia inteiro. NUNCA montar FGameplayTagContainer no Lua.
-- Com t.especie, a lista sai de uma cópia avulsa do item, com a espécie trocada; o item do jogo não é mexido.
local function especies(t, pawn)
    local o, classe = achar(t.item)
    local r = nil
    if o and t.especie then
        local copia = nil
        -- 30/12 11h05 (dono: "o boneco parece que mudou de escala" ao puxar a arma): a cópia ficava pendurada no personagem, e o jogo
        -- punha a mão da arma na pose de segurar o frasco de urina (braço 16 vezes maior). NUNCA criar item com o personagem de
        -- dono: vai no nível do mapa, dono de todos os atores. Medido no jogo às 11h11: com o personagem estraga, no nível não.
        pcall(function() copia = StaticConstructObject(StaticFindObject(classe), pawn:GetOuter()) end)
        if not ok(copia) then return nil end
        local certo = 0
        pcall(function() copia.AnimalTags.GameplayTags:ForEach(function(_, g) g:get().TagName = FName(t.especie); certo = certo + 1 end) end)
        if certo ~= 1 then return nil end
        o = copia
    end
    if o then pcall(function() r = o.AnimalTags end) end
    return type(r) == "userdata" and r or nil
end

-- 30 s com o milho cheio, 45 s na metade, 1 min no fim
function M.intervalo(milho) return FIM_S - (FIM_S - CHEIO_S) * math.max(0, math.min(100, milho)) / 100 end

local ativoEm = 0           -- última vez em que havia comedouro com milho e você por perto (liga o silêncio)
local ultima = {}           -- id -> hora do último pedido
local chamadas = {}         -- id -> quantas já fez (só as 4 primeiras vão para o registro)
local vez = {}              -- id -> qual tipo foi chamado por último
local comendo = {}          -- id -> true enquanto houver bicho que já chegou
local semItem = {}          -- id -> vezes seguidas em que o item da chamada não estava na memória
-- 30/12 11h53 (dono: "coiotes chegaram a uns 219 m e pararam"): quem atendeu a um comedouro fica preso ao lugar DELE, e cada chamada nova,
-- mesmo de outro lugar, renova aquele destino. Dois coiotes ficaram 20 min no lugar do comedouro desmontado. Medido no jogo: sem
-- nenhuma chamada, largam em 4 a 5 min. Por isso, desmontou (ou acabou a isca), os outros por perto esperam para chamar aquele tipo.
local SOLTA_S, VIZINHO = 360, 80000
local pontos = {}           -- última chamada de cada comedouro e tipo: { id, tipo, x, y, em }
local function preso(tipo, b, l)
    for i = #pontos, 1, -1 do
        local p = pontos[i]
        if os.time() - p.em >= SOLTA_S then table.remove(pontos, i)
        elseif p.tipo == tipo.nome and not (l[p.id] and l[p.id].cheio) then
            local d = math.sqrt((p.x - b.x) ^ 2 + (p.y - b.y) ^ 2)
            if d > COMENDO and d <= VIZINHO then return true end
        end
    end
    return false
end
local function anotar(id, tipo, b)
    for _, p in ipairs(pontos) do if p.id == id and p.tipo == tipo.nome then p.x, p.y, p.em = b.x, b.y, os.time(); return end end
    pontos[#pontos + 1] = { id = id, tipo = tipo.nome, x = b.x, y = b.y, em = os.time() }
end
local esperando = {}        -- id -> true enquanto segura a chamada
local travado = nil         -- true = a chamada derrubou o jogo antes; não repete
local function atrair(l, eu, ctx, pawn)
    local TRAVA = ctx.DIR .. "comedouro_chamando.txt"
    if travado == nil then
        travado = primeiraLinha(TRAVA) ~= ""
        if travado then ctx.log("comedouro: o jogo fechou durante a última chamada; atração desligada") end
    end
    if travado then return end
    for _, b in pairs(l) do                                     -- com milho e você por perto: vale o silêncio
        if b.cheio and LG.distancia(eu, b.x, b.y) <= ALCANCE_CHAMA then ativoEm = os.time(); break end
    end
    for id, b in pairs(l) do
        if b.cheio and os.time() - (ultima[id] or 0) >= M.intervalo(b.milho) and LG.distancia(eu, b.x, b.y) <= ALCANCE_CHAMA then
            ultima[id] = os.time()
            local tem = alguemComendo(b)
            if tem ~= (comendo[id] or false) then ctx.log("comedouro " .. id .. (tem and ": bicho comendo, parou de chamar" or ": ninguém perto, voltou a chamar")) end
            comendo[id] = tem
            if tem then return end
            local tipo, segura = nil, false
            for _ = 1, #TIPOS[b.tipo] do
                vez[id] = (vez[id] or 0) % #TIPOS[b.tipo] + 1
                if preso(TIPOS[b.tipo][vez[id]], b, l) then segura = true else tipo = TIPOS[b.tipo][vez[id]]; break end
            end
            if segura ~= (esperando[id] or false) then
                esperando[id] = segura
                ctx.log("comedouro " .. id .. (segura and ": espera os bichos largarem o comedouro antigo" or ": bichos soltos, chama todos"))
            end
            if not tipo then return end
            local c = lerChamador(tipo, ctx)
            local lib = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
            local tags = especies(tipo, pawn)
            if not ok(lib) or not c or not tags then
                -- 30/12 07h41: o jogo descartou o item bem na hora da leitura; tenta de novo em ~3 s em vez de esperar a próxima vez
                if (semItem[id] or 0) < 3 then semItem[id] = (semItem[id] or 0) + 1; ultima[id] = os.time() - M.intervalo(b.milho) + 3; vez[id] = vez[id] - 1; return end
                semItem[id] = 0
                ctx.log("comedouro: função ou chamador de " .. tipo.nome .. " não encontrados"); return
            end
            semItem[id] = 0
            local t = io.open(TRAVA, "wb")
            if not t then return end
            t:write("chamando"); t:close()
            local okA, e = pcall(function()
                lib:AttractAnimalToLocation({ X = b.x, Y = b.y, Z = b.z }, RAIO_M, c[6], c[7],
                    tags, c[1], c[2], c[3], c[4], c[5])
            end)
            os.remove(TRAVA)
            anotar(id, tipo, b)
            chamadas[id] = (chamadas[id] or 0) + 1
            if not okA then ctx.log("comedouro " .. id .. ": erro " .. tostring(e))
            elseif chamadas[id] <= 4 then ctx.log("comedouro " .. id .. ": chamou " .. tipo.nome) end
            return                                              -- um comedouro por passada
        end
    end
end

-- ------------------------------------------------------------ silêncio
-- 29/12 17h56 (dono: "como poderíamos atraí-los sem que eles gritem tanto?"): atraído, o bicho responde com o grito de
-- corte o tempo todo (17 gritos em 95 s, 6 uapitis). O jogo tem uma chave por bicho, bCanExecuteVocalization, que ele
-- mesmo religa a cada mudança de estado: desligada a cada 0,1 s, ainda escapavam ~2 por minuto. A cada quadro, e apagando
-- também a voz pedida (Vocalization = 255), foram 0 em 2 minutos com 5 uapitis em volta. Grito de alarme (4 e 5) passa.
local mudos, mudosEm = {}, 0
local lugares = {}
local function listarMudos()
    mudos = {}
    for _, a in ipairs(FindAllOf("AnimalCharacter") or {}) do
        pcall(function()
            if not ok(a) then return end
            local esp, p = a.SpeciesTag.TagName:ToString(), a:K2_GetActorLocation()
            for _, b in pairs(lugares) do
                if b.cheio and daLista(esp, b.tipo) and LG.distancia(p, b.x, b.y) <= RAIO_M * 110 then mudos[#mudos + 1] = LG.caminho(a); return end
            end
        end)
    end
end
function M.calar()
    if not LG or os.time() - ativoEm > 5 or _G.HS3_CAMFOTO then mudos = {}; return end
    if os.time() - mudosEm >= 5 then mudosEm = os.time(); listarMudos() end
    for i = #mudos, 1, -1 do
        local a = LG.ator(mudos[i])
        if not a then table.remove(mudos, i)                    -- saiu do mundo: procurar de novo custaria caro
        else
            pcall(function()
                local b = a.AnimalBehaviourComp
                local v = b.Vocalization
                if v == 4 or v == 5 then
                    if not b.bCanExecuteVocalization then b.bCanExecuteVocalization = true end
                    return
                end
                if b.bCanExecuteVocalization then b.bCanExecuteVocalization = false end
                if v ~= 255 then b.Vocalization = 255 end
            end)
        end
    end
end

-- uma peça por passada, 1 por segundo (3 nos outros modelos); ctx = { DIR, log, nivel, so_apagar }
function M.sincronizar(ctx)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if ctx.nivel ~= nivelVisto then montados, falhou, ultima, vez, comendo, pontos, esperando, nivelVisto, imagens = {}, {}, {}, {}, {}, {}, {}, ctx.nivel, {} end
    local l = primeiraLinha(ctx.DIR .. "comedouro.txt"):sub(1, 1) == "1" and lista(ctx.DIR, ctx.nivel) or {}
    for id, m in pairs(montados) do
        if not l[id] then desmontar(id, ctx)
        elseif not l[id].cheio then                             -- o milho acabou: os grãos somem, o tambor fica
            for _, p in ipairs(pecasDe(l[id])) do if (p.milho or p.isca) and m.atores[p.nome] then LG.apagar(m.atores[p.nome]); m.atores[p.nome] = nil end end
        end
    end
    lugares = l
    if ctx.so_apagar or _G.HS3_CAMFOTO or not next(l) then return end
    local pc, pawn = LG.jogador()
    if not pc then return end
    local eu = pawn:K2_GetActorLocation()
    for id, b in pairs(l) do
        local m, falta = montados[id], nil
        local function proxima()
            for _, p in ipairs(pecasDe(b)) do
                if not (m and m.atores[p.nome]) and (b.cheio or not (p.milho or p.isca)) then return p end
            end
        end
        falta = proxima()
        if falta and not falhou[id] and LG.distancia(eu, b.x, b.y) <= PERTO then
            if not m then
                local c = medir(pawn, b)
                if c == false then falhou[id] = "torto"; ctx.log("comedouro " .. id .. ": chão inclinado demais") end
                if c then m = { chao = c, atores = {}, topo = {} }; montados[id] = m end
            end
            if m then
                for _ = 1, b.tipo == "milho" and 1 or 3 do          -- os outros têm muitas peças pequenas: 3 por segundo
                    local okP, r
                    if b.tipo == "milho" then okP, r = pcall(por, pc, b, falta, m.chao, m.topo, ctx.DIR)
                    else okP, r = pcall(porCarne, pc, pawn, b, falta, m.chao, ctx.DIR) end
                    if not okP then ctx.log("comedouro " .. id .. ", " .. falta.nome .. ": " .. tostring(r)); desmontar(id, ctx); falhou[id] = falta.nome; return end
                    m.atores[falta.nome] = r
                    falta = proxima()
                    if not falta then return end
                end
                return
            end
        end
    end
    atrair(l, eu, ctx, pawn)
end

return M
