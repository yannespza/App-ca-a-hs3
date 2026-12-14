// ---- Mapa leve (12/12; usuário: "deixar o mapa do app e do celular mais leves ... fica bem lento na hora de colocar ou
// tirar zoom ... sem perder nada"; escolheu a opção A e pediu "a opção de voltar ao que era").
// Com o Texas carregado o mapa tinha ~1.400 ícones, cada um uma peça da página (silhueta com máscara, sombra, animação
// própria a cada zoom; na pinça do celular, todos reposicionados a cada quadro). Aqui zonas, bandos, pontos e selos viram
// desenhos numa tela só (canvas): o zoom move uma imagem só, como o fundo do mapa.
// Para ficar igual: cada tipo de ícone é montado uma vez numa peça escondida da página, com o MESMO html e o MESMO estilo
// (estilo.css, tema.css e o visual escolhido), e copiado para uma figurinha (sprite) que o canvas carimba em cada lugar.
// Balões, fichas e cliques continuam (o Leaflet acha o ícone pelo retângulo dele).
// Ajustes › "Mapa leve" desliga (fica guardado neste aparelho); desligado, tudo volta a ser como era (L.marker).
let MAPA_LEVE = true;
try { MAPA_LEVE = localStorage.getItem("hs3_mapa_leve") !== "0"; } catch {}

const mlSprites = new Map();     // html + tamanho -> figurinha
const mlImagens = new Map();     // url -> Promise<Image>
let mlRend = null, mlHost = null, mlPedido = 0;

function mlRenderer() {
  if (mlRend) return mlRend;
  // painel logo abaixo dos marcadores (600): você, animais, cão e pino continuam por cima, como antes
  if (!mapa.getPane("iconesLeves")) mapa.createPane("iconesLeves").style.zIndex = 590;
  const R = L.Canvas.extend({
    // desenha na ordem dos marcadores do Leaflet: mais ao sul por cima, somado ao zIndexOffset
    _ordenar() {
      const l = [];
      for (let o = this._drawFirst; o; o = o.next) l.push(o.layer);
      l.sort((a, b) => ((a._point ? a._point.y : 0) + (a.options.zIndexOffset || 0)) - ((b._point ? b._point.y : 0) + (b.options.zIndexOffset || 0)));
      this._ordem = l;
      return l;
    },
    _draw() {
      const b = this._redrawBounds;
      this._ctx.save();
      if (b) { const s = b.getSize(); this._ctx.beginPath(); this._ctx.rect(b.min.x, b.min.y, s.x, s.y); this._ctx.clip(); }
      this._drawing = true;
      for (const c of this._ordenar()) if (!b || (c._pxBounds && c._pxBounds.intersects(b))) c._updatePath();
      this._drawing = false;
      this._ctx.restore();
    },
    _acharNoPonto(p) {
      const l = this._ordem || this._ordenar();
      for (let i = l.length - 1; i >= 0; i--) if (l[i].options.interactive && l[i]._containsPoint(p)) return l[i];
      return null;
    },
    _onClick(e) {
      const c = this._acharNoPonto(this._map.mouseEventToLayerPoint(e));
      const vale = c && !((e.type === "click" || e.type === "preclick") && this._map._draggableMoved(c));
      this._fireEvent(vale ? [c] : false, e);
    },
    _handleMouseHover(e, p) {
      if (this._mouseHoverThrottled) return;
      const c = this._acharNoPonto(p);
      if (c !== this._hoveredLayer) {
        this._handleMouseOut(e);
        if (c) { L.DomUtil.addClass(this._container, "leaflet-interactive"); this._fireEvent([c], e, "mouseover"); this._hoveredLayer = c; }
      }
      this._fireEvent(this._hoveredLayer ? [this._hoveredLayer] : false, e);
      this._mouseHoverThrottled = true;
      setTimeout(() => { this._mouseHoverThrottled = false; }, 32);
    },
  });
  mlRend = new R({ pane: "iconesLeves", padding: 0.4, tolerance: 0 });
  // trocou o visual do app (Ajustes › Visual): refaz as figurinhas com o estilo novo (só se o estilo dos ícones mudou de fato)
  const refazer = () => {
    const a = mlAssinaturaEstilo();
    if (a && a !== mlAssin) { mlAssin = a; mlSprites.clear(); mlReprojetar(); }
  };
  new MutationObserver(refazer).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  new MutationObserver(() => setTimeout(refazer, 300)).observe(document.head, { childList: true });
  // figurinha medida com o mapa escondido (outra aba, no celular): tenta de novo quando o mapa aparecer
  setInterval(() => { if (mlProvisorias && mapa.getContainer().offsetWidth) { mlProvisorias = false; mlReprojetar(); } }, 1000);
  return mlRend;
}

let mlAssin = "", mlProvisorias = false;
function mlAssinaturaEstilo() {
  if (!mlHost || !mapa.getContainer().offsetWidth) return "";
  const t = L.DomUtil.create("div", "", mlHost);
  t.innerHTML = '<div class="mk-zona comer"></div><div class="mk-bando vivo"><b>1</b></div><div class="mk-poi lugar"></div><div class="selo-ocupada">1</div>';
  const a = [...t.querySelectorAll("*")].map(e => { const c = getComputedStyle(e); return [c.backgroundColor, c.borderTopColor, c.borderTopWidth, c.boxShadow, c.width, c.color, c.fontFamily].join(); }).join("|");
  t.remove();
  return a;
}
function mlReprojetar() {
  if (!mlRend || !mlRend._map) return;
  for (const id in mlRend._layers) mlRend._layers[id]._project();
  mlRedesenhar();
}
function mlRedesenhar() {
  if (mlPedido || !mlRend || !mlRend._map) return;
  mlPedido = requestAnimationFrame(() => { mlPedido = 0; mlRend._redrawBounds = null; mlRend._redraw(); });
}

function mlImagem(url) {
  if (!mlImagens.has(url)) mlImagens.set(url, new Promise(ok => { const im = new Image(); im.onload = () => ok(im); im.onerror = () => ok(null); im.src = url; }));
  return mlImagens.get(url);
}

const mlPx = v => parseFloat(v) || 0;
function mlRaio(v, w, h) {
  const s = String(v || "0").split(" ")[0];
  const r = s.endsWith("%") ? Math.min(w, h) * parseFloat(s) / 100 : parseFloat(s) || 0;
  return Math.max(0, Math.min(r, w / 2, h / 2));
}
function mlCaixa(ctx, x, y, w, h, r) { ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(x, y, w, h, r); else ctx.rect(x, y, w, h); }
function mlSombras(txt) {   // "rgba(0, 0, 0, 0.6) 0px 0px 0px 1.5px, rgba(...) 0px 2px 4px" -> lista
  if (!txt || txt === "none") return [];
  const partes = [];
  let nivel = 0, ini = 0;
  for (let i = 0; i < txt.length; i++) {
    if (txt[i] === "(") nivel++; else if (txt[i] === ")") nivel--;
    else if (txt[i] === "," && !nivel) { partes.push(txt.slice(ini, i)); ini = i + 1; }
  }
  partes.push(txt.slice(ini));
  return partes.map(p => {
    if (/inset/.test(p)) return null;
    const cor = (p.match(/rgba?\([^)]*\)|#[0-9a-f]+/i) || ["rgba(0,0,0,.5)"])[0];
    const n = p.replace(cor, "").trim().split(/\s+/).map(mlPx);
    return { cor, x: n[0] || 0, y: n[1] || 0, blur: n[2] || 0, spread: n[3] || 0 };
  }).filter(Boolean);
}

// monta a peça escondida e mede tudo (síncrono); a pintura espera as imagens (silhuetas e svg) e avisa o canvas
function mlSprite(icon) {
  const o = icon.options, tam = L.point(o.iconSize || [12, 12]);
  const chave = `${o.className || ""}|${tam.x}x${tam.y}|${o.html}`;
  let sp = mlSprites.get(chave);
  if (sp) return sp;
  if (!mlHost) {
    mlHost = L.DomUtil.create("div", "", mapa.getContainer());
    mlHost.style.cssText = "position:absolute;left:-30000px;top:0;pointer-events:none";
  }
  const emb = L.DomUtil.create("div", `leaflet-marker-icon ${o.className || ""}`, mlHost);
  emb.style.cssText = `position:absolute;left:0;top:0;width:${tam.x}px;height:${tam.y}px`;
  emb.innerHTML = o.html || "";
  const base = emb.getBoundingClientRect();
  const raiz = emb.firstElementChild || emb;
  const rr = raiz.getBoundingClientRect();
  if (!rr.width || !mapa.getContainer().offsetWidth) {   // mapa escondido: não guarda; mede de novo quando aparecer
    emb.remove();
    mlProvisorias = true;
    return { ox: 0, oy: 0, w: tam.x, h: tam.y, canvas: null, hit: { x: 0, y: 0, w: tam.x, h: tam.y } };
  }
  if (!mlAssin) mlAssin = mlAssinaturaEstilo();
  const M = 16;   // folga para sombras, anéis e o número dos bandos
  const caixas = [rr, ...[...raiz.querySelectorAll("*")].map(e => e.getBoundingClientRect())];
  const minX = Math.min(...caixas.map(r => r.left)) - base.left - M, minY = Math.min(...caixas.map(r => r.top)) - base.top - M;
  const maxX = Math.max(...caixas.map(r => r.right)) - base.left + M, maxY = Math.max(...caixas.map(r => r.bottom)) - base.top + M;
  sp = { ox: minX, oy: minY, w: maxX - minX, h: maxY - minY, canvas: null,
    hit: { x: rr.left - base.left, y: rr.top - base.top, w: rr.width, h: rr.height } };
  mlSprites.set(chave, sp);
  const esc = Math.min(3, Math.max(2, Math.ceil(window.devicePixelRatio || 1)));
  const cv = document.createElement("canvas");
  cv.width = Math.ceil(sp.w * esc); cv.height = Math.ceil(sp.h * esc);
  const ctx = cv.getContext("2d");
  ctx.scale(esc, esc);
  ctx.translate(-minX, -minY);
  // cada pedaço vira um passo; os passos com imagem esperam a imagem, e tudo é pintado na ordem da página
  // (fundo, silhueta, número por cima)
  const passos = [];
  const pilha = [ctx];
  const C = () => pilha[pilha.length - 1];
  const medir = (el) => {
    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden") return;
    const r = el.getBoundingClientRect(), x = r.left - base.left, y = r.top - base.top, w = r.width, h = r.height;
    const a = parseFloat(cs.opacity);
    const grupo = a < 1 && el.children.length > 0;
    if (grupo) {   // opacidade num elemento com filhos: pinta tudo numa camada e aplica a opacidade de uma vez
      passos.push({ img: null, fn: () => {
        const t = document.createElement("canvas"); t.width = cv.width; t.height = cv.height;
        const tc = t.getContext("2d"); tc.setTransform(C().getTransform()); pilha.push(tc);
      } });
    }
    const fecharGrupo = () => { if (grupo) passos.push({ img: null, fn: () => {
      const t = pilha.pop().canvas, c = C();
      c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalAlpha = a; c.drawImage(t, 0, 0); c.restore();
    } }); };
    const aProprio = grupo ? 1 : a;
    if (el.tagName.toLowerCase() === "svg") {
      const cl = el.cloneNode(true);
      cl.setAttribute("xmlns", "http://www.w3.org/2000/svg");
      cl.setAttribute("width", w); cl.setAttribute("height", h);
      const orig = [el, ...el.querySelectorAll("*")], copia = [cl, ...cl.querySelectorAll("*")];
      orig.forEach((e, i) => {
        const c = getComputedStyle(e);
        copia[i].setAttribute("style", `fill:${c.fill};fill-opacity:${c.fillOpacity};stroke:${c.stroke};stroke-width:${c.strokeWidth};stroke-linecap:${c.strokeLinecap};stroke-linejoin:${c.strokeLinejoin};stroke-opacity:${c.strokeOpacity}`);
      });
      const url = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(cl));
      passos.push({ img: mlImagem(url), fn: im => { if (im) { const c = C(); c.save(); c.globalAlpha = aProprio; c.drawImage(im, x, y, w, h); c.restore(); } } });
      fecharGrupo();
      return;
    }
    if (el.tagName.toLowerCase() === "img") {   // 14/12: ícone do próprio jogo (imagem pronta, no tamanho da caixa)
      const src = el.currentSrc || el.src;
      passos.push({ img: mlImagem(src), fn: im => {
        if (!im || !w || !h) return;
        const k = Math.min(w / im.width, h / im.height);
        const c = C(); c.save(); c.globalAlpha = aProprio;
        c.drawImage(im, x + (w - im.width * k) / 2, y + (h - im.height * k) / 2, im.width * k, im.height * k); c.restore();
      } });
      fecharGrupo();
      return;
    }
    const mascara = cs.webkitMaskImage || cs.maskImage || "";
    const urlM = (mascara.match(/url\(["']?([^"')]+)["']?\)/) || [])[1];
    if (urlM) {   // silhueta (.sil-img): a imagem recorta a cor do texto
      const cor = cs.backgroundColor;
      passos.push({ img: mlImagem(urlM), fn: im => {
        if (!im || !w || !h) return;
        const t = document.createElement("canvas");
        t.width = Math.ceil(w * esc); t.height = Math.ceil(h * esc);
        const tc = t.getContext("2d");
        const k = Math.min(t.width / im.width, t.height / im.height);   // contain, no centro
        tc.drawImage(im, (t.width - im.width * k) / 2, (t.height - im.height * k) / 2, im.width * k, im.height * k);
        tc.globalCompositeOperation = "source-in"; tc.fillStyle = cor; tc.fillRect(0, 0, t.width, t.height);
        const c = C(); c.save(); c.globalAlpha = aProprio; c.drawImage(t, x, y, w, h); c.restore();
      } });
      fecharGrupo();
      return;
    }
    const rad = mlRaio(cs.borderTopLeftRadius, w, h);
    const bw = mlPx(cs.borderTopWidth), estilo = cs.borderTopStyle, corBorda = cs.borderTopColor;
    const temBorda = bw > 0 && estilo !== "none" && estilo !== "hidden";
    const fundo = cs.backgroundColor, temFundo = fundo && !/rgba\(.*,\s*0\)$/.test(fundo) && fundo !== "transparent";
    const sombras = mlSombras(cs.boxShadow).reverse();
    const texto = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join("").trim();
    const fonte = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`, corTexto = cs.color;
    passos.push({ img: null, fn: () => {
      const ctx = C();
      ctx.save();
      ctx.globalAlpha = aProprio;
      if (sombras.length) {   // a sombra do navegador fica só do lado de fora da caixa (não escurece fundo translúcido)
        ctx.save();
        ctx.beginPath(); ctx.rect(x - 200, y - 200, w + 400, h + 400);
        if (ctx.roundRect) ctx.roundRect(x, y, w, h, rad); else ctx.rect(x, y, w, h);
        ctx.clip("evenodd");
      for (const s of sombras) {
        ctx.save();
        if (s.blur > 0) {   // sombra borrada: desenha a forma longe e traz só a sombra (o canvas não escala sombra)
          const longe = 10000;
          ctx.shadowColor = s.cor; ctx.shadowBlur = s.blur * esc; ctx.shadowOffsetX = (s.x + longe) * esc; ctx.shadowOffsetY = s.y * esc;
          ctx.fillStyle = "#000";
          mlCaixa(ctx, x - s.spread - longe, y - s.spread, w + 2 * s.spread, h + 2 * s.spread, rad + s.spread); ctx.fill();
        } else {
          ctx.fillStyle = s.cor;
          mlCaixa(ctx, x + s.x - s.spread, y + s.y - s.spread, w + 2 * s.spread, h + 2 * s.spread, rad + s.spread); ctx.fill();
        }
        ctx.restore();
      }
      ctx.restore();
      }
      if (temFundo) { ctx.fillStyle = fundo; mlCaixa(ctx, x, y, w, h, rad); ctx.fill(); }
      if (temBorda) {
        ctx.strokeStyle = corBorda; ctx.lineWidth = bw;
        if (estilo === "dashed") ctx.setLineDash([bw * 2.2, bw * 1.6]); else if (estilo === "dotted") ctx.setLineDash([bw, bw]);
        mlCaixa(ctx, x + bw / 2, y + bw / 2, w - bw, h - bw, Math.max(0, rad - bw / 2)); ctx.stroke();
      }
      if (texto) {
        ctx.fillStyle = corTexto; ctx.font = fonte;
        ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(texto, x + w / 2, y + h / 2 + 0.5);
      }
      ctx.restore();
    } });
    for (const f of el.children) medir(f);
    fecharGrupo();
  };
  medir(raiz);
  emb.remove();
  Promise.all([document.fonts ? document.fonts.ready : null, ...passos.map(p => p.img)]).then(([, ...ims]) => { passos.forEach((p, i) => p.fn(ims[i])); sp.canvas = cv; mlRedesenhar(); });
  return sp;
}

const IconeLeve = L.CircleMarker.extend({
  options: { bubblingMouseEvents: false, interactive: true, radius: 10 },
  initialize(ll, op) {
    L.CircleMarker.prototype.initialize.call(this, ll, Object.assign({}, op, { renderer: mlRenderer() }));
  },
  _sp() { return mlSprite(this.options.icon); },
  _ancora() {
    const o = this.options.icon.options, t = L.point(o.iconSize || [12, 12]);
    return o.iconAnchor ? L.point(o.iconAnchor) : t.divideBy(2);
  },
  _updateBounds() {
    const sp = this._sp(), a = this._ancora(), p = this._point;
    const x = p.x - a.x + sp.ox, y = p.y - a.y + sp.oy;
    this._pxBounds = L.bounds([x, y], [x + sp.w, y + sp.h]);
  },
  _containsPoint(q) {
    const sp = this._sp(), a = this._ancora(), p = this._point;
    const x = p.x - a.x + sp.hit.x, y = p.y - a.y + sp.hit.y;
    return q.x >= x - 2 && q.x <= x + sp.hit.w + 2 && q.y >= y - 2 && q.y <= y + sp.hit.h + 2;
  },
  _updatePath() {
    const r = this._renderer;
    if (!r._drawing || this._empty()) return;
    const sp = this._sp();
    if (!sp.canvas) return;   // ainda carregando a silhueta: aparece no próximo desenho
    const a = this._ancora(), p = this._point;
    r._ctx.drawImage(sp.canvas, p.x - a.x + sp.ox, p.y - a.y + sp.oy, sp.w, sp.h);
  },
  // mesma conversa de um L.marker
  setIcon(icon) { this.options.icon = icon; return this.redraw(); },
  setZIndexOffset(z) { this.options.zIndexOffset = z; if (this._map) this.redraw(); return this; },
  getElement() { return null; },
  openPopup(ll, op) { return L.CircleMarker.prototype.openPopup.call(this, this.getLatLng(), op); },
});

// marcador do mapa: leve (canvas) ou o de antes, conforme o ajuste
function marcadorMapa(ll, op) {
  return MAPA_LEVE && op && op.icon && op.icon.options && op.icon.options.html != null ? new IconeLeve(ll, op) : L.marker(ll, op);
}
