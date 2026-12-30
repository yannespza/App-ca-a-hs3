"""Comandos do cão por voz (09/12, pedido do usuário). Desligado de fábrica (Ajustes › "Comandos do cão por voz").

Com o jogo na frente e numa reserva: segure a tecla da voz (N de fábrica; dá para trocar nos Ajustes desde 10/12), espere o bipe e fale a ordem
("vem", "fica", "vai lá", "cheira isso"...) ou assobie. Ao soltar, o app manda o comando pelo mesmo caminho dos
botões do cão (comando_cao). A tecla fica no app, não no mod: mudar isto não pede reabrir o jogo.

- Palavras: o reconhecedor de fala do próprio Windows (Windows.Media.SpeechRecognition, idioma pt-BR, offline), com uma
  lista fechada de frases. Roda num PowerShell escondido (o Python do app não fala com o WinRT); nada é baixado.
- Assobio: o app grava o microfone enquanto a tecla está apertada (winmm, pela biblioteca padrão) e procura um som
  fino e constante (tom puro de 700 a 3.200 Hz por pelo menos ~0,3 s). Assobio = "vem".
- Nada é gravado em disco nem sai do PC.
"""
import array
import json
import math
import os
import re
import subprocess
import threading
import time
import unicodedata

# ---------------------------------------------------------------- frases (parte que roda em qualquer sistema)
# Ação = o que vai para comando_cao({"acao": ...}). "mira" = ir até onde você está mirando.
# 09/12 (usuário: "comandos de voz para cada tipo de raça; o mod reconhece qual cão está comigo"): palavras da base
# valem para todo cão; o comando especial de cada tipo (Companions/Types/AS_*Commands do jogo) tem as suas palavras.
FRASES_BASE = {
    "vem": "Callback", "vem cá": "Callback", "vem aqui": "Callback", "aqui": "Callback", "volta": "Callback",
    "junto": "Heel", "do meu lado": "Heel",
    "fica": "Stay", "parado": "Stay", "espera": "Stay",
    # 10/12 20h22 (usuário: "muitas vezes que falo VEM ele dá o comando Lá"): "vai" e "lá" sozinhos saíram; "vem" curto
    # era ouvido como "vai". Mandar o cão para longe pede as duas palavras.
    "vai lá": "mira", "vai ali": "mira",
    # 09/12 21h (sonda no jogo): o EXAMINE da roda do jogo é o comando Follow: o cão procura na região, mesmo sem rastro
    "examina": "Follow", "examinar": "Follow", "examina aí": "Follow", "examina a área": "Follow", "examina tudo": "Follow",
    "cheira": "Trail", "cheira isso": "Trail", "rastreia": "Trail", "rastro": "Trail",
    "muito bem": "Treat", "bom garoto": "Treat", "boa garota": "Treat", "isso aí": "Treat",
}
# Tipo do cão = 3ª parte da raça lida pelo mod (state.json › cao.raca, ex.: Companion.Type.Bayer.CoonHound.b)
TIPOS = {
    "Retriever": {"nome": "busca (Labrador)", "acao": "Retrieve",
                  "frases": ["busca", "traz", "pega", "busca ele", "traz aqui"]},
    "Bayer": {"nome": "acuar (Coonhound, Foxhound)", "acao": "Baying",                  # usuário: "PEGA ou PEGA PEGA"
              "frases": ["pega", "pega pega", "pega pega pega", "pega ele", "pega lá", "acua", "acuar"]},
    "BloodHound": {"nome": "rastrear sangue (Bávaro)", "acao": "Trail",
                   "frases": ["cheira", "cheira isso", "rastreia", "rastro", "procura", "procura o sangue"]},
    "Pointer": {"nome": "procurar e apontar (Braco)", "acao": "Search",
                "frases": ["procura", "procura aí", "aponta", "acha", "acha ele"]},
    # 09/12 21h34 (usuário): na roda do jogo o comando da Beagle aparece como PERSEGUIR
    "Beagler": {"nome": "perseguir (Beagle)", "acao": "Beagle",
                "frases": ["persegue", "perseguir", "persegue ele", "corre atrás", "toca", "toca a caça", "levanta", "levanta a caça", "espanta"]},
}
# 09/12: o que cada tipo faz no jogo (cartões da aba Cães)
FUNCAO = {"Retriever": "Busca: traz a caça abatida, inclusive aves na água.",
          "Bayer": "Acuar: persegue o bicho e o encurrala, latindo, até você chegar.",
          "BloodHound": "Rastreio de sangue: segue o rastro do animal ferido até onde ele caiu.",
          "Pointer": "Procura e aponta: acha a caça escondida e fica parado apontando para ela.",
          "Beagler": "Perseguir: levanta o bicho da moita e o conduz na sua direção."}
# Sem o tipo (cão desconhecido): como antes da atualização de 9/12
SEM_TIPO = {"busca": "Retrieve", "traz": "Retrieve", "pega": "Retrieve", "procura": "Trail"}
# Comandos que vierem em atualizações futuras: palavras pelo nome provável em português (CAO_NOMES_PROVAVEIS do app)
VERBOS_NOVOS = {"Amarrar (apontar a caça)": ["amarra"], "Vigiar": ["vigia"], "Quieto": ["quieto"], "Senta": ["senta"],
                "Deita": ["deita"], "Latir": ["late"], "Farejar": ["fareja"], "Segurar": ["segura"], "Soltar": ["solta"],
                "Firme": ["firme"]}

NOMES = {"Callback": "Vem", "Heel": "Junto", "Stay": "Fica", "mira": "Vai lá (onde você mira)", "Trail": "Rastrear",
         "Retrieve": "Traz", "Treat": "Carinho", "Follow": "Examinar (procura na região)", "assobio": "Vem (assobio)", "Baying": "Acuar",
         "Search": "Procurar e apontar", "Beagle": "Perseguir (tocar a caça)"}


def tipo_do_cao(raca):
    """'Companion.Type.Bayer.CoonHound.b' → 'Bayer'. None se não for um tipo conhecido."""
    partes = str(raca or "").split(".")
    t = partes[2] if len(partes) > 2 and partes[0] == "Companion" and partes[1] == "Type" else None
    return t if t in TIPOS else None


def normalizar(txt):
    t = unicodedata.normalize("NFD", str(txt or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()


def montar_frases(comandos_jogo=(), nomes_provaveis=None, tipo=None):
    """{frase: ação} para o cão em campo: base + o comando especial do tipo dele (o especial ganha das palavras da
    base, ex.: "pega" no Coonhound é acuar). Comandos do jogo que o app ainda não conhece ganham palavras pelo nome."""
    frases = dict(FRASES_BASE)
    # 09/12: até 3 cães; com raças diferentes valem os especiais de todas (em conflito, a ordem abaixo decide:
    # "pega" fica com acuar quando há Coonhound/Foxhound, "procura" com o Braco)
    tipos = [tipo] if isinstance(tipo, str) else [x for x in (tipo or []) if x]
    tipos = [x for x in ("Retriever", "BloodHound", "Beagler", "Pointer", "Bayer") if x in tipos]
    if tipos:
        for x in tipos:
            for f in TIPOS[x]["frases"]:
                frases[f] = TIPOS[x]["acao"]
    else:
        frases.update(SEM_TIPO)
    usados = set(frases)
    conhecidos = {"Callback", "Heel", "Stay", "Retrieve", "Trail", "Treat", "GotoLocation", "GoToLocation", "Follow",
                  "Baying", "Search", "Beagle"}
    for cmd in sorted(set(comandos_jogo or ())):
        if cmd in conhecidos:
            continue
        nome = (nomes_provaveis or {}).get(cmd)
        for f in VERBOS_NOVOS.get(nome, []):
            if f not in usados:
                frases[f] = cmd
                usados.add(f)
    return frases


STATUS_VOZ = {"AudioQualityFailure": "o som chegou ruim: confira o microfone escolhido no Windows",
              "MicrophoneUnavailable": "o Windows não achou o microfone (ou o app não tem permissão de usar)",
              "UserCanceled": "a escuta foi cortada antes do fim", "TimeoutExceeded": "demorou demais para falar depois do bipe",
              "PauseLimitExceeded": "pausa longa no meio da frase", "NetworkFailure": "o Windows quis usar a internet",
              "TopicLanguageNotSupported": "o português não está instalado para a fala",
              "GrammarLanguageMismatch": "idioma da lista diferente do da fala", "GrammarCompilationFailure": "a lista de palavras não compilou",
              "Unknown": "erro desconhecido do Windows"}


CERTEZA_OK = ("High", "Medium", "Low")   # o Windows marca Rejected quando não casa com a lista
# 10/12: com certeza baixa (Low) o Windows confunde palavras curtas; mandar o cão para longe só com certeza boa
SO_COM_CERTEZA = ("mira",)


def certeza_basta(confianca, acao):
    """A certeza do Windows basta para esta ação? Low vale para tudo, menos para mandar o cão longe."""
    if confianca not in CERTEZA_OK:
        return False
    return not (confianca == "Low" and acao in SO_COM_CERTEZA)


def motivo_voz(resp, texto, segurou_s):
    """Por que a fala não virou comando (09/12 20h13: o usuário só via "não entendi")."""
    if resp is None:
        return " (o Windows não respondeu a tempo" + ("; segure o N um pouco mais depois de falar)" if segurou_s < 1.2 else ")")
    if resp.get("tipo") == "nada":
        m = str(resp.get("msg") or "")
        if "0x80045509" in m or "privacy" in m.lower() or "privacidade" in m.lower():
            return " (o Windows bloqueou: Configurações › Privacidade › Fala, ligue o reconhecimento de fala)"
        if "0x80070005" in m or "acesso negado" in m.lower() or "access is denied" in m.lower():
            return " (o Windows não deixou usar o microfone: Configurações › Privacidade › Microfone, ligue para apps da área de trabalho)"
        return f" (erro do Windows: {m[:120]})" if m else " (o Windows não ouviu nada)"
    st = resp.get("status") or ""
    if st and st != "Success":
        return f" ({STATUS_VOZ.get(st, st)})"
    if not texto:
        return " (o Windows não ouviu nenhuma palavra da lista: fale mais perto do microfone, logo depois do bipe)"
    if resp.get("confianca") not in CERTEZA_OK:
        return f" (ouvi \"{texto}\", mas sem certeza: fale mais claro)"
    if resp.get("confianca") == "Low":
        return f" (achei que foi \"{texto}\", mas sem certeza; para mandar o cão longe preciso ouvir claro)"
    return f" (ouvi \"{texto}\", que não é comando)"


def palavras_por_acao(frases):
    """Para mostrar nos Ajustes: {ação: [frases]}."""
    saida = {}
    for f, a in sorted(frases.items()):
        saida.setdefault(a, []).append(f)
    return saida


def acao_da_frase(texto, frases):
    """Texto reconhecido → ação. Aceita a frase exata ou a mais longa contida no texto (sem acento, minúsculas)."""
    t = normalizar(texto)
    if not t:
        return None
    norm = {normalizar(f): a for f, a in frases.items()}
    if t in norm:
        return norm[t]
    achadas = [f for f in norm if re.search(r"(^| )" + re.escape(f) + r"( |$)", t)]
    return norm[max(achadas, key=len)] if achadas else None


# ---------------------------------------------------------------- assobio
class Assobio:
    """Procura um tom puro e constante (assobio) em blocos de amostras de 16 bits a 16 kHz.
    Cada quadro (32 ms): volume acima do limiar, frequência pelas passagens por zero entre 700 e 3.200 Hz e a
    autocorrelação no período dessa frequência alta (tom puro; fala e chiado dão baixa). ~0,3 s seguidos = assobio."""
    TAXA, QUADRO = 16000, 512
    FMIN, FMAX = 700, 3200

    def __init__(self, limiar_rms=500, quadros=9, autocorr=0.6, variacao=0.12):
        self.limiar, self.quadros, self.autocorr, self.variacao = limiar_rms, quadros, autocorr, variacao
        self.sobra = array.array("h")
        self.seguidos = []
        self.achou = False

    def _quadro(self, q):
        n = len(q)
        rms = math.sqrt(sum(v * v for v in q) / n)
        if rms < self.limiar:
            return None
        cruz = sum(1 for i in range(1, n) if (q[i - 1] < 0) != (q[i] < 0))
        f = cruz * self.TAXA / (2.0 * n)
        if not self.FMIN <= f <= self.FMAX:
            return None
        lag = int(round(self.TAXA / f))
        if lag <= 0 or lag >= n // 2:
            return None
        a = q[:n - lag]
        b = q[lag:]
        num = sum(x * y for x, y in zip(a, b))
        den = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b)) or 1.0
        return f if num / den >= self.autocorr else None

    def alimentar(self, amostras):
        """Recebe array('h') ou lista de inteiros. Devolve True quando reconhece o assobio (e continua True)."""
        self.sobra.extend(amostras)
        while len(self.sobra) >= self.QUADRO and not self.achou:
            q = self.sobra[:self.QUADRO]
            del self.sobra[:self.QUADRO]
            f = self._quadro(q)
            if f is None:
                self.seguidos = []
                continue
            self.seguidos.append(f)
            if len(self.seguidos) >= self.quadros:
                ult = self.seguidos[-self.quadros:]
                media = sum(ult) / len(ult)
                if (max(ult) - min(ult)) / media <= self.variacao * 2:
                    self.achou = True
        if len(self.sobra) > self.QUADRO * 4:
            del self.sobra[:-self.QUADRO]
        return self.achou


# ---------------------------------------------------------------- PowerShell com o reconhecedor do Windows
SCRIPT_PS = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
$pasta = $args[0]
function Sai($o) { [Console]::Out.WriteLine(($o | ConvertTo-Json -Compress)); [Console]::Out.Flush() }
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Media.SpeechRecognition.SpeechRecognizer, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Media.SpeechRecognition.SpeechRecognitionListConstraint, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Media.SpeechRecognition.SpeechRecognitionCompilationResult, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Media.SpeechRecognition.SpeechRecognitionResult, Windows.Foundation, ContentType = WindowsRuntime]
  $null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
} catch { Sai @{ tipo = 'erro'; etapa = 'carregar'; msg = "$_" }; exit 1 }
$metodo = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } |
  Select-Object -First 1
function Tarefa($op, [Type]$tipo) { $metodo.MakeGenericMethod($tipo).Invoke($null, @($op)) }
function Cancela($op) {
  try { $op.Cancel(); return 'direto' } catch { }
  try { [Windows.Foundation.IAsyncInfo, Windows.Foundation, ContentType = WindowsRuntime].GetMethod('Cancel').Invoke($op.PSObject.BaseObject, $null); return 'interface' } catch { return "falhou: $_" }
}
function Idiomas {
  try { ([Windows.Media.SpeechRecognition.SpeechRecognizer]::SupportedGrammarLanguages | ForEach-Object { $_.LanguageTag }) -join ',' } catch { '' }
}
# 09/12 20h (erro no PC do usuário: "[System.__ComObject] não contém um método denominado 'Add'"): a lista de
# restrições do reconhecedor chega ao PowerShell 5.1 como objeto COM sem métodos; o Add é chamado pela interface
# (IList/ICollection do tipo declarado da propriedade), com o jeito direto como primeira tentativa.
$script:jeito = ''
function ContaRestricoes($r) {
  try { return [int]$r.Constraints.Count } catch { }
  try {
    $prop = [Windows.Media.SpeechRecognition.SpeechRecognizer].GetProperty('Constraints')
    $col = $prop.GetValue($r.PSObject.BaseObject, $null)
    $c = @($prop.PropertyType) + $prop.PropertyType.GetInterfaces() | ForEach-Object { $_.GetProperty('Count'); $_.GetProperty('Size') } |
      Where-Object { $_ } | Select-Object -First 1
    if ($c) { return [int]$c.GetValue($col, $null) }
  } catch { }
  return -1
}
function PoeRestricao($r, $lista) {
  $falhas = @()
  try { $r.Constraints.Add($lista); $script:jeito = 'direto'; return } catch { $falhas += "direto: $($_.Exception.Message)" }
  $rb = $r.PSObject.BaseObject; $lb = $lista.PSObject.BaseObject
  try {
    $prop = [Windows.Media.SpeechRecognition.SpeechRecognizer].GetProperty('Constraints')
    $col = $prop.GetValue($rb, $null)
    $add = @($prop.PropertyType) + $prop.PropertyType.GetInterfaces() | ForEach-Object { $_.GetMethod('Add'); $_.GetMethod('Append') } |
      Where-Object { $_ -and $_.GetParameters().Count -eq 1 } | Select-Object -First 1
    if (-not $add) { throw "a interface da lista ($($prop.PropertyType.Name)) não tem Add" }
    $null = $add.Invoke($col, [object[]]@(, $lb)); $script:jeito = 'interface'; return
  } catch { $m = "$_"; if ($_.Exception.InnerException) { $m = $_.Exception.InnerException.Message }; $falhas += "interface: $m" }
  try {
    $ti = [Windows.Media.SpeechRecognition.ISpeechRecognitionConstraint, Windows.Foundation, ContentType = WindowsRuntime]
    $tc = [System.Collections.Generic.ICollection`1].MakeGenericType($ti)
    $null = $tc.GetMethod('Add').Invoke($rb.Constraints, [object[]]@(, $lb)); $script:jeito = 'ICollection'; return
  } catch { $m = "$_"; if ($_.Exception.InnerException) { $m = $_.Exception.InnerException.Message }; $falhas += "ICollection: $m" }
  throw ($falhas -join ' | ')
}
function Montar {
  $passo = 'ler as frases'
  try {
    $frases = Get-Content -Raw -Encoding UTF8 (Join-Path $pasta 'voz_cao_frases.json') | ConvertFrom-Json
    $passo = 'idioma pt-BR'
    $lang = [Windows.Globalization.Language]::new('pt-BR')
    $passo = 'criar o reconhecedor'
    $r = [Windows.Media.SpeechRecognition.SpeechRecognizer]::new($lang)
    $passo = 'criar a lista de frases'
    $lista = [Windows.Media.SpeechRecognition.SpeechRecognitionListConstraint]::new([string[]]$frases)
    $passo = 'pôr a lista no reconhecedor'
    PoeRestricao $r $lista | Out-Null
    $passo = 'tempos de silêncio'
    # 09/12 20h35: no PC do usuário a escuta durava 23 s com o som do jogo/ruído no microfone (o Windows esperava o
    # silêncio para fechar a frase). BabbleTimeout = quanto tempo aceita só barulho antes de desistir (padrão: sem fim).
    $script:tempos = @()
    $to = $r.Timeouts
    foreach ($par in @(@('InitialSilenceTimeout', [TimeSpan]::FromSeconds(3)), @('EndSilenceTimeout', [TimeSpan]::FromMilliseconds(500)),
                       @('BabbleTimeout', [TimeSpan]::FromSeconds(4)))) {
      try { $to.($par[0]) = $par[1]; $script:tempos += $par[0] } catch {
        try {
          $tt = [Windows.Media.SpeechRecognition.SpeechRecognizerTimeouts, Windows.Foundation, ContentType = WindowsRuntime]
          $tt.GetProperty($par[0]).SetValue($to.PSObject.BaseObject, $par[1], $null); $script:tempos += $par[0] + '*'
        } catch { }
      }
    }
    $passo = 'compilar a lista'
    $t = Tarefa ($r.CompileConstraintsAsync()) ([Windows.Media.SpeechRecognition.SpeechRecognitionCompilationResult])
    $t.Wait()
    $st = $t.Result.Status.ToString()
    if ($st -ne 'Success') { throw "lista de frases recusada: $st" }
    return $r
  } catch {
    $m = "$_"; if ($_.Exception.InnerException) { $m = $_.Exception.InnerException.Message }
    throw "[$passo] $m"
  }
}
$rec = $null
try { $rec = Montar; Sai @{ tipo = 'pronto'; idioma = $rec.CurrentLanguage.LanguageTag; jeito = $script:jeito; restricoes = (ContaRestricoes $rec); tempos = ($script:tempos -join ','); apartamento = [Threading.Thread]::CurrentThread.ApartmentState.ToString() } }
catch { Sai @{ tipo = 'erro'; etapa = 'montar'; msg = "$_"; idiomas = (Idiomas) } }
while ($true) {
  $linha = [Console]::In.ReadLine()
  if ($linha -eq $null -or $linha -eq 'sair') { break }
  if ($linha -eq 'frases' -or $linha -eq 'renovar') {
    try { if ($rec) { $rec.Dispose() }; $rec = Montar; Sai @{ tipo = 'pronto'; idioma = $rec.CurrentLanguage.LanguageTag; jeito = $script:jeito; restricoes = (ContaRestricoes $rec); tempos = ($script:tempos -join ',') } }
    catch { $rec = $null; Sai @{ tipo = 'erro'; etapa = 'montar'; msg = "$_"; idiomas = (Idiomas) } }
    continue
  }
  if ($linha.StartsWith('ouvir2')) {
    # 09/12 20h23: a escuta normal não voltava nunca no PC do usuário; aqui sem AsTask, olhando o estado da operação
    $id = $linha.Substring(6).Trim()
    if (-not $rec) { Sai @{ tipo = 'erro'; id = $id; etapa = 'ouvir'; msg = 'reconhecedor não montado' }; continue }
    $parar = Join-Path $pasta "voz_cao_parar_$id.flag"
    Remove-Item -LiteralPath $parar -ErrorAction SilentlyContinue
    try {
      $t0 = Get-Date
      $op = $rec.RecognizeAsync()
      $info = [Windows.Foundation.IAsyncInfo, Windows.Foundation, ContentType = WindowsRuntime]
      $pst = $info.GetProperty('Status')
      $st = $pst.GetValue($op, $null).ToString()
      Sai @{ tipo = 'escutando'; id = $id; estado = $st }
      while ($st -eq 'Started') {
        Start-Sleep -Milliseconds 50
        if (Test-Path -LiteralPath $parar) { $null = Cancela $op; Remove-Item -LiteralPath $parar -ErrorAction SilentlyContinue }
        $st = $pst.GetValue($op, $null).ToString()
      }
      if ($st -ne 'Completed') {
        $ec = ''; try { $ec = $info.GetProperty('ErrorCode').GetValue($op, $null).Message } catch { }
        Sai @{ tipo = 'nada'; id = $id; msg = "escuta terminou como $st $ec"; ms = [int]((Get-Date) - $t0).TotalMilliseconds }; continue
      }
      $tr = [Windows.Foundation.IAsyncOperation`1].MakeGenericType([Windows.Media.SpeechRecognition.SpeechRecognitionResult])
      $res = $tr.GetMethod('GetResults').Invoke($op, $null)
      Sai @{ tipo = 'ouviu'; id = $id; texto = $res.Text; confianca = $res.Confidence.ToString(); status = $res.Status.ToString(); ms = [int]((Get-Date) - $t0).TotalMilliseconds }
    } catch {
      $m = "$_"; if ($_.Exception.InnerException) { $m = $_.Exception.InnerException.Message }
      Sai @{ tipo = 'nada'; id = $id; msg = $m }
    }
    try { if ($rec) { $rec.Dispose() }; $rec = Montar; Sai @{ tipo = 'renovado' } }
    catch { $rec = $null; Sai @{ tipo = 'erro'; etapa = 'montar'; msg = "$_"; idiomas = (Idiomas) } }
    continue
  }
  if ($linha.StartsWith('ouvir')) {
    $id = $linha.Substring(5).Trim()
    if (-not $rec) { Sai @{ tipo = 'erro'; id = $id; etapa = 'ouvir'; msg = 'reconhecedor não montado' }; continue }
    $parar = Join-Path $pasta "voz_cao_parar_$id.flag"
    Remove-Item -LiteralPath $parar -ErrorAction SilentlyContinue
    try {
      $t0 = Get-Date
      $op = $rec.RecognizeAsync()
      Sai @{ tipo = 'escutando'; id = $id; ms_chamada = [int]((Get-Date) - $t0).TotalMilliseconds }
      $t = Tarefa $op ([Windows.Media.SpeechRecognition.SpeechRecognitionResult])
      $cancelou = ''
      while (-not $t.Wait(50)) {
        if ((Test-Path -LiteralPath $parar) -and -not $cancelou) { $cancelou = Cancela $op; Remove-Item -LiteralPath $parar -ErrorAction SilentlyContinue; Sai @{ tipo = 'escutando'; id = $id; cancelado = $cancelou } }
      }
      $res = $t.Result
      Sai @{ tipo = 'ouviu'; id = $id; texto = $res.Text; confianca = $res.Confidence.ToString(); status = $res.Status.ToString(); ms = [int]((Get-Date) - $t0).TotalMilliseconds }
    } catch {
      $m = "$_"; if ($_.Exception.InnerException) { $m = $_.Exception.InnerException.Message }
      Sai @{ tipo = 'nada'; id = $id; msg = $m }
    }
    try { if ($rec) { $rec.Dispose() }; $rec = Montar; Sai @{ tipo = 'renovado' } }
    catch { $rec = $null; Sai @{ tipo = 'erro'; etapa = 'montar'; msg = "$_"; idiomas = (Idiomas) } }
  }
}
if ($rec) { $rec.Dispose() }
"""


class Reconhecedor:
    """Um PowerShell escondido que fica aberto enquanto a opção está ligada. Fala por linhas: 'ouvir <id>' → JSON."""

    def __init__(self, pasta, frases, log=print, mta=False):
        self.pasta, self.log, self.mta = pasta, log, mta
        self.saida = []                          # últimas linhas do PowerShell (teste da voz)
        self.proc = None
        self.pronto = False
        self.erro = None
        self.info = {}
        self.montado = time.time()
        self.respostas = {}
        self.cad = threading.Lock()
        self._frases = None
        self.escrever_frases(frases)

    def escrever_frases(self, frases):
        lista = sorted(set(frases))
        if lista == self._frases:
            return False
        self._frases = lista
        os.makedirs(self.pasta, exist_ok=True)
        with open(os.path.join(self.pasta, "voz_cao_frases.json"), "w", encoding="utf-8") as f:
            json.dump(lista, f, ensure_ascii=False)
        return True

    def abrir(self):
        self.limpar_avisos()
        caminho = os.path.join(self.pasta, "voz_cao.ps1")
        with open(caminho, "w", encoding="utf-8-sig") as f:      # com BOM: o PowerShell 5.1 lê os acentos certo
            f.write(SCRIPT_PS)
        self.proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", *(["-Mta"] if self.mta else []), "-ExecutionPolicy", "Bypass", "-File", caminho, self.pasta],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        threading.Thread(target=self._ler, daemon=True).start()

    def _ler(self):
        for bruto in self.proc.stdout:
            linha = bruto.decode("utf-8", "ignore").lstrip("﻿").strip()
            if not linha:
                continue
            self.saida = (self.saida + [f"{time.strftime('%H:%M:%S')} {linha[:400]}"])[-40:]
            try:
                r = json.loads(linha)
            except ValueError:
                self.log("voz do cão (PowerShell):", linha[:300])
                continue
            if r.get("tipo") in ("pronto", "renovado"):
                self.montado = time.time()
            if r.get("tipo") == "renovado":
                continue
            if r.get("tipo") == "pronto":
                self.pronto, self.erro = True, None
                self.info = {"idioma": r.get("idioma"), "jeito": r.get("jeito"), "restricoes": r.get("restricoes"),
                             "apartamento": r.get("apartamento"), "mta": self.mta, "escuta": getattr(self, "escuta", "ouvir"),
                             "tempos": r.get("tempos")}
                # 14/12: a renovação a cada 20 s também responde "pronto"; só registra quando muda (eram 7 de cada 10
                # linhas do hs3companion.log e empurravam para fora as linhas úteis)
                resumo = (r.get("idioma"), r.get("jeito"), r.get("restricoes"))
                if resumo != getattr(self, "_pronto_dito", None):
                    self._pronto_dito = resumo
                    self.log("voz do cão: reconhecedor pronto", r.get("idioma"), "jeito:", r.get("jeito"), "listas:", r.get("restricoes"))
            elif r.get("tipo") == "erro" and not r.get("id"):
                self.pronto = False
                self.erro = f"{r.get('etapa')}: {r.get('msg')}" + (f" (idiomas: {r.get('idiomas')})" if r.get("idiomas") else "")
                self.log("voz do cão:", self.erro)
            if r.get("id") and r.get("tipo") != "escutando":
                with self.cad:
                    self.respostas[r["id"]] = r
                try:
                    os.remove(os.path.join(self.pasta, f"voz_cao_parar_{r['id']}.flag"))
                except OSError:
                    pass
        self.pronto = False

    def vivo(self):
        return self.proc is not None and self.proc.poll() is None

    def mandar(self, linha):
        try:
            self.proc.stdin.write((linha + "\n").encode("ascii"))
            self.proc.stdin.flush()
            return True
        except (OSError, ValueError, AttributeError):
            return False

    def ouvir(self, id_):
        self.usado = time.time()
        return self.mandar(f"{getattr(self, 'escuta', 'ouvir')} {id_}")

    RENOVAR_S = 20          # 09/12 20h50: parado por ~1 min, o reconhecedor do Windows travava a escuta seguinte

    def renovar_se_parado(self):
        if self.pronto and self.vivo() and time.time() - max(getattr(self, "usado", 0), self.montado) > self.RENOVAR_S:
            self.montado = time.time()
            self.mandar("renovar")

    def parar_escuta(self, id_):
        """Pede ao PowerShell para cortar a escuta desta tentativa. 09/12 20h45: o aviso era um arquivo só para todas as
        tentativas e ficava preso, cortando cada escuta nova logo no começo; agora cada tentativa tem o seu."""
        try:
            open(os.path.join(self.pasta, f"voz_cao_parar_{id_}.flag"), "w").close()
        except OSError:
            pass

    def limpar_avisos(self):
        try:
            for nome in os.listdir(self.pasta):
                if nome.startswith("voz_cao_parar") and nome.endswith(".flag"):
                    os.remove(os.path.join(self.pasta, nome))
        except OSError:
            pass

    def resposta(self, id_):
        with self.cad:
            return self.respostas.pop(id_, None)

    def fechar(self):
        if self.proc is None:
            return
        self.mandar("sair")
        try:
            self.proc.wait(timeout=3)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        self.proc = None
        self.pronto = False


# ---------------------------------------------------------------- tecla da voz (10/12)
# 10/12 08h39 (usuário: "opção de escolher teclas já sugerindo teclas livres do jogo"): a tecla sai do config
# (voz_cao_tecla, padrão N). As teclas que o jogo usa vêm do mod (teclas_jogo.txt: "IA_Acao = Tecla1,Tecla2", lidas
# do sistema de entrada do jogo, já com as que o jogador mudou nos controles; sonda_teclas 10/12).
# nome no app → (código da tecla no Windows, nome da tecla no jogo, rótulo)
TECLAS = {}
for _c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    TECLAS[_c] = (ord(_c), _c, _c)
for _i, _n in enumerate(("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")):
    TECLAS[str(_i)] = (0x30 + _i, _n, str(_i))
for _i in range(1, 13):
    TECLAS[f"F{_i}"] = (0x6F + _i, f"F{_i}", f"F{_i}")
for _i, _n in enumerate(("NumPadZero", "NumPadOne", "NumPadTwo", "NumPadThree", "NumPadFour", "NumPadFive",
                         "NumPadSix", "NumPadSeven", "NumPadEight", "NumPadNine")):
    TECLAS[f"Num{_i}"] = (0x60 + _i, _n, f"{_i} do teclado numérico")
TECLAS.update({
    "Mouse3": (0x04, "MiddleMouseButton", "botão do meio do mouse (clique da rodinha)"),
    "Mouse4": (0x05, "ThumbMouseButton", "botão lateral do mouse (voltar)"),
    "Mouse5": (0x06, "ThumbMouseButton2", "botão lateral do mouse (avançar)"),
    "Insert": (0x2D, "Insert", "Insert"), "Home": (0x24, "Home", "Home"), "End": (0x23, "End", "End"),
    "PageUp": (0x21, "PageUp", "Page Up"), "PageDown": (0x22, "PageDown", "Page Down"), "Delete": (0x2E, "Delete", "Delete"),
})
TECLA_PADRAO = "N"
# ordem das sugestões: perto da mão esquerda (WASD) e os botões laterais do mouse primeiro
SUGESTAO = ["N", "G", "H", "T", "Y", "X", "Mouse4", "Mouse5", "U", "P", "I", "Num0", "F10", "F11"]
# teclas do próprio mod do app (F3 comedouro, F5 câmera, F6 andar sozinho, F7/F8/F9) e as do Windows/jogo que não aparecem na leitura
TECLAS_DO_MOD = {"F3": "escolher comedouro (app)", "F5": "câmera de trilha (app)", "F6": "andar sozinho (app)", "F7": "atalho do app", "F8": "atalho do app", "F9": "foto do troféu (app)"}
TECLAS_FIXAS = {"F12": "captura de tela da Steam"}
# 09/12 (leitura do jogo do usuário em 10/12 08h41): usadas quando o mod ainda não mandou a lista
TECLAS_JOGO_PADRAO = {"IA_Shortcut_Licenses": ["L"], "IA_Shortcut_HuntHistory": ["K"], "IA_Interact": ["E"], "IA_Crouch": ["LeftControl"],
                      "IA_Move": ["W", "S", "A", "D"], "IA_AutoRun": ["Z"], "IA_Jump": ["SpaceBar"], "IA_Weapon_Reload": ["R"],
                      "IA_OpenCompanionOrderMenu": ["C"], "IA_WeaponHotkey_1": ["One"], "IA_WeaponHotkey_2": ["Two"],
                      "IA_NextCamera": ["V"], "IA_PrevCamera": ["B"], "IA_FreeLook": ["LeftAlt"], "IA_Flashlight": ["F"],
                      "IA_HS3ToggleInventory": ["Q"], "IA_ItemHotkey_1": ["Three"], "IA_ItemHotkey_2": ["Four"],
                      "IA_ItemHotkey_3": ["Five"], "IA_ItemHotkey_4": ["Six"], "IA_ItemHotkey_5": ["Seven"], "IA_ItemHotkey_6": ["Eight"],
                      "IA_Sprint": ["LeftShift"], "IA_Shortcut_Contracts": ["O"], "IA_Shortcut_FieldJournal": ["J"],
                      "IA_GPSHotkey": ["Tab"], "IA_Shortcut_Map": ["M"]}
NOMES_ACAO = {"IA_Shortcut_Licenses": "licenças", "IA_Shortcut_HuntHistory": "histórico de caçadas", "IA_Interact": "interagir",
              "IA_Crouch": "agachar", "IA_Move": "andar", "IA_Weapon_Fire": "atirar", "IA_AutoRun": "andar sozinho",
              "IA_Jump": "pular", "IA_Weapon_Reload": "recarregar", "IA_OpenCompanionOrderMenu": "roda do cão", "IA_Aim": "mirar",
              "IA_WeaponHotkey_1": "arma 1", "IA_WeaponHotkey_2": "arma 2", "IA_NavigationPing": "marcar no mapa",
              "IA_NextCamera": "trocar a câmera", "IA_PrevCamera": "câmera anterior", "IA_FreeLook": "olhar em volta",
              "IA_FreelookTap": "olhar em volta", "IA_Flashlight": "lanterna", "IA_Prone": "deitar", "IA_HS3ToggleInventory": "mochila",
              "IA_HS3HolsterEquipment": "guardar o equipamento", "IA_Sprint": "correr", "IA_Shortcut_Contracts": "contratos",
              "IA_Shortcut_FieldJournal": "diário de campo", "IA_GPSHotkey": "GPS", "IA_Shortcut_Map": "mapa",
              "IA_HoldBreath": "segurar a respiração", "IA_TrackAnimal": "seguir rastro", "IA_IR_Mode_Cycle": "modo da mira",
              "IA_ExitVehicle": "sair do carro", "IA_ToggleLights": "faróis", "IA_ToggleRadio": "rádio"}


def nome_acao(ia):
    if ia in NOMES_ACAO:
        return NOMES_ACAO[ia]
    m = re.match(r"IA_ItemHotkey_(\d+)$", ia)
    if m:
        return f"item {m.group(1)}"
    return ia[3:] if ia.startswith("IA_") else ia


def ler_teclas_jogo(caminho):
    """teclas_jogo.txt do mod → {"IA_Acao": ["Tecla", ...]}; sem o arquivo, a lista do jogo do usuário em 10/12."""
    try:
        acoes = {}
        with open(caminho, "r", encoding="utf-8") as f:
            for linha in f:
                if " = " in linha:
                    ia, ks = linha.strip().split(" = ", 1)
                    # 19/12: a leitura de 19/12 09h06 veio com "nil" em todas (o jogo ainda não tinha as teclas
                    # carregadas): "nil" não é tecla; sem nenhuma tecla de verdade, vale a lista de fábrica
                    acoes[ia] = [k for k in ks.split(",") if k and k != "nil" and not k.startswith("Gamepad")]
        if any(acoes.values()):
            return acoes, True
    except OSError:
        pass
    return dict(TECLAS_JOGO_PADRAO), False


def teclas_ocupadas(acoes):
    """{nome da tecla no app: "o que ela faz"} para as teclas do app que o jogo (ou o mod) já usa."""
    por_ue = {}
    for ia, ks in acoes.items():
        for k in ks:
            por_ue.setdefault(k, [])
            if nome_acao(ia) not in por_ue[k]:
                por_ue[k].append(nome_acao(ia))
    ocup = {}
    for nome, (_, ue, _) in TECLAS.items():
        if ue in por_ue:
            ocup[nome] = ", ".join(por_ue[ue])
    for k, o in list(TECLAS_DO_MOD.items()) + list(TECLAS_FIXAS.items()):
        ocup.setdefault(k, o)
    return ocup


def teclas_do_app(cfg, menos=None):
    """As teclas que o próprio app usa, para uma não ser sugerida para outra coisa. menos = a opção que está sendo escolhida."""
    r = {}
    if cfg.get("voz_cao") and menos != "voz_cao_tecla":
        r[tecla_da_config(cfg.get("voz_cao_tecla"))] = "voz do cão (app)"
    for chave, padrao, nome in (("luneta_tecla", "H", "luneta (app)"), ("earl_tecla", None, "Pergunte ao Earl (app)"),
                                ("municao_tecla", "T", "lista de munição (app)"),
                                ("mochila_tecla", "Y", "painel no jogo (app)")):
        t = cfg.get(chave, padrao)
        if chave != menos and t in TECLAS:
            r.setdefault(t, nome)
    return r


def tecla_que_vale(cfg, chave, t):
    """A tecla escolhida, se outra opção do app não usa a mesma (os Ajustes avisam)."""
    return None if t in teclas_do_app(cfg, chave) else t


def ocupadas_com_app(cfg, acoes, menos=None):
    ocup = teclas_ocupadas(acoes)
    for t, nome in teclas_do_app(cfg, menos).items():
        ocup.setdefault(t, nome)
    return ocup


def teclas_livres(ocupadas, quantas=6):
    livres = [k for k in SUGESTAO if k not in ocupadas]
    return livres[:quantas]


def tecla_da_config(valor):
    return valor if valor in TECLAS else TECLA_PADRAO


# ---------------------------------------------------------------- Windows: tecla, janela do jogo, microfone
VK_N = 0x4E


def _win():
    import ctypes
    return ctypes, ctypes.windll.user32, ctypes.windll.kernel32


def tecla_apertada(vk=VK_N):
    _, user32, _ = _win()
    return bool(user32.GetAsyncKeyState(int(vk)) & 0x8000)


def tecla_foi_apertada(vk):
    """Apertada agora ou desde a última consulta (bit 0x1 do GetAsyncKeyState): pega toque curto entre duas leituras.
    10/12 (teste da luneta: o 2º toque rápido em H passou entre duas leituras de 40 ms e não foi visto)."""
    _, user32, _ = _win()
    return bool(user32.GetAsyncKeyState(int(vk)) & 0x8001)


VK_ESC = 0x1B
_detectando = threading.Lock()


def detectar_tecla(segundos=10.0, apertada=None, dormir=time.sleep, relogio=time.monotonic):
    """19/12 21h40 (usuário: "Fazer o app reconhecer o botão ao clicar, é possível?"): espera o jogador apertar uma
    tecla ou botão do mouse da lista TECLAS e devolve o nome dela. Esc cancela (""), tempo esgotado devolve None.
    O que já estava apertado ao começar (o clique que abriu a espera) só vale depois de solto e apertado de novo.
    Os botões esquerdo e direito do mouse não estão na lista: clicar na página não escolhe nada."""
    if apertada is None:
        if os.name != "nt":
            return None
        apertada = tecla_apertada
    if not _detectando.acquire(blocking=False):
        return None
    try:
        presos = {n for n, (vk, _, _) in TECLAS.items() if apertada(vk)}
        esc_preso = apertada(VK_ESC)
        fim = relogio() + segundos
        while relogio() < fim:
            agora = apertada(VK_ESC)
            if agora and not esc_preso:
                return ""
            esc_preso = agora
            for n, (vk, _, _) in TECLAS.items():
                if apertada(vk):
                    if n not in presos:
                        return n
                else:
                    presos.discard(n)
            dormir(0.015)
        return None
    finally:
        _detectando.release()


def jogo_na_frente():
    """A janela da frente é do jogo (processo HS3*)? Assim a tecla não dispara quando você digita em outro lugar."""
    ctypes, user32, kernel32 = _win()
    h = user32.GetForegroundWindow()
    if not h:
        return False
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
    hp = kernel32.OpenProcess(0x1000, False, pid.value)
    if not hp:
        return False
    try:
        buf = ctypes.create_unicode_buffer(520)
        n = ctypes.c_ulong(520)
        if not kernel32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n)):
            return False
        return os.path.basename(buf.value).lower().startswith("hs3")
    finally:
        kernel32.CloseHandle(hp)


class Microfone:
    """Gravação simples pelo winmm (16 kHz, mono, 16 bits), em blocos de 64 ms. Só enquanto a tecla está apertada."""
    TAXA, BLOCO, N_BUF = 16000, 1024, 8

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ct = ctypes
        # 21/12 19h27: ligação própria com o winmm. Com a compartilhada (ctypes.windll), abrir um 2º alto-falante (a narração)
        # trocava os tipos do 1º, e a voz do Earl ficava muda até a conexão ser refeita.
        self.winmm = ctypes.WinDLL("winmm")

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD), ("nSamplesPerSec", wintypes.DWORD),
                        ("nAvgBytesPerSec", wintypes.DWORD), ("nBlockAlign", wintypes.WORD),
                        ("wBitsPerSample", wintypes.WORD), ("cbSize", wintypes.WORD)]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                        ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t), ("dwFlags", wintypes.DWORD),
                        ("dwLoops", wintypes.DWORD), ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]
        self.WAVEHDR = WAVEHDR
        w = self.winmm
        w.waveInOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.UINT, ctypes.POINTER(WAVEFORMATEX),
                                 ctypes.c_size_t, ctypes.c_size_t, wintypes.DWORD]
        for nome in ("waveInPrepareHeader", "waveInUnprepareHeader", "waveInAddBuffer"):
            getattr(w, nome).argtypes = [ctypes.c_void_p, ctypes.POINTER(WAVEHDR), wintypes.UINT]
        for nome in ("waveInStart", "waveInReset", "waveInClose"):
            getattr(w, nome).argtypes = [ctypes.c_void_p]
        self.fmt = WAVEFORMATEX(1, 1, self.TAXA, self.TAXA * 2, 2, 16, 0)
        self.h = ctypes.c_void_p()
        self.hdrs, self.bufs = [], []

    def abrir(self):
        ct = self.ct
        r = self.winmm.waveInOpen(ct.byref(self.h), 0xFFFFFFFF, ct.byref(self.fmt), 0, 0, 0)
        if r != 0:
            raise OSError(f"microfone não abriu (winmm {r})")
        for _ in range(self.N_BUF):
            buf = ct.create_string_buffer(self.BLOCO * 2)
            hdr = self.WAVEHDR()
            hdr.lpData = ct.cast(buf, ct.c_void_p)
            hdr.dwBufferLength = self.BLOCO * 2
            self.winmm.waveInPrepareHeader(self.h, ct.byref(hdr), ct.sizeof(hdr))
            self.winmm.waveInAddBuffer(self.h, ct.byref(hdr), ct.sizeof(hdr))
            self.bufs.append(buf)
            self.hdrs.append(hdr)
        self.winmm.waveInStart(self.h)

    def ler(self):
        """Blocos prontos desde a última leitura (array('h')), na ordem."""
        ct, saida = self.ct, []
        for hdr, buf in zip(self.hdrs, self.bufs):
            if hdr.dwFlags & 1:                                   # WHDR_DONE
                saida.append(array.array("h", ct.string_at(buf, hdr.dwBytesRecorded)))
                self.winmm.waveInUnprepareHeader(self.h, ct.byref(hdr), ct.sizeof(hdr))
                hdr.dwFlags, hdr.dwBytesRecorded = 0, 0
                self.winmm.waveInPrepareHeader(self.h, ct.byref(hdr), ct.sizeof(hdr))
                self.winmm.waveInAddBuffer(self.h, ct.byref(hdr), ct.sizeof(hdr))
        return saida

    def fechar(self):
        ct = self.ct
        try:
            self.winmm.waveInReset(self.h)
            for hdr in self.hdrs:
                self.winmm.waveInUnprepareHeader(self.h, ct.byref(hdr), ct.sizeof(hdr))
            self.winmm.waveInClose(self.h)
        except Exception:
            pass
        self.hdrs, self.bufs = [], []


def bipe(freq, ms=70):
    try:
        import winsound
        winsound.Beep(freq, ms)
    except Exception:
        pass


# ---------------------------------------------------------------- parte do app (mixin do Companion)
class VozCao:
    """Liga/desliga o ouvinte conforme Ajustes (cfg voz_cao, desligado de fábrica). Chamado no ciclo do app."""
    _voz_trava = threading.Lock()   # 09/12 20h51: o teste e a tecla abriram o microfone juntos e o app fechou
    VOZ_ESPERA_S = 2.5          # depois de soltar a tecla, quanto espera a palavra reconhecida
    VOZ_GEMINI_APOS_S = 0.9     # 29/12: o Windows calado por esse tempo, o Gemini já começa a ouvir (sem esperar os 2,5 s)

    def voz_cao_status(self):
        if not self.cfg.get("voz_cao"):
            return {"ligado": False}
        r = getattr(self, "_voz_rec", None)
        cao = (getattr(self, "estado", None) or {}).get("cao") or {}
        tipos = self.voz_tipo_cao()
        palavras = palavras_por_acao(self.voz_frases())
        return {"ligado": True, "pronto": bool(r and r.pronto), "erro": (r.erro if r else None) or getattr(self, "_voz_erro", None),
                "info": (r.info if r else None) or {},
                "ultimo": getattr(self, "voz_cao_ultimo", None), "cao": cao.get("nome"),
                "tipo": " + ".join(TIPOS[t]["nome"] for t in tipos) or None,
                "palavras": [{"acao": NOMES.get(a, a), "frases": fr} for a, fr in palavras.items()],
                **self.voz_tecla_info()}

    def voz_tecla(self):
        return tecla_da_config(self.cfg.get("voz_cao_tecla"))

    def voz_tecla_info(self):
        """10/12: tecla da voz, as teclas livres sugeridas e, se a escolhida estiver ocupada no jogo, o que ela faz lá."""
        acoes, do_jogo = ler_teclas_jogo(self.caminho("teclas_jogo.txt") if hasattr(self, "caminho") else "")
        ocup = ocupadas_com_app(self.cfg, acoes, "voz_cao_tecla")
        t = self.voz_tecla()
        return {"tecla": t, "tecla_rotulo": TECLAS[t][2], "tecla_ocupada": ocup.get(t), "teclas_livres": teclas_livres(ocup),
                "teclas_lidas_do_jogo": do_jogo,
                "teclas": [{"k": k, "rotulo": TECLAS[k][2], "ocupada": ocup.get(k)} for k in TECLAS]}

    def cuidar_voz_cao(self):
        ligado = self.cfg.get("voz_cao") is True and os.name == "nt"
        t = getattr(self, "_voz_thread", None)
        if ligado and not (t and t.is_alive()):
            self._voz_parar = False
            self._voz_thread = threading.Thread(target=self._voz_laco, daemon=True)
            self._voz_thread.start()
        elif not ligado and t and t.is_alive():
            self._voz_parar = True
        r = getattr(self, "_voz_rec", None)
        if r and r.vivo() and r.escrever_frases(self.voz_frases()):
            r.mandar("frases")                     # comandos novos do jogo (Advanced Dogs): lista refeita
        elif r and not self._voz_trava.locked():
            r.renovar_se_parado()

    def voz_teste(self, corpo):
        """09/12 20h23 (escuta não voltava no PC do usuário): abre um reconhecedor à parte, escuta uma vez sem a tecla
        e devolve tudo o que o PowerShell disse. corpo: mta (bool), escuta ("ouvir" | "ouvir2"), espera_s."""
        from caminhos import BASE_DIR
        if os.name != "nt":
            return {"ok": False, "erro": "Só no Windows."}
        if corpo.get("salvar"):                 # guarda o jeito que funcionou e reabre a voz com ele
            self.cfg["voz_cao_mta"] = bool(corpo.get("mta"))
            self.cfg["voz_cao_escuta"] = "ouvir2" if corpo.get("escuta") == "ouvir2" else "ouvir"
            self._salvar_cfg()
            r = getattr(self, "_voz_rec", None)
            if r:
                r.fechar()                       # o laço da voz abre de novo em ~5 s, com a escolha nova
            return {"ok": True, "salvo": {"mta": self.cfg["voz_cao_mta"], "escuta": self.cfg["voz_cao_escuta"]}}
        if corpo.get("como_tecla"):             # mesmo caminho da tecla N, no reconhecedor principal, sem mandar comando
            r = getattr(self, "_voz_rec", None)
            if not (r and r.pronto):
                return {"ok": False, "erro": "voz principal não está pronta"}
            n0 = len(r.saida)
            if not self._voz_trava.acquire(blocking=False):
                return {"ok": False, "erro": "uma escuta já está rodando (tecla N)"}
            try:
                out = self._voz_uma_vez(r, f"tt{int(time.time())}", segurar=float(corpo.get("segurar_s") or 2.6),
                                        sem_bipe=bool(corpo.get("sem_bipe")), sem_mic=bool(corpo.get("sem_mic")))
            finally:
                self._voz_trava.release()
            time.sleep(0.5)
            return {"ok": True, **out, "linhas": r.saida[n0:]}
        if corpo.get("ver_principal"):
            r = getattr(self, "_voz_rec", None)
            return {"ok": True, "vivo": bool(r and r.vivo()), "pronto": bool(r and r.pronto), "info": r.info if r else None,
                    "linhas": r.saida if r else [], "pendentes": list((r.respostas if r else {}).keys())}
        rec = Reconhecedor(os.path.join(BASE_DIR, "voz_cao_teste"), self.voz_frases(), log=lambda *a: None, mta=bool(corpo.get("mta")))
        rec.escuta = "ouvir2" if corpo.get("escuta") == "ouvir2" else "ouvir"
        t0 = time.time()
        try:
            rec.abrir()
            while not rec.pronto and not rec.erro and rec.vivo() and time.time() - t0 < 15:
                time.sleep(0.1)
            montou_s = round(time.time() - t0, 1)
            r = None
            mic, blocos = None, 0
            if rec.pronto:
                rec.ouvir("t1")
                if corpo.get("mic"):                  # como na tecla N: o microfone do assobio aberto junto
                    try:
                        mic = Microfone()
                        mic.abrir()
                    except Exception as e:
                        mic = f"não abriu: {e}"
                fim = time.time() + float(corpo.get("espera_s") or 8)
                while time.time() < fim and r is None:
                    r = rec.resposta("t1")
                    if isinstance(mic, Microfone):
                        blocos += len(mic.ler())
                    time.sleep(0.05)
                if isinstance(mic, Microfone):
                    mic.fechar()
                if r is None:
                    rec.parar_escuta("t1")
                    time.sleep(1.5)
                    r = rec.resposta("t1")
            return {"ok": True, "montou_s": montou_s, "pronto": rec.pronto, "erro": rec.erro, "info": rec.info,
                    "resposta": r, "linhas": rec.saida, "mic": mic if isinstance(mic, str) else (f"{blocos} blocos" if mic else None)}
        finally:
            rec.fechar()

    def voz_tipo_cao(self):
        """Tipos dos cães em campo (até 3; 09/12). Lista vazia sem cão."""
        st = getattr(self, "estado", None) or {}
        caes = [c for c in (st.get("caes") or []) if isinstance(c, dict)] or ([st["cao"]] if isinstance(st.get("cao"), dict) else [])
        return [t for t in dict.fromkeys(tipo_do_cao(c.get("raca")) for c in caes) if t]

    def voz_frases(self):
        return montar_frases(self.comandos_cao_jogo(), getattr(self, "CAO_NOMES_PROVAVEIS", {}), self.voz_tipo_cao())

    def _voz_gemini(self, gravado, texto, acao):
        """21/12: o Windows não entendeu. Com a chave do Gemini (Ajustes › Pergunte ao Earl), o áudio vai para ele, que
        escolhe uma das frases da lista. Sem chave, sem internet ou sem cota: segue como antes (bipe grave).
        Mandar o cão para longe ("vai lá") continua pedindo o Windows ouvir claro (10/12)."""
        chave = str(self.cfg.get("gemini_chave") or "").strip()
        if not chave or self.cfg.get("gemini_voz_cao", True) is False:
            return acao, texto, None
        import earl_ia
        wav, seg = earl_ia.wav_de(gravado, Microfone.TAXA)
        if seg < 0.3:
            return acao, texto, None
        frases = self.voz_frases()
        t0 = time.time()
        frase, erro = earl_ia.entender_cao(chave, wav, list(frases))
        info = {"frase": frase, "erro": erro, "segundos": round(time.time() - t0, 1)}
        print("voz do cão (Gemini):", info)
        a = acao_da_frase(frase, frases) if frase else None
        if a and a not in SO_COM_CERTEZA:
            return a, f"{frase} (Gemini)", info
        return acao, texto, info

    def _voz_aviso(self, texto):
        self.aviso_tecla = {"ts": time.time(), "texto": texto}

    def _voz_laco(self):
        from caminhos import BASE_DIR
        pasta = os.path.join(BASE_DIR, "voz_cao")
        rec = None
        try:
            rec = self._voz_rec = Reconhecedor(pasta, self.voz_frases(), mta=self.cfg.get("voz_cao_mta") is not False)
            rec.escuta = self.cfg.get("voz_cao_escuta") or "ouvir"
            rec.abrir()
            self._voz_erro = None
        except Exception as e:
            self._voz_erro = f"não abriu o reconhecedor do Windows: {e}"
            print("voz do cão:", self._voz_erro)
        seq = 0
        try:
            while not getattr(self, "_voz_parar", False):
                if rec is not None and not rec.vivo() and not getattr(self, "_voz_parar", False):
                    time.sleep(5)                                    # caiu: abre de novo (uma vez a cada 5 s)
                    try:
                        rec = self._voz_rec = Reconhecedor(pasta, self.voz_frases(), mta=self.cfg.get("voz_cao_mta") is not False)
                        rec.escuta = self.cfg.get("voz_cao_escuta") or "ouvir"
                        rec.abrir()
                    except Exception as e:
                        self._voz_erro = f"não abriu o reconhecedor do Windows: {e}"
                if not (tecla_apertada(TECLAS[self.voz_tecla()][0]) and self.em_reserva() and jogo_na_frente()):
                    time.sleep(0.03)
                    continue
                seq += 1
                with self._voz_trava:
                    self._voz_uma_vez(rec, f"v{seq}")
        finally:
            if rec:
                rec.fechar()
            self._voz_rec = None

    def _voz_ler_windows(self, resp):
        """(ação, texto) do que o Windows respondeu; ação None quando não dá para confiar."""
        texto = (resp or {}).get("texto") or ""
        # 09/12 23h13 (usuário: "algumas variações não tá pegando, como pega, pega pega"): palavra curta e repetida vem
        # com certeza baixa (Low). Como só escuta com a tecla segurada, Low da lista também vale; Rejected não.
        boa = (resp or {}).get("tipo") == "ouviu" and (resp or {}).get("confianca") in CERTEZA_OK and texto
        acao = acao_da_frase(texto, self.voz_frases()) if boa else None
        if acao and not certeza_basta((resp or {}).get("confianca"), acao):
            acao = None   # 10/12: "vai lá" ouvido com certeza baixa não manda o cão para longe
        return acao, texto

    def _voz_decidir(self, rec, id_, assobiou, gravado):
        """Tecla solta: o que o caçador mandou → (resp do Windows, ação, texto, info do Gemini).
        29/12 (registro de 28/12: a ordem levava 4 a 8 s quando o Windows ficava calado, porque o Gemini só começava depois
        dos 2,5 s dele): o Gemini entra assim que o Windows recusa, ou aos 0,9 s de silêncio, e vale o primeiro que
        entender. Com o Windows respondendo a tempo, nada sai do PC, como antes."""
        t0, resp, texto = time.time(), None, ""
        saida, pedido = [], None
        espera = (0.3 if assobiou else self.VOZ_ESPERA_S) if rec else 0
        while True:
            passou = time.time() - t0
            if rec and resp is None:
                resp = rec.resposta(id_)
                if resp is not None:
                    acao, texto = self._voz_ler_windows(resp)
                    if acao:
                        return resp, acao, texto, None
            win_fim = resp is not None or passou >= espera
            if assobiou:
                if win_fim:
                    break
            elif gravado and pedido is None and (win_fim or passou >= self.VOZ_GEMINI_APOS_S):
                pedido = threading.Thread(target=lambda: saida.append(self._voz_gemini(gravado, "", None)), daemon=True, name="voz-gemini")
                pedido.start()
            if saida and saida[0][0]:
                break
            if win_fim and (pedido is None or not pedido.is_alive()):
                break
            time.sleep(0.03)
        if rec and resp is None:
            rec.parar_escuta(id_)
        if assobiou:
            return resp, "Callback", "(assobio)", None
        a, t, info = saida[0] if saida else (None, "", None)
        return resp, a, t or texto, info

    def _voz_uma_vez(self, rec, id_, segurar=None, sem_bipe=False, sem_mic=False):
        """Tecla apertada: bipe, escuta (palavra e assobio), solta, decide e manda o comando.
        segurar: só no teste (/api/voz_teste), segundos de "tecla" sem apertar nada; não manda comando ao cão."""
        vk = TECLAS[self.voz_tecla()][0]
        apertada = (lambda: time.time() - inicio < segurar) if segurar else (lambda: tecla_apertada(vk))
        inicio = time.time()
        marcas = {"apertou": time.strftime("%H:%M:%S")}
        if not sem_bipe:
            bipe(1046)
        marcas["bipe_ms"] = int((time.time() - inicio) * 1000)
        pediu = bool(rec and rec.pronto and rec.ouvir(id_))
        mic, assobio, gravado = None, Assobio(), []
        if not sem_mic:
            try:
                mic = Microfone()
                mic.abrir()
            except Exception as e:
                mic = None
                print("voz do cão: microfone (assobio):", e)
        marcas["mic_ms"] = int((time.time() - inicio) * 1000)
        try:
            while apertada() and time.time() - inicio < 8:
                if mic:
                    for bloco in mic.ler():
                        assobio.alimentar(bloco)
                        gravado.append(bloco)
                time.sleep(0.02)
        finally:
            if mic:
                for bloco in mic.ler():
                    assobio.alimentar(bloco)
                    gravado.append(bloco)
                mic.fechar()
        marcas["soltou_ms"] = int((time.time() - inicio) * 1000)
        resp, acao, texto, gemini = self._voz_decidir(rec if pediu else None, id_, assobio.achou, None if segurar else gravado)
        marcas["fim_ms"] = int((time.time() - inicio) * 1000)
        if segurar:
            return {"resp": resp, "marcas": marcas, "assobio": assobio.achou}
        self.voz_cao_ultimo = {"ts": time.time(), "texto": texto or None, "acao": acao, "marcas": marcas,
                               "confianca": (resp or {}).get("confianca"), "assobio": assobio.achou,
                               "status": (resp or {}).get("status"), "msg": (resp or {}).get("msg"), "respondeu": resp is not None,
                               "segurou_s": round(time.time() - inicio, 1), "gemini": gemini}
        if not acao:
            bipe(330, 120)
            motivo = ("não entendi" + motivo_voz(resp, texto, time.time() - inicio)) if pediu or assobio.achou else \
                ("o reconhecedor do Windows não está pronto" + (f" ({rec.erro})" if rec and rec.erro else ""))
            self._voz_aviso(f"Voz: {motivo}.")
            print("voz do cão: falhou", json.dumps(self.voz_cao_ultimo, ensure_ascii=False))
            return
        r = self.comando_cao({"acao": acao})
        bipe(784)
        nome = NOMES.get("assobio" if texto == "(assobio)" else acao) or self.CAO_NOMES_PROVAVEIS.get(acao) or acao
        if r.get("ok"):
            self._voz_aviso(f"Voz: \"{texto}\" → {nome}" + (f". {r['aviso']}" if r.get("aviso") else ""))
        else:
            self._voz_aviso(f"Voz: {nome} não foi ({r.get('erro')})")
        print("voz do cão:", texto, "→", acao, "ok" if r.get("ok") else r.get("erro"), "certeza:", (resp or {}).get("confianca"),
              f"em {(marcas['fim_ms'] - marcas['soltou_ms']) / 1000:.1f} s")
