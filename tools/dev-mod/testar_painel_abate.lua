local M = dofile(HS3.dir .. "dev\\painel_abate.lua")
_G.HS3_PAINEL_MOD = M
M.abrir({ DIR = HS3.dir, log = HS3.log, teste = true }, 999001)
return "pedido"
