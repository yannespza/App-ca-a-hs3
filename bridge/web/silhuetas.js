// Silhuetas simples por grupo de animal (viewBox 0 0 100 70), estilo placa de caça.
const SILHUETAS = {
  cervo: "M70 6 l3 9 5-8 -2 10 6-6 -3 11 -6 6 4 4 8 3 0 4 -10 0 -4 3 -2 12 3 22 -4 0 -4 -20 -6 -8 -24 0 -6 8 -3 20 -4 0 1 -22 -6 -8 -3 -14 6 -8 30 -2 8 -8 -1 -8 -6 -6 -1 -10 5 7 0 -12 4 9 z",
  alce: "M66 4 l-4 8 6 -2 -2 8 7 -4 -1 8 8 -6 -3 10 -6 6 3 3 9 2 0 5 -10 1 -4 4 -2 12 3 20 -4 0 -4 -18 -8 -8 -22 0 -6 8 -3 18 -4 0 1 -20 -6 -8 -3 -14 7 -7 30 -3 7 -8 -2 -8 -8 -4 -1 -12 6 6 1 -10 z",
  porco: "M12 30 c4 -12 20 -16 36 -15 c10 0 22 2 30 8 l8 -3 -1 6 6 4 8 2 -1 6 -10 2 -4 4 -2 8 2 14 -5 0 -3 -12 -8 -4 -24 0 -6 5 -2 11 -5 0 0 -13 -6 -5 -4 -6 -6 3 -2 -4 4 -4 z",
  pato: "M14 38 c6 -10 22 -12 34 -10 c4 -10 14 -16 24 -12 c6 3 8 9 6 13 l12 2 -12 4 c-2 2 -5 3 -8 3 c2 10 -6 20 -22 22 c-14 2 -30 -4 -36 -12 l-8 -4 z",
  peru: "M20 50 c-8 -10 -6 -28 8 -36 c10 -6 22 -4 28 6 c4 -10 12 -14 18 -10 l6 -8 0 10 c2 6 -2 10 -6 12 l2 14 c0 12 -10 20 -24 20 l-2 10 -4 0 0 -10 -6 0 -2 10 -4 0 2 -12 c-6 -2 -12 -4 -16 -6 z",
  coiote: "M8 30 c8 -2 14 2 18 4 c10 -6 30 -6 42 -4 l10 -12 2 6 4 -6 2 10 8 6 -2 4 -10 0 -4 6 -2 10 2 14 -4 0 -3 -14 -4 -4 -22 0 -6 6 -2 12 -4 0 0 -14 -6 -6 c-10 0 -20 -4 -22 -12 z",
  coelho: "M30 54 c-10 -2 -16 -14 -8 -24 c8 -8 22 -8 30 -2 l6 -22 c2 -4 6 -4 6 0 l-2 20 6 -18 c2 -4 6 -2 5 2 l-6 22 c6 4 8 12 2 16 l-2 8 4 4 -24 0 0 -6 z",
  outro: "M50 8 c18 0 32 12 32 28 s-14 28 -32 28 -32 -12 -32 -28 14 -28 32 -28 z m0 10 c-10 0 -18 8 -18 18 s8 18 18 18 18 -8 18 -18 -8 -18 -18 -18 z",
};
const SIL_GRUPO = { cervo: "cervo", alce: "alce", antilocapra: "cervo", carneiro: "cervo", bisao: "porco", porco: "porco",
  pato: "pato", ganso: "pato", peru: "peru", faisao: "peru", codorna: "pato", pomba: "pato",
  coiote: "coiote", lobo: "coiote", raposa: "coiote", puma: "coiote", felino: "coiote", urso: "porco", coelho: "coelho", antilope: "cervo", roedor: "coelho" };

// Silhuetas por espécie (recortadas das imagens enviadas pelo usuário; máscara PNG branca)
const SIL_ESP = {"Animals.Types.Sheep.Bighorn.Colorado": "sheep_bighorn_colorado.png", "Animals.Types.Feline.Bobcat.Colorado": "feline_bobcat_texas.png", "Animals.Types.Fox.Red": "fox_red.png", "Animals.Types.Wolf.Gray": "wolf_gray.png", "Animals.Types.Feline.Cougar": "feline_cougar.png", "Animals.Types.Bear.Black": "bear_black.png", "Animals.Types.Hare.JackRabbit": "hare_jackrabbit.png", "Animals.Types.Rabbit.CottonTail.Colorado": "rabbit_cottontail_colorado.png", "Animals.Types.Bird.Pheasant": "bird_pheasant.png", "Animals.Types.Bird.Dove.Mourning": "bird_dove_mourning.png", "Animals.Types.Bird.Quail": "bird_quail.png", "Animals.Types.Bird.Chukar": "bird_chukar.png", "Animals.Types.Elk": "elk.png", "Animals.Types.Deer.MountainMule": "deer_mountainmule.png", "Animals.Types.Deer.WhiteTail.Colorado": "deer_whitetail_colorado.png", "Animals.Types.Bison.American.Plains": "bison_american_plains.png", "Animals.Types.Bird.Duck.Black": "bird_duck_black.png", "Animals.Types.Bird.Teal.GreenWinged": "bird_teal_greenwinged.png", "Animals.Types.Bird.Goose.Canada": "bird_goose_canada.png", "Animals.Types.Pronghorn.American": "pronghorn_american.png", "Animals.Types.Peccary.Collared": "peccary_collared.png", "Animals.Types.Sheep.Aoudad": "sheep_aoudad.png", "Animals.Types.Feline.Bobcat.Texas": "feline_bobcat_texas.png", "Animals.Types.Canine.Coyote.Plains": "canine_coyote_plains.png", "Animals.Types.Antelope.Nilgai": "antelope_nilgai.png", "Animals.Types.Antelope.ScimitarOryx": "antelope_scimitaroryx.png", "Animals.Types.Sheep.Bighorn.Texas": "sheep_bighorn_texas.png", "Animals.Types.PrairieDog.BlackTail": "prairiedog_blacktail.png", "Animals.Types.Rabbit.CottonTail.Texas": "rabbit_cottontail_texas.png", "Animals.Types.Bird.Turkey.RioGrande": "bird_turkey_riogrande.png", "Animals.Types.Bird.MontezumaQuail": "bird_montezumaquail.png", "Animals.Types.Deer.WhiteTail.Texas": "deer_whitetail_texas.png", "Animals.Types.Pig.Feral": "pig_feral.png", "Animals.Types.Deer.DesertMule": "deer_desertmule.png", "Animals.Types.Bird.Duck.NorthernPintail": "bird_duck_northernpintail.png", "Animals.Types.Bird.Duck.Bufflehead": "bird_duck_bufflehead.png", "Animals.Types.Bear.Brown.Poland": "bear_black.png", "Animals.Types.Bird.Duck.Mallard.Poland": "bird_duck_black.png", "Animals.Types.Bird.Duck.Tufted.Poland": "bird_duck_bufflehead.png", "Animals.Types.Bird.Goose.Graylag.Poland": "bird_goose_canada.png", "Animals.Types.Bird.Grouse.Black.Poland": "bird_chukar.png", "Animals.Types.Bird.Partridge.Gray.Poland": "bird_chukar.png", "Animals.Types.Bird.Woodcock.Poland": "bird_chukar.png", "Animals.Types.Bird.Pheasant.Poland": "bird_pheasant.png", "Animals.Types.Bison.Poland": "bison_american_plains.png", "Animals.Types.Boar.Poland": "pig_feral.png", "Animals.Types.Deer.Red.Poland": "elk.png", "Animals.Types.Deer.Roe.Poland": "deer_whitetail_colorado.png", "Animals.Types.Feline.Lynx.Poland": "feline_bobcat_texas.png", "Animals.Types.Fox.Red.Poland": "fox_red.png", "Animals.Types.Hare.Brown.Poland": "hare_jackrabbit.png", "Animals.Types.Marten.Poland": "fox_red.png", "Animals.Types.Moose.Poland": "elk.png", "Animals.Types.RaccoonDog.Poland": "fox_red.png", "Animals.Types.Sheep.Mouflon.Poland": "sheep_bighorn_colorado.png", "Animals.Types.Wolf.Gray.Poland": "wolf_gray.png"};
const SIL_GRUPO_IMG = {"cervo": "deer_whitetail_colorado.png", "alce": "elk.png", "antilocapra": "pronghorn_american.png", "carneiro": "sheep_bighorn_colorado.png", "bisao": "bison_american_plains.png", "porco": "pig_feral.png", "pato": "bird_duck_black.png", "ganso": "bird_goose_canada.png", "peru": "bird_turkey_riogrande.png", "faisao": "bird_pheasant.png", "codorna": "bird_quail.png", "pomba": "bird_dove_mourning.png", "coiote": "canine_coyote_plains.png", "lobo": "wolf_gray.png", "raposa": "fox_red.png", "puma": "feline_cougar.png", "felino": "feline_bobcat_texas.png", "urso": "bear_black.png", "coelho": "rabbit_cottontail_colorado.png", "antilope": "antelope_nilgai.png", "roedor": "prairiedog_blacktail.png"};

// espécie (tag) tem a silhueta própria; sem espécie, a do grupo; sem nenhuma, o desenho genérico
function silArquivo(especie) {
  if (!especie) return null;
  if (SIL_ESP[especie]) return SIL_ESP[especie];
  // tag mais longa ou mais curta que a da lista (ex.: "...Deer.WhiteTail.Colorado.A" ou "...Bison.American")
  const k = Object.keys(SIL_ESP).filter(t => especie.startsWith(t + ".") || t.startsWith(especie + ".")).sort((a, b) => a.length - b.length)[0];
  return k ? SIL_ESP[k] : null;
}
function silhueta(grupo, especie) {
  const arq = silArquivo(especie) || SIL_GRUPO_IMG[grupo];
  if (arq) return `<i class="sil-img" style="--sil:url('/img/sil/${arq}')"></i>`;
  const d = SILHUETAS[SIL_GRUPO[grupo] || grupo] || SILHUETAS.outro;
  return `<svg viewBox="0 0 100 70" xmlns="http://www.w3.org/2000/svg"><path d="${d}"/></svg>`;
}
// 09/12 (usuário): silhueta ao lado do nome da espécie nas tabelas e fichas ("cel" = caixinha de tamanho fixo)
const silCel = (tag, grupo, cls = "") => tag || grupo ? `<span class="sil-cel ${cls}">${silhueta(grupo || "outro", tag)}</span>` : `<span class="sil-cel vazia ${cls}"></span>`;
// medalha como ponto colorido + nome (livro de registro) ou selo (fichas)
const MED_NOMES = { bronze: "Bronze", prata: "Prata", ouro: "Ouro", platina: "Platina", diamante: "Platina" };
const medPonto = m => m ? `<span class="med-ponto ${m === "diamante" ? "platina" : m}">${MED_NOMES[m] || m}</span>` : "";
const medSelo = m => m ? `<span class="med-selo ${m === "diamante" ? "platina" : m}">${MED_NOMES[m] || m}</span>` : "";
document.querySelectorAll("[data-sil]").forEach(el => el.innerHTML = silhueta(el.dataset.sil));
