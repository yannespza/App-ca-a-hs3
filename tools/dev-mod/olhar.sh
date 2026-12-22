# olhar.sh X Y [pitch] -> olhar.lua que vira a câmera para o ponto
cat > /mnt/user-data/outputs/pc/olhar.lua <<L
local pc = FindFirstOf("HS3PlayerController")
if not pc or not pc:IsValid() or not pc.Pawn:IsValid() then return "sem jogador" end
local l = pc.Pawn:K2_GetActorLocation()
local yaw = math.deg(math.atan($2 - l.Y, $1 - l.X))
pc:SetControlRotation({ Pitch = ${3:-0}, Yaw = yaw, Roll = 0 })
return string.format("yaw %.0f dist %.0f cm", yaw, math.sqrt(($1 - l.X)^2 + ($2 - l.Y)^2))
L
