-- Comedouro (29/12, dono: "vamos começar com 1 apenas, o tambor de grãos... para atrair uapiti e veados").
-- Testado no jogo em 29/12 (17h53, Colorado): 6 uapitis deitados a 250 m vieram na 1ª chamada. Só roda com comedouro.txt = "1" (chave em Ajustes, desligada de fábrica).
--  * comedouros_jogo.txt (o app escreve): "#versao <v> <reserva>" e, por TAB: id, x, y, z, giro, isca (0 a 100), modelo;
--  * modelos: milho (tambor de grãos: uapiti e veados), urso (tambor deitado) e lobo (carcaça presa), 29/12 21h20; porco (barril: porco-feral e queixada),
--    antilope (feno, ração, sal e água: nilgai, órix, antilocapra e carneiros) e felino (caça pendurada: lince, puma, coiote e raposa), 30/12;
--  * monta o tambor com malhas do próprio jogo, sem colisão; o jogo não guarda nada disso no save;
--  * 30/12 12h34 (dono): cada comedouro escolhe o bando mais próximo, esteja a que distância for, e traz só ele, no trote até 300 m e depois andando (31/12; conduzir.lua). O bando fica ~15 min
--    em volta e é solto; susto solta na hora, e o comedouro espera 3 min para escolher outro. Sem isca não escolhe ninguém;
--  * a chamada do jogo continua, sem som, só para a espécie e a distância do bando escolhido: acorda quem dorme e põe a simulação de
--    acordo com o caminho. A cada 30 s com a isca cheia, espaçando até 1 min no fim; para quando o bando chega.
--  * a chamada é AttractAnimalToLocation, a função do jogo com os mesmos parâmetros do chamador e da isca de cheiro
--    (EcoSimUtilsFunctionLibrary). O objeto é enfeite: quem atrai é a chamada.
local M = {}

local PROPS = "/HS3Core/Props/"
local MESA = 130                 -- altura do estrado (cm)
local PERTO = 25000              -- com você a até 250 m o chão já está carregado e é medido direto
local LONGE = 80000              -- 30/12 19h22 (dono): de 250 a 800 m monta também, com o terreno carregado só ali enquanto monta (como a barraca 3D)
local ACORDA_S, DESISTE_S, DENOVO_S = 2.5, 20, 300      -- espera do terreno; desiste; tenta de longe outra vez
local INCLINA_MAX = 60           -- diferença de altura entre os pés (cm)
local ITENS = "/HS3Weapons/Gear/"
-- etiquetas que cada modelo serve; a mãe pega as filhas (Antelope = nilgai e órix; Sheep = carneiros e aoudad; Feline = linces e puma)
local TIPOS = {
    milho = { "Animals.Types.Elk", "Animals.Types.Deer" },
    urso = { "Animals.Types.Bear" },
    lobo = { "Animals.Types.Wolf" },
    porco = { "Animals.Types.Pig", "Animals.Types.Peccary" },
    antilope = { "Animals.Types.Antelope", "Animals.Types.Pronghorn", "Animals.Types.Sheep" },
    felino = { "Animals.Types.Feline", "Animals.Types.Canine.Coyote", "Animals.Types.Fox" },
}
local ISCA = "UrineSpray/Wolf/Data/B_UrineSprayInstance_Wolf"      -- item do jogo cuja lista de espécies é copiada e trocada para chamar
local RAIO_M, CHEIO_S, FIM_S = 1500.0, 30, 60       -- RAIO_M: teto da chamada, que vai só até o bando escolhido
local COMENDO = 2000             -- a até 20 m do mesmo ponto é o mesmo lugar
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

-- 30/12 19h22 (dono, com um arbusto na frente do comedouro a 236 m): estaca de 3 m com fita laranja, para achar de longe por cima do mato.
-- Fica no canto livre de cada modelo; três pontas da fita, viradas para lados diferentes. Desliga em Ajustes ("fita" em comedouro.txt)
local ESTACA = { milho = { -135, 60 }, urso = { -165, -70 }, lobo = { -40, -185 }, porco = { 175, 25 }, antilope = { -190, 40 }, felino = { -90, 20 } }
local COM = {}                   -- modelo -> peças dele e as da estaca
for tipo, l in pairs(ESTACA) do
    local x, y, todas = l[1], l[2], {}
    for _, p in ipairs(tipo == "milho" and PECAS or CARNE[tipo].pecas) do todas[#todas + 1] = p end
    local fita = { { LOG, de = { x, y, -60 }, ate = { x + 4, y - 3, 318 }, g = 7 }, { CIL, x = x + 4, y = y - 3, z = 304, meio = true, med = { 11, 11, 12 }, laranja = true } }
    for k = 0, 2 do                                             -- cada ponta: sai do nó para fora e depois cai
        local r = math.rad(120 * k + 25)
        local function em(d, z) return { x + 4 + d * math.cos(r), y - 3 + d * math.sin(r), z } end
        local fora, desce = 17 + 5 * k, 262 - 9 * k
        fita[#fita + 1] = { CUBO, de = em(3, 304), ate = em(fora, desce + 1), g = 0.4, larg = 10, laranja = true }
        fita[#fita + 1] = { CUBO, de = em(fora, desce + 2), ate = em(fora + 4 - 3 * k, desce - 44 - 8 * k), g = 0.4, larg = 10, laranja = true }
    end
    for i, p in ipairs(fita) do p.nome, p.fita = "fita" .. i, true; todas[#todas + 1] = p end
    COM[tipo] = todas
end
local comFita = false
local function pecasDe(b) return comFita and COM[b.tipo] or b.tipo == "milho" and PECAS or CARNE[b.tipo].pecas end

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

local TROTA = 30000              -- cm: até aqui vêm no trote; dali em diante, caminhando (31/12 11h39, dono)
local function lista(DIR, nivel)
    local l = {}
    local f = io.open(DIR .. "comedouros_jogo.txt", "rb")
    if not f then return l end
    if (f:read("*l") or ""):match("^#versao%s+%S+%s+(%S+)") ~= nivel then f:close(); return l end
    for linha in f:lines() do
        local id, x, y, z, g, c, t = linha:match("^([^\t]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t([%-%d%.]+)\t(%d+)\t?(%a*)")
        if id then l[id] = { x = tonumber(x), y = tonumber(y), z = tonumber(z), giro = tonumber(g), milho = tonumber(c), cheio = tonumber(c) > 0, tipo = TIPOS[t] and t or "milho", dono = "comedouro " .. id, anda = TROTA, manso = true } end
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
    c.centro = LG.terreno(pawn, b.x, b.y, b.z + 1500)
    if not c.centro then return nil end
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
    local L = { x = b.x, y = b.y, giro = b.giro + (CARNE[b.tipo] and CARNE[b.tipo].vira or 0) }
    local e, pitch, giro, roll, x, y, z, meio
    if p.de then
        local dx, dy, dz = p.ate[1] - p.de[1], p.ate[2] - p.de[2], p.ate[3] - p.de[3]
        local n = math.sqrt(dx * dx + dy * dy + dz * dz)
        pitch, giro, roll, meio = math.deg(math.asin(dz / n)), L.giro + math.deg(math.atan(dy, dx)), p.roll or 0, 0.5
        if p.cabo then pitch, e = pitch + 90, { p.g / t[1], p.g / t[2], n / t[3] }      -- cilindro: o comprido é o Z da malha
        else e = { n / t[1], (p.larg or p.g) / t[2], p.g / t[3] } end                                -- tora: o comprido é o X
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
    if p.milho or p.sal or p.laranja then pintar(a.StaticMeshComponent, pc, DIR, p.laranja and "comedouro_fita.jpg" or p.sal and "comedouro_sal.jpg" or "comedouro_milho.jpg") end
    return LG.caminho(a)
end

local function desmontar(id, ctx)
    for _, nome in pairs((montados[id] or {}).atores or {}) do LG.apagar(nome) end
    montados[id] = nil
    ctx.log("comedouro " .. id .. " desmontado")
end

-- ------------------------------------------------------------ atração
local function daLista(tag, tipo)
    for _, t in ipairs(TIPOS[tipo]) do if tag == t or tag:sub(1, #t + 1) == t .. "." then return true end end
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

-- 29/12 17h47: o jogo fechou na primeira chamada. O UE4SS erra lista dentro de estrutura montada em tabela Lua
-- ({ GameplayTags = { ... } }): mede a tabela errada, perde a lista e estraga a pilha dele. Por isso as espécies vão no
-- objeto pronto do próprio chamador (AnimalTags), que ele copia inteiro. NUNCA montar FGameplayTagContainer no Lua.
-- A lista sai de uma cópia avulsa do item, com a espécie trocada; o item do jogo não é mexido.
local function especies(esp, pawn)
    local o, classe = achar(ISCA)
    if not o then return nil end
    local copia, certo, r = nil, 0, nil
    -- 30/12 11h05 (dono: "o boneco parece que mudou de escala" ao puxar a arma): a cópia ficava pendurada no personagem, e o jogo
    -- punha a mão da arma na pose de segurar o frasco de urina (braço 16 vezes maior). NUNCA criar item com o personagem de
    -- dono: vai no nível do mapa, dono de todos os atores. Medido no jogo às 11h11: com o personagem estraga, no nível não.
    pcall(function() copia = StaticConstructObject(StaticFindObject(classe), pawn:GetOuter()) end)
    if not ok(copia) then return nil end
    pcall(function() copia.AnimalTags.GameplayTags:ForEach(function(_, g) g:get().TagName = FName(esp); certo = certo + 1 end) end)
    if certo == 1 then pcall(function() r = copia.AnimalTags end) end
    return type(r) == "userdata" and r or nil
end

-- 30 s com o milho cheio, 45 s na metade, 1 min no fim
function M.intervalo(milho) return FIM_S - (FIM_S - CHEIO_S) * math.max(0, math.min(100, milho)) / 100 end

local CD, GR, PX = nil, nil, nil     -- conduzir.lua, grito.lua e puxar.lua
local ultima = {}           -- id -> hora do último pedido
local chamadas = {}         -- id -> quantas já fez (só as 4 primeiras vão para o registro)
local bandos = {}           -- id -> o bando que este comedouro está trazendo
local proximo = {}          -- id -> hora a partir da qual pode escolher outro
local evitar = {}           -- nome do bicho -> hora até a qual ninguém o escolhe
local lugares = {}
local travado = nil         -- true = a chamada derrubou o jogo antes; não repete

-- 30/12 11h53 (dono: "coiotes chegaram a uns 219 m e pararam"): quem atendeu a uma chamada fica preso ao lugar DELA por 4 a 5 min, e cada
-- chamada nova, mesmo de outro lugar, renova aquele destino. Por isso a chamada não repete a espécie que atendeu a outro ponto há pouco;
-- a condução não depende dela.
local SOLTA_S = 360
local pontos = {}           -- espécie -> última chamada: { x, y, em }
local function preso(esp, b)
    local p = pontos[esp]
    return p ~= nil and os.time() - p.em < SOLTA_S and (p.x - b.x) ^ 2 + (p.y - b.y) ^ 2 > COMENDO ^ 2
end

local function soltar(id, por, ctx)
    local h = bandos[id]
    if not h then return end
    bandos[id] = nil
    local agora = os.time()
    -- quem já comeu ou não veio fica 20 min em paz; o assustado, 4 min; desmontou o comedouro: livre na hora para outro
    local paz = por == "susto" and 240 or por == "desmontado" and 0 or 1200
    for _, p in ipairs(h.animais) do evitar[p.nome] = agora + paz end
    proximo[id] = agora + (por == "susto" and 180 or por == "ficou" and 120 or 30)
    ctx.log("comedouro " .. id .. ": soltou o bando (" .. por .. (h.susto and " " .. tostring(h.susto) or "") .. ")" .. (h.saiu and "; antes saíram: " .. h.saiu or ""))
end

-- a chamada do jogo, sem som. Devolve true, ou nil e o motivo ("item" = tente de novo já). Também usada por guiados.lua
function M.chamada(b, esp, raio_m, ctx, pawn, dura_s)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if travado == nil then
        travado = primeiraLinha(ctx.DIR .. "comedouro_chamando.txt") ~= ""
        if travado then ctx.log("comedouro: o jogo fechou durante a última chamada; atração desligada") end
    end
    if travado then return nil, "travado" end
    if preso(esp, b) then return nil, "preso" end
    local lib = StaticFindObject("/Script/EcoSim.Default__EcoSimUtilsFunctionLibrary")
    local tags = especies(esp, pawn)
    if not ok(lib) or not tags then return nil, "item" end
    local TRAVA = ctx.DIR .. "comedouro_chamando.txt"
    local t = io.open(TRAVA, "wb")
    if not t then return nil, "arquivo" end
    t:write("chamando"); t:close()
    local okA, e = pcall(function()
        lib:AttractAnimalToLocation({ X = b.x, Y = b.y, Z = b.z }, math.min(RAIO_M, raio_m), dura_s or 30.0, 1.0, tags, 2, 0, 0, 0.0, 0.0)
    end)
    os.remove(TRAVA)
    pontos[esp] = { x = b.x, y = b.y, em = os.time() }
    if not okA then return nil, tostring(e) end
    return true
end

-- 30/12 17h25 (dono: "tá pesando demais o jogo"): cada chamada faz o jogo carregar o item da isca do disco, no meio de um quadro (até 60 ms).
-- Quem está de pé, comendo ou andando vem só com a condução; a chamada ficou para levantar quem está deitado.
local function chamar(id, b, h, ctx, pawn)
    local dorme, longe = false, 0
    for _, p in ipairs(h.animais) do if p.deitado and not p.chegou then dorme = true end; longe = math.max(longe, p.d or 0) end
    if travado or not dorme or os.time() - (ultima[id] or 0) < M.intervalo(b.milho) or preso(h.esp, b) then return end
    ultima[id] = os.time()
    local foi, e = M.chamada(b, h.esp, longe / 100 + 5, ctx, pawn)
    if e == "item" then ultima[id] = os.time() - M.intervalo(b.milho) + 3; return end       -- item descartado na hora: já tenta de novo
    chamadas[id] = (chamadas[id] or 0) + 1
    if not foi then ctx.log("comedouro " .. id .. ": erro " .. tostring(e))
    elseif chamadas[id] <= 4 then ctx.log("comedouro " .. id .. ": chamou " .. h.esp) end
end

-- 1 vez por segundo: escolhe o bando, chama e solta
local function atrair(l, eu, ctx, pawn)
    if travado == nil then
        travado = primeiraLinha(ctx.DIR .. "comedouro_chamando.txt") ~= ""
        if travado then ctx.log("comedouro: o jogo fechou durante a última chamada; atração desligada") end
    end
    if travado then return end
    for id, h in pairs(bandos) do
        local b = l[id]
        if not b or not b.cheio or LG.distancia(eu, b.x, b.y) > ALCANCE_CHAMA then soltar(id, "desmontado", ctx)
        elseif h.fim then soltar(id, h.fim, ctx) end
    end
    local agora = os.time()
    for id, b in pairs(l) do
        if not bandos[id] and b.cheio and agora >= (proximo[id] or 0) and LG.distancia(eu, b.x, b.y) <= ALCANCE_CHAMA then
            proximo[id] = agora + 10
            for n, ate in pairs(evitar) do if ate <= agora then evitar[n] = nil end end
            for _, h in pairs(bandos) do for _, p in ipairs(h.animais) do evitar[p.nome] = agora + 5 end end      -- um bando, um comedouro
            local h = CD.escolher(b, function(esp) return daLista(esp, b.tipo) end, evitar)
            if h then h.avisa, h.log = true, ctx.log; bandos[id] = h; ctx.log(string.format("comedouro %s: bando de %d (%s) a %.0f m", id, #h.animais, h.esp, h.d / 100)) end
            break                                               -- uma escolha por passada
        end
    end
    for id, h in pairs(bandos) do chamar(id, l[id], h, ctx, pawn) end
end

-- 30/12 23h07 (dono: "e caso os comedouros continuassem chamando bandos próximos a ele mesmo eu estando longe?"). Testado no jogo: a chamada
-- mexe com o bicho que só existe na simulação. O app vê onde cada um anda e escreve quem chamar em comedouros_longe.txt (comedouros.py):
-- "#versao <v> <mapa>" e, por linha, id do comedouro, espécie, raio em m e, enquanto o bando não chega, onde ele está e os números dos
-- bichos: esses são trazidos (puxar.lua). Fora isso só se chama: nada é criado nem conduzido.
-- Uma chamada de 5 min no lugar de dez de 30 s: o ritmo dos bichos é o mesmo (30/12 8h38) e cada chamada custa até 60 ms de um quadro.
local LONGE_DURA, LONGE_CADA, LONGE_ENTRE = 300, 240, 15
local longeFez, longeEm, longeErros = {}, 0, 0        -- "id espécie" -> hora da última chamada; hora da última de todas
local function chamarLonge(l, eu, ctx, pawn)
    if travado or longeErros >= 5 or os.time() - longeEm < LONGE_ENTRE then return end
    local f = io.open(ctx.DIR .. "comedouros_longe.txt", "rb")
    if not f then return end
    local nv = (f:read("*l") or ""):match("^#versao%s+%S+%s+(%S+)")
    if nv == ctx.nivel then
        local meu, achou = PX and PX.qual(), false
        local linhas = {}
        for linha in f:lines() do linhas[#linhas + 1] = linha; if meu and linha:sub(1, #meu + 1) == meu .. "\t" then achou = true end end
        if meu and not achou then PX.parar("acabou") end          -- o app deu a visita por encerrada
        for _, linha in ipairs(linhas) do
            local id, esp, raio = linha:match("^([^\t]+)\t([%w%._]+)\t(%d+)")
            local b, k = id and l[id], id and id .. " " .. esp
            local hx, hy, quem = linha:match("^[^\t]+\t[^\t]+\t%d+\t([%-%d]+)\t([%-%d]+)\t([%-%d,]+)")
            if hx and b and b.cheio and PX and not PX.andando() then
                local ids = {}
                for i in quem:gmatch("%-?%d+") do ids[i] = true end
                PX.pedir(ctx, id, b, esp, tonumber(hx), tonumber(hy), ids)
            end
            local perto = false
            for _, h in pairs(bandos) do if h.esp == esp then perto = true end end       -- o comedouro perto de você tem a vez
            if b and b.cheio and not perto and LG.distancia(eu, b.x, b.y) > ALCANCE_CHAMA and os.time() - (longeFez[k] or 0) >= LONGE_CADA then
                local foi, e = M.chamada(b, esp, tonumber(raio), ctx, pawn, LONGE_DURA)
                longeEm = os.time()
                if foi then
                    if not longeFez[k] then ctx.log("comedouro " .. id .. ": chamou de longe " .. esp) end
                    longeFez[k], longeErros = longeEm, 0
                elseif e == "item" then longeEm = longeEm - LONGE_ENTRE + 3
                elseif e == "preso" then longeFez[k] = longeEm - LONGE_CADA + 60
                else longeErros = longeErros + 1; ctx.log("comedouro " .. id .. ": de longe, erro " .. tostring(e)) end
                break
            end
        end
    end
    f:close()
end

-- monta a próxima peça que falta. Devolve true se ainda faltam outras
local function porUma(id, b, ctx, pc, pawn)
    local m, falta = montados[id], nil
    local function proxima()
        for _, p in ipairs(pecasDe(b)) do
            if not (m and m.atores[p.nome]) and (b.cheio or not (p.milho or p.isca)) then return p end
        end
    end
    falta = m and proxima()
    if not falta then return false end
    local okP, r
    if b.tipo == "milho" and not falta.fita then okP, r = pcall(por, pc, b, falta, m.chao, m.topo, ctx.DIR)
    else okP, r = pcall(porCarne, pc, pawn, b, falta, m.chao, ctx.DIR) end
    if not okP then ctx.log("comedouro " .. id .. ", " .. falta.nome .. ": " .. tostring(r)); desmontar(id, ctx); falhou[id] = falta.nome; return false end
    m.atores[falta.nome] = r
    return proxima() ~= nil
end

-- 31/12 10h32: na foto da câmera virada para ele, o comedouro não aparecia: só era montado com o caçador a até 800 m, e o jogo tinha sido
-- reaberto. A câmera chama isto com o lugar já acordado, uma peça por vez; true = não falta mais nada (ou não dá para montar).
function M.paraFoto(ctx, x, y)
    for id, b in pairs(lugares) do
        if (b.x - x) ^ 2 + (b.y - y) ^ 2 < 100 ^ 2 then
            if falhou[id] then return true end
            local pc, pawn = LG.jogador()
            if not pc then return false end
            if not montados[id] then
                local c = medir(pawn, b)
                if c == nil then return false end
                if c == false then falhou[id] = "torto"; return true end
                montados[id] = { chao = c, atores = {}, topo = {} }
            end
            return not porUma(id, b, ctx, pc, pawn)
        end
    end
    return true
end

-- o carregador de terreno de um comedouro longe: um por vez, só enquanto monta
local acordado = nil        -- { id, nome (ator), t0 }
local tentou = {}           -- id -> hora em que o terreno não carregou
local function dormir()
    if acordado then LG.apagar(acordado.nome) end
    acordado = nil
end
-- o chão de b já pode ser medido? De perto, sempre; de longe, só com o terreno carregado ali
local function podeMedir(id, b, eu, pc, ctx)
    if LG.distancia(eu, b.x, b.y) <= PERTO then return true end
    if acordado and acordado.id == id then
        local dt = os.clock() - acordado.t0
        if dt > DESISTE_S and not montados[id] then
            dormir(); tentou[id] = os.time()
            ctx.log("comedouro " .. id .. ": o terreno de longe não carregou; monta quando você chegar perto")
            return false
        end
        return dt >= ACORDA_S
    end
    if acordado or os.time() - (tentou[id] or 0) < DENOVO_S then return false end
    local okA, nome = pcall(LG.acordar, pc, b.x, b.y, b.z)
    if okA then acordado = { id = id, nome = nome, t0 = os.clock() } else tentou[id] = os.time(); ctx.log("comedouro " .. id .. ": " .. tostring(nome)) end
    return false
end

function M.enquadrar(x, y, lugar_) return PX ~= nil and PX.enquadrar(x, y, lugar_) end

-- a cada quadro (main.lua)
local passoEm = 0
local fila = nil            -- as outras peças deste segundo: uma por vez, para não pesar num quadro só
function M.calar()
    if fila and os.clock() - fila.em >= 0.3 then
        local f, pc, pawn = fila, LG.jogador()
        fila = nil
        if pc and montados[f.id] and lugares[f.id] and not falhou[f.id] and porUma(f.id, lugares[f.id], f.ctx, pc, pawn) and f.n > 1 then
            fila = { id = f.id, ctx = f.ctx, n = f.n - 1, em = os.clock() }
        end
    end
    if GR then GR.limpar() end
    if PX then PX.quadro() end
    if not next(bandos) then return end
    local anda = os.clock() - passoEm >= 0.2
    if anda then passoEm = os.clock() end
    for id, h in pairs(bandos) do
        if anda and not h.fim and lugares[id] then h.fim = CD.passo(h, lugares[id]) end
        if not h.fim then CD.quadro(h, false, lugares[id]) end
        if h.grita then
            local nome, ok, r = h.grita, false, nil
            h.grita = nil
            local a, _, pawn = LG.ator(nome), LG.jogador()
            if a and pawn and GR then
                local l = pawn:K2_GetActorLocation()
                ok, r = pcall(function() return GR.dar(a, h.esp, LG.distancia(a:K2_GetActorLocation(), l.X, l.Y), h.gritou) end)
                local okS, s = pcall(function() return GR.sinal(a, h.gritou) end)
                if h.log and h.gritou == 1 and (not okS or s ~= true) then h.log("comedouro " .. id .. ": sinal do grito não apareceu (" .. tostring(s) .. ")") end
            end
            if h.log and (h.gritou == 1 or not ok or r ~= true) then h.log("comedouro " .. id .. ": grito " .. h.gritou .. (ok and r == true and " tocado" or " não saiu (" .. tostring(r) .. ")")) end
        end
    end
end

-- uma peça por passada, 1 por segundo (3 nos outros modelos); ctx = { DIR, log, nivel, so_apagar }
function M.sincronizar(ctx)
    if not LG then LG = ctx.LG or assert(loadfile(ctx.DIR .. "Scripts\\lugar.lua"))() end
    if not GR then GR = ctx.GR or assert(loadfile(ctx.DIR .. "Scripts\\grito.lua"))(); GR.usar(LG) end
    if not CD then CD = ctx.CD or assert(loadfile(ctx.DIR .. "Scripts\\conduzir.lua"))(); CD.usar(LG) end
    if not PX then PX = ctx.PX or assert(loadfile(ctx.DIR .. "Scripts\\puxar.lua"))(); PX.usar(LG, CD) end
    if ctx.so_apagar or ctx.nivel ~= nivelVisto then PX.parar("viagem") end
    if ctx.nivel ~= nivelVisto then montados, falhou, ultima, bandos, proximo, evitar, pontos, nivelVisto, imagens, acordado, tentou, longeFez = {}, {}, {}, {}, {}, {}, {}, ctx.nivel, {}, nil, {}, {} end
    local chave = primeiraLinha(ctx.DIR .. "comedouro.txt")
    local l = chave:sub(1, 1) == "1" and lista(ctx.DIR, ctx.nivel) or {}
    comFita = chave:find("fita", 1, true) ~= nil
    for id, m in pairs(montados) do
        if not l[id] then desmontar(id, ctx)
        elseif not l[id].cheio then                             -- o milho acabou: os grãos somem, o tambor fica
            for _, p in ipairs(pecasDe(l[id])) do if (p.milho or p.isca) and m.atores[p.nome] then LG.apagar(m.atores[p.nome]); m.atores[p.nome] = nil end end
        end
        if not comFita and montados[id] and m.atores.fita1 then
            for nome, ator in pairs(m.atores) do if nome:sub(1, 4) == "fita" then LG.apagar(ator); m.atores[nome] = nil end end
        end
    end
    lugares = l
    if acordado and (ctx.so_apagar or _G.HS3_CAMFOTO or not l[acordado.id] or falhou[acordado.id]) then dormir() end
    if not next(l) then PX.parar("sem comedouro") end
    if not next(l) or ctx.so_apagar then bandos = {} end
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
        if not falta and acordado and acordado.id == id then dormir() end      -- pronto: o terreno de lá pode descansar
        if falta and not falhou[id] and LG.distancia(eu, b.x, b.y) <= LONGE and podeMedir(id, b, eu, pc, ctx) then
            if not m then
                local c = medir(pawn, b)
                if c == false then falhou[id] = "torto"; ctx.log("comedouro " .. id .. ": chão inclinado demais") end
                if c then m = { chao = c, atores = {}, topo = {} }; montados[id] = m end
            end
            if m then
                -- os outros têm muitas peças pequenas: 3 por segundo, separadas (M.calar)
                if porUma(id, b, ctx, pc, pawn) and b.tipo ~= "milho" then fila = { id = id, ctx = ctx, n = 2, em = os.clock() } end
                return
            end
        end
    end
    atrair(l, eu, ctx, pawn)
    chamarLonge(l, eu, ctx, pawn)
end

return M
