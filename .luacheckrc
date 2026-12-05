-- Checagem do Lua do mod (04/12/2026). Roda antes de cada versão (CI): a versão não sai se der erro.
-- Pega principalmente "função/variável usada que não existe" (ex.: função local usada antes de ser declarada,
-- que vira global nil e já causou 3 bugs). Avisos de estilo ficam desligados.
std = "lua54"
allow_defined_top = true
max_line_length = false
-- funções que o UE4SS põe no Lua
read_globals = {
    "RegisterKeyBind", "Key", "ModifierKey", "FindFirstOf", "FindAllOf", "StaticFindObject", "StaticConstructObject",
    "ExecuteInGameThread", "ExecuteWithDelay", "ExecuteAsync", "LoopAsync", "LoopInGameThreadWithDelay",
    "ExecuteInGameThreadWithDelay", "CancelDelayedAction", "RegisterHook", "UnregisterHook", "NotifyOnNewObject",
    "RegisterCustomEvent", "RegisterConsoleCommandHandler", "FName", "FText", "FString", "CreateInvalidObject",
    "LoadAsset", "IterateGameDirectories", "ModRef", "UEHelpers", "print",
}
-- globais do próprio mod (main.lua cria, os outros scripts usam)
globals = { "HS3", "FindFirstOf" }
ignore = {
    "211", "212", "213",   -- variável, argumento ou laço sem uso
    "311", "312",          -- valor atribuído e não usado
    "421", "422", "423", "431", "432", "433",  -- nome repetido em escopo de dentro
    "542",                 -- if vazio
    "611", "612", "613", "614", "631",  -- espaços e tamanho de linha
}
files["ue4ss_kit"] = { only = {} }
