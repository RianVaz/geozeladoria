/* GeoZeladoria - interface do mapa (Leaflet).
 * Camadas carregadas da API em GeoJSON: limite, setores (bairros), áreas de
 * risco, unidades de atendimento e ocorrências.
 * Ferramentas: cadastro clicando no mapa, busca por raio (C5), área desenhada
 * com Leaflet.draw (C9), mapa de calor, hotspots DBSCAN (C7), cobertura das
 * unidades (C6), proximidade de áreas de risco (C10) e painel com Chart.js.
 */
const API = '/api';
const CENTRO = [-19.8126, -43.1735];   // João Monlevade/MG

// ---------------------------------------------------------------- mapa
const mapa = L.map('mapa', { zoomControl: true }).setView(CENTRO, 13);

const baseOSM = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19, attribution: '&copy; OpenStreetMap'
}).addTo(mapa);
const baseClara = L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
  maxZoom: 19, attribution: '&copy; OpenStreetMap &copy; CARTO'
});
const baseSatelite = L.tileLayer(
  'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
  maxZoom: 19, attribution: 'Tiles &copy; Esri'
});

L.control.scale({ imperial: false }).addTo(mapa);

// --------------------------------------------------------- utilitários
async function api(url, opcoes = {}) {
  const r = await fetch(url, {
    ...opcoes,
    headers: opcoes.body ? { 'Content-Type': 'application/json' } : undefined,
  });
  if (r.status === 204) return null;
  const corpo = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = typeof corpo.detail === 'string' ? corpo.detail
      : Array.isArray(corpo.detail) ? corpo.detail.map(d => d.msg).join('; ') : `${r.status}`;
    throw new Error(msg);
  }
  return corpo;
}
const getJSON = (url) => api(url);
const enviar = (url, metodo, dados) => api(url, { method: metodo, body: JSON.stringify(dados) });

const esc = (s) => String(s ?? '').replace(/[&<>"']/g,
  c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const linha = (k, v) => `<tr><td>${k}</td><td>${v ?? '–'}</td></tr>`;
const fmtData = (iso) => iso ? new Date(iso).toLocaleDateString('pt-BR') : '–';
const fmtNum = (n, casas = 0) => Number(n).toLocaleString('pt-BR', { maximumFractionDigits: casas });
const STATUS = { aberta: 'Aberta', em_andamento: 'Em andamento', resolvida: 'Resolvida' };
const $ = (id) => document.getElementById(id);
let categorias = [];

function avisar(msg, erro = false) {
  const el = $('dica');
  el.textContent = msg;
  el.classList.toggle('erro', erro);
}

function mostrarResultado(html) {
  $('secao-resultado').classList.toggle('oculto', !html);
  $('resultado').innerHTML = html || '';
}

// Polígonos (setores, áreas de risco, buffers) cobrem o mapa: com uma ferramenta
// ativa o clique deve ir para o mapa, e não abrir o popup do polígono.
let modo = null;
const ferramentaDeClique = () => modo !== null;   // qualquer ferramenta ativa
function popupSeLivre(layer, conteudo, largura = 200) {
  layer.on('click', ev => {
    if (ferramentaDeClique()) return;          // o evento segue para o mapa
    L.popup({ minWidth: largura }).setLatLng(ev.latlng)
      .setContent(typeof conteudo === 'function' ? conteudo() : conteudo).openOn(mapa);
  });
}

// ------------------------------------------------------ limite municipal
const camadaLimite = L.geoJSON(null, {
  style: { color: '#102a43', weight: 2.5, fill: false, dashArray: '8 4' },
  interactive: false,
}).addTo(mapa);

// ------------------------------------------------- bairros (coroplético)
const CLASSES = [
  { max: 3,        cor: '#edf8fb', rotulo: 'até 3' },
  { max: 4.5,      cor: '#b3cde3', rotulo: '3 – 4,5' },
  { max: 6,        cor: '#8c96c6', rotulo: '4,5 – 6' },
  { max: Infinity, cor: '#88419d', rotulo: 'acima de 6' },
];
const corDensidade = (d) => CLASSES.find(c => d <= c.max).cor;

const camadaBairros = L.geoJSON(null, {
  style: f => ({
    color: '#4a5568', weight: 1, fillOpacity: 0.4,
    fillColor: corDensidade(f.properties.ocorrencias_por_km2 ?? 0),
  }),
  onEachFeature: (f, layer) => {
    const p = f.properties;
    popupSeLivre(layer, `<div class="popup"><h3>${esc(p.nome)}</h3><table>
      ${linha('População', p.populacao?.toLocaleString('pt-BR'))}
      ${linha('Área', `${p.area_km2} km²`)}
      ${linha('Ocorrências', p.total_ocorrencias)}
      ${linha('Pendentes', p.ocorrencias_pendentes)}
      ${linha('Densidade', `${p.ocorrencias_por_km2} /km²`)}
    </table></div>`);
    layer.bindTooltip(esc(p.nome), { sticky: true });
    layer.on({
      mouseover: e => { if (!ferramentaDeClique()) e.target.setStyle({ weight: 3, color: '#0b5563' }); },
      mouseout:  e => camadaBairros.resetStyle(e.target),
    });
  },
}).addTo(mapa);

$('legenda-bairros').innerHTML = CLASSES
  .map(c => `<li><span class="sw quad" style="background:${c.cor}"></span>${c.rotulo}</li>`).join('');

// ------------------------------------------------------ áreas de risco
const camadaRisco = L.geoJSON(null, {
  style: f => ({
    color: '#c92a2a', weight: 1.5, dashArray: '4 3',
    fillColor: '#e03131', fillOpacity: { alto: 0.35, medio: 0.25, baixo: 0.15 }[f.properties.nivel],
  }),
  onEachFeature: (f, layer) => {
    const p = f.properties;
    popupSeLivre(layer, `<div class="popup"><h3>${esc(p.descricao)}</h3><table>
      ${linha('Tipo', esc(p.tipo))}${linha('Nível de risco', esc(p.nivel))}</table></div>`);
  },
}).addTo(mapa);

// ----------------------------------------------- unidades de atendimento
const iconeUnidade = L.divIcon({ className: 'icone-unidade', html: 'U', iconSize: [22, 22] });
const camadaUnidades = L.geoJSON(null, {
  pointToLayer: (f, latlng) => L.marker(latlng, { icon: iconeUnidade }),
  onEachFeature: (f, layer) => layer.bindPopup(
    `<div class="popup"><h3>${esc(f.properties.nome)}</h3>${esc(f.properties.tipo)}</div>`),
}).addTo(mapa);

// --------------------------------------------------------- ocorrências
function popupOcorrencia(p) {
  const div = document.createElement('div');
  div.className = 'popup';
  div.innerHTML = `<h3>${esc(p.categoria)} <small>#${p.id}</small></h3><table>
      ${linha('Descrição', esc(p.descricao))}
      ${linha('Registrada em', fmtData(p.data_registro))}
      ${linha('Setor', esc(p.bairro))}
      ${linha('Área de risco', p.em_area_risco ? '<span class="tag-risco">Sim</span>' : 'Não')}
      ${linha('Unidade mais próxima', `${esc(p.unidade_proxima)} (${p.distancia_unidade_m} m)`)}
    </table>
    <div class="acoes">
      <label>Status
        <select class="sel-status">
          ${Object.entries(STATUS).map(([v, t]) =>
            `<option value="${v}" ${v === p.status ? 'selected' : ''}>${t}</option>`).join('')}
        </select>
      </label>
      <button type="button" class="btn-editar">Editar descrição</button>
      <button type="button" class="btn-excluir perigo">Excluir</button>
    </div>`;
  div.querySelector('.sel-status').addEventListener('change', async (e) => {
    try {
      await enviar(`${API}/ocorrencias/${p.id}/status`, 'PATCH', { status: e.target.value });
      avisar(`Ocorrência #${p.id}: status alterado para "${STATUS[e.target.value]}".`);
      await recarregarDados();
    } catch (err) { avisar(err.message, true); }
  });
  div.querySelector('.btn-editar').addEventListener('click', () => {
    const acoes = div.querySelector('.acoes');
    acoes.innerHTML = `<label>Descrição<textarea rows="3" maxlength="500">${esc(p.descricao)}</textarea></label>
      <button type="button" class="btn-salvar">Salvar</button><button type="button" class="btn-cancelar">Cancelar</button>
      <p class="mini erro"></p>`;
    acoes.querySelector('.btn-cancelar').addEventListener('click', () => mapa.closePopup());
    acoes.querySelector('.btn-salvar').addEventListener('click', async () => {
      const nova = acoes.querySelector('textarea').value.trim();
      try {
        await enviar(`${API}/ocorrencias/${p.id}`, 'PUT', { descricao: nova });
        mapa.closePopup();
        avisar(`Ocorrência #${p.id} atualizada.`);
        await recarregarDados();
      } catch (err) { acoes.querySelector('.erro').textContent = err.message; }
    });
  });
  div.querySelector('.btn-excluir').addEventListener('click', async (e) => {
    const b = e.currentTarget;
    if (!b.dataset.confirmar) {            // 1º clique pede confirmação
      b.dataset.confirmar = '1';
      b.textContent = 'Confirmar exclusão';
      return;
    }
    try {
      await api(`${API}/ocorrencias/${p.id}`, { method: 'DELETE' });
      mapa.closePopup();
      avisar(`Ocorrência #${p.id} excluída.`);
      await recarregarDados();
    } catch (err) { avisar(err.message, true); }
  });
  return div;
}

const camadaOcorrencias = L.geoJSON(null, {
  pointToLayer: (f, latlng) => L.circleMarker(latlng, {
    radius: 6, weight: 1.5, color: '#fff', fillOpacity: 0.95,
    fillColor: f.properties.cor,
    dashArray: f.properties.status === 'resolvida' ? '2 2' : null,
  }),
  onEachFeature: (f, layer) => popupSeLivre(layer, () => popupOcorrencia(f.properties), 260),
}).addTo(mapa);

// ------------------------------------------- camadas de análise / resultado
const camadaResultado = L.featureGroup().addTo(mapa);   // raio, polígono
const camadaCalor = L.heatLayer([], { radius: 28, blur: 20, maxZoom: 16,
  gradient: { 0.3: '#2b83ba', 0.55: '#ffffbf', 0.8: '#fdae61', 1: '#d7191c' } });
const camadaClusters = L.geoJSON(null, {
  style: { color: '#6a1b9a', weight: 2, fillColor: '#ab47bc', fillOpacity: 0.25 },
  onEachFeature: (f, layer) => {
    const p = f.properties;
    popupSeLivre(layer, `<div class="popup"><h3>Hotspot ${p.grupo}</h3><table>
      ${linha('Ocorrências', p.ocorrencias)}${linha('Mais frequente', esc(p.categoria_predominante))}
      ${linha('Área', `${fmtNum(p.area_ha, 2)} ha`)}</table></div>`);
    layer.bindTooltip(`${p.ocorrencias}`, { permanent: true, direction: 'center', className: 'rotulo-cluster' });
  },
});
const camadaCobertura = L.geoJSON(null, {
  style: { color: '#0b7285', weight: 1, fillColor: '#15aabf', fillOpacity: 0.12 },
  onEachFeature: (f, layer) => popupSeLivre(layer, `<div class="popup"><h3>${esc(f.properties.nome)}</h3>
    ${f.properties.pendentes_cobertas} ocorrência(s) pendente(s) dentro do raio</div>`),
});
const camadaDescobertas = L.geoJSON(null, {
  pointToLayer: (f, latlng) => L.circleMarker(latlng, {
    radius: 10, weight: 2.5, color: '#e8590c', fill: false, interactive: false }),
});
const camadaProxRisco = L.geoJSON(null, {
  pointToLayer: (f, latlng) => L.circleMarker(latlng, {
    radius: 11, weight: 2.5, color: '#c92a2a', fill: false }),
  onEachFeature: (f, layer) => layer.bindTooltip(
    `${f.properties.distancia_m} m de: ${esc(f.properties.area_risco)}`),
});

L.control.layers(
  { 'OpenStreetMap': baseOSM, 'Mapa claro': baseClara, 'Satélite': baseSatelite },
  { 'Limite municipal': camadaLimite, 'Setores censitários': camadaBairros,
    'Áreas de risco': camadaRisco, 'Unidades de atendimento': camadaUnidades,
    'Ocorrências': camadaOcorrencias },
  { collapsed: true }
).addTo(mapa);

// ------------------------------------------------------------ carregar
async function carregarOcorrencias() {
  const params = new URLSearchParams();
  const cat = $('filtro-categoria').value;
  const st = $('filtro-status').value;
  if (cat) params.set('categoria_id', cat);
  if (st) params.set('status', st);
  const fc = await getJSON(`${API}/camadas/ocorrencias?${params}`);
  camadaOcorrencias.clearLayers().addData(fc);
  $('contador').textContent = `${fc.features.length} ocorrência(s) exibida(s)`;
}

async function carregarBairros() {
  camadaBairros.clearLayers().addData(await getJSON(`${API}/camadas/bairros`));
  camadaBairros.bringToBack();
}

// Depois de cadastrar/editar/excluir: atualiza tudo que depende das ocorrências
async function recarregarDados() {
  await Promise.all([carregarOcorrencias(), carregarBairros()]);
  await Promise.all([
    $('chk-calor').checked && atualizarCalor(),
    $('chk-clusters').checked && atualizarClusters(),
    $('chk-cobertura').checked && atualizarCobertura(),
    $('chk-risco').checked && atualizarProxRisco(),
  ]);
  if (!$('modal').classList.contains('oculto')) await abrirEstatisticas();
}

async function iniciar() {
  try {
    const [cats, limite, riscos, unidades] = await Promise.all([
      getJSON(`${API}/categorias`),
      getJSON(`${API}/camadas/limite`),
      getJSON(`${API}/camadas/areas-risco`),
      getJSON(`${API}/camadas/unidades`),
    ]);
    categorias = cats;
    const sel = $('filtro-categoria');
    cats.forEach(c => sel.add(new Option(c.nome, c.id)));
    $('legenda-categorias').innerHTML = cats
      .map(c => `<li><span class="sw" style="background:${c.cor}"></span>${esc(c.nome)}</li>`).join('');

    camadaLimite.addData(limite);
    camadaRisco.addData(riscos);
    camadaUnidades.addData(unidades);
    await Promise.all([carregarBairros(), carregarOcorrencias()]);

    if (camadaLimite.getLayers().length) mapa.fitBounds(camadaLimite.getBounds(), { padding: [10, 10] });
  } catch (err) {
    console.error(err);
    $('contador').textContent = 'Erro ao carregar dados. A API e o banco estão rodando?';
  }
}

$('filtro-categoria').addEventListener('change', carregarOcorrencias);
$('filtro-status').addEventListener('change', carregarOcorrencias);

// =====================================================================
// Ferramentas (um modo por vez)
// =====================================================================
// Desenho de polígono: cada clique no mapa adiciona um vértice; "Concluir área"
// (ou clicar no primeiro vértice / dar duplo clique) fecha o polígono.
// (O Leaflet.draw 1.0.4 não registra os cliques com o Leaflet 1.9, por isso
// o desenho é feito aqui com os eventos do próprio Leaflet.)
const desenho = { vertices: [], camada: L.layerGroup().addTo(mapa) };
function redesenhar() {
  desenho.camada.clearLayers();
  const v = desenho.vertices;
  if (v.length > 1) L.polygon(v, { color: '#1864ab', weight: 2, dashArray: '5 4',
    fillOpacity: 0.08, interactive: false }).addTo(desenho.camada);
  v.forEach((ll, i) => {
    const m = L.circleMarker(ll, { radius: i === 0 ? 7 : 5, color: '#1864ab', weight: 2,
      fillColor: '#fff', fillOpacity: 1, bubblingMouseEvents: false }).addTo(desenho.camada);
    if (i === 0) m.on('click', concluirPoligono);
  });
  $('btn-concluir').disabled = v.length < 3;
}
function reiniciarDesenho() { desenho.vertices = []; redesenhar(); }

const DICAS = {
  cadastro: 'Clique no mapa, dentro do limite do município, para registrar a ocorrência.',
  raio: 'Clique no mapa para buscar as ocorrências ao redor do ponto (C5 – ST_DWithin).',
  poligono: 'Clique no mapa para marcar os vértices; depois clique em "Concluir área" ou no primeiro vértice (C9 – ST_Within).',
};

function definirModo(novo) {
  modo = modo === novo ? null : novo;
  document.querySelectorAll('.ferramenta').forEach(b =>
    b.classList.toggle('ativo', b.dataset.modo === modo));
  $('campo-raio').classList.toggle('oculto', modo !== 'raio');
    $('mapa').classList.toggle('mira', modo !== null);
  $('acoes-desenho').classList.toggle('oculto', modo !== 'poligono');
  reiniciarDesenho();
  if (modo === 'poligono') mapa.doubleClickZoom.disable(); else mapa.doubleClickZoom.enable();
  avisar(modo ? DICAS[modo] : 'Escolha uma ferramenta.');
}

document.querySelectorAll('.ferramenta').forEach(b =>
  b.addEventListener('click', () => definirModo(b.dataset.modo)));

$('btn-limpar').addEventListener('click', () => {
  camadaResultado.clearLayers();
  mostrarResultado('');
  if (modo) definirModo(modo);   // desliga o modo atual
});

$('raio').addEventListener('input', e => { $('raio-valor').textContent = e.target.value; });

mapa.on('click', e => {
  $('coord').textContent = `Lat ${e.latlng.lat.toFixed(6)}, Lon ${e.latlng.lng.toFixed(6)}`;
  if (modo === 'cadastro') abrirCadastro(e.latlng);
  else if (modo === 'raio') buscarRaio(e.latlng);
  else if (modo === 'poligono') { desenho.vertices.push(e.latlng); redesenhar(); }
});
mapa.on('dblclick', e => { if (modo === 'poligono' && desenho.vertices.length >= 3) concluirPoligono(); });


// ---------------------------------------------------- cadastro no mapa
async function abrirCadastro(latlng) {
  let v;
  try {
    v = await getJSON(`${API}/validar-ponto?lat=${latlng.lat}&lon=${latlng.lng}`);
  } catch (err) { avisar(err.message, true); return; }
  if (!v.dentro) {
    L.popup().setLatLng(latlng)
      .setContent('<div class="popup"><strong>Fora do município.</strong><br>O banco só aceita ocorrências dentro do limite de João Monlevade (ST_Within).</div>')
      .openOn(mapa);
    return;
  }
  const form = document.createElement('form');
  form.className = 'popup form-cadastro';
  form.innerHTML = `<h3>Nova ocorrência</h3>
    <p class="mini">Setor: ${esc(v.bairro)}<br>${latlng.lat.toFixed(5)}, ${latlng.lng.toFixed(5)}</p>
    <label>Categoria<select name="categoria" required>
      ${categorias.map(c => `<option value="${c.id}">${esc(c.nome)}</option>`).join('')}</select></label>
    <label>Descrição<textarea name="descricao" rows="3" minlength="3" maxlength="500" required></textarea></label>
    <button type="submit">Salvar</button>
    <p class="mini erro"></p>`;
  const popup = L.popup({ minWidth: 240 }).setLatLng(latlng).setContent(form).openOn(mapa);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    try {
      const nova = await enviar(`${API}/ocorrencias`, 'POST', {
        categoria_id: Number(form.categoria.value),
        descricao: form.descricao.value.trim(),
        latitude: latlng.lat, longitude: latlng.lng,
      });
      mapa.closePopup(popup);
      avisar(`Ocorrência #${nova.id} registrada no setor ${nova.bairro}` +
        `${nova.em_area_risco ? ' (DENTRO de área de risco)' : ''}. ` +
        `Unidade mais próxima: ${nova.unidade_proxima} (${nova.distancia_unidade_m} m).`);
      await recarregarDados();
    } catch (err) { form.querySelector('.erro').textContent = err.message; }
  });
}

// ------------------------------------------------- C5: busca por raio
function listaOcorrencias(features, extra = (p) => '') {
  if (!features.length) return '<p class="mini">Nenhuma ocorrência encontrada.</p>';
  return `<ul class="lista">${features.slice(0, 60).map(f => {
    const p = f.properties;
    const [lon, lat] = f.geometry.coordinates;
    return `<li data-lat="${lat}" data-lon="${lon}"><span class="sw" style="background:${p.cor}"></span>
      <span>#${p.id} ${esc(p.categoria)} – ${STATUS[p.status]}${extra(p)}</span></li>`;
  }).join('')}</ul>${features.length > 60 ? `<p class="mini">… e mais ${features.length - 60}.</p>` : ''}`;
}

$('resultado').addEventListener('click', e => {
  const li = e.target.closest('li[data-lat]');
  if (li) mapa.setView([+li.dataset.lat, +li.dataset.lon], 17);
});

async function buscarRaio(latlng) {
  const raio = Number($('raio').value);
  try {
    const fc = await getJSON(`${API}/consultas/raio?lat=${latlng.lat}&lon=${latlng.lng}&raio_m=${raio}`);
    camadaResultado.clearLayers();
    L.circle(latlng, { radius: raio, color: '#1864ab', weight: 2, fillOpacity: 0.08 }).addTo(camadaResultado);
    L.geoJSON(fc, { pointToLayer: (f, ll) => L.circleMarker(ll, {
      radius: 9, color: '#1864ab', weight: 2.5, fill: false, interactive: false }) }).addTo(camadaResultado);
    mostrarResultado(`<p><strong>${fc.features.length}</strong> ocorrência(s) a até ${fmtNum(raio)} m
      <span class="mini">(ST_DWithin com geography)</span></p>
      ${listaOcorrencias(fc.features, p => ` · ${fmtNum(p.distancia_m)} m`)}`);
  } catch (err) { avisar(err.message, true); }
}

// ------------------------------------------- C9: polígono desenhado
async function concluirPoligono() {
  if (desenho.vertices.length < 3) return;
  const poligono = L.polygon(desenho.vertices, { color: '#1864ab', weight: 2, fillOpacity: 0.1, interactive: false });
  const geometry = poligono.toGeoJSON().geometry;
  definirModo('poligono');   // desliga a ferramenta (e limpa o rascunho)
  try {
    const fc = await enviar(`${API}/consultas/poligono`, 'POST', { geometry });
    camadaResultado.clearLayers();
    poligono.addTo(camadaResultado);
    L.geoJSON(fc, { pointToLayer: (f, ll) => L.circleMarker(ll, {
      radius: 9, color: '#1864ab', weight: 2.5, fill: false, interactive: false }) }).addTo(camadaResultado);
    const r = fc.resumo;
    mostrarResultado(`<p><strong>${fc.features.length}</strong> ocorrência(s) dentro da área de
      ${fmtNum(r.area_km2, 3)} km² <span class="mini">(ST_Within)</span></p>
      <ul class="mini">${r.por_categoria.map(c => `<li>${esc(c.categoria)}: ${c.total}</li>`).join('')}</ul>
      ${listaOcorrencias(fc.features)}`);
  } catch (err) { avisar(err.message, true); }
}
$('btn-concluir').addEventListener('click', concluirPoligono);
$('btn-desfazer').addEventListener('click', () => { desenho.vertices.pop(); redesenhar(); });

// =====================================================================
// Análises espaciais (liga/desliga)
// =====================================================================
async function atualizarCalor() {
  const pts = await getJSON(`${API}/consultas/calor`);
  camadaCalor.setLatLngs(pts.map(p => [p.lat, p.lon, p.peso]));
}
async function atualizarClusters() {
  camadaClusters.clearLayers().addData(await getJSON(`${API}/consultas/clusters`));
}
async function atualizarCobertura() {
  const raio = $('cobertura-raio').value;
  const [cob, desc] = await Promise.all([
    getJSON(`${API}/consultas/cobertura?raio_m=${raio}`),
    getJSON(`${API}/consultas/descobertas?raio_m=${raio}`),
  ]);
  camadaCobertura.clearLayers().addData(cob);
  camadaDescobertas.clearLayers().addData(desc);
  avisar(`Cobertura de ${raio} m: ${fmtNum(cob.resumo.pct_municipio_coberto, 1)}% do município; ` +
    `${cob.resumo.pendentes_descobertas} ocorrência(s) pendente(s) descoberta(s) (laranja).`);
}
async function atualizarProxRisco() {
  const fc = await getJSON(`${API}/consultas/distancia-risco?max_m=100`);
  camadaProxRisco.clearLayers().addData(fc);
  const dentro = fc.features.filter(f => f.properties.distancia_m === 0).length;
  avisar(`${fc.features.length} ocorrência(s) pendente(s) a até 100 m de área de risco (${dentro} dentro).`);
}

function alternar(chk, camadas, atualizar) {
  $(chk).addEventListener('change', async (e) => {
    if (e.target.checked) {
      try { await atualizar(); camadas.forEach(c => c.addTo(mapa)); }
      catch (err) { avisar(err.message, true); e.target.checked = false; }
    } else camadas.forEach(c => mapa.removeLayer(c));
  });
}
alternar('chk-calor', [camadaCalor], atualizarCalor);
alternar('chk-clusters', [camadaClusters], atualizarClusters);
alternar('chk-cobertura', [camadaCobertura, camadaDescobertas], atualizarCobertura);
alternar('chk-risco', [camadaProxRisco], atualizarProxRisco);

$('chk-cobertura').addEventListener('change', e =>
  $('campo-cobertura').classList.toggle('oculto', !e.target.checked));
$('cobertura-raio').addEventListener('input', e => { $('cobertura-valor').textContent = e.target.value; });
$('cobertura-raio').addEventListener('change', () => atualizarCobertura().catch(err => avisar(err.message, true)));

// =====================================================================
// Painel de estatísticas (Chart.js)
// =====================================================================
const graficos = {};
function desenhar(id, config) {
  graficos[id]?.destroy();
  graficos[id] = new Chart($(id), config);
}

async function abrirEstatisticas() {
  const [est, ranking] = await Promise.all([
    getJSON(`${API}/consultas/estatisticas`),
    getJSON(`${API}/consultas/ranking-bairros?limite=10`),
  ]);
  const t = est.totais;
  $('kpis').innerHTML = [
    ['Total', t.total], ['Abertas', t.abertas], ['Em andamento', t.em_andamento],
    ['Resolvidas', t.resolvidas], ['Prazo vencido', t.vencidas], ['Em área de risco', t.em_area_risco],
    ['Tempo médio p/ resolver', `${fmtNum(t.tempo_medio_resolucao_dias ?? 0, 1)} dias`],
  ].map(([k, v]) => `<div class="kpi"><span>${k}</span><strong>${v}</strong></div>`).join('');

  desenhar('graf-categoria', {
    type: 'bar',
    data: {
      labels: est.por_categoria.map(c => c.categoria),
      datasets: [
        { label: 'Pendentes', data: est.por_categoria.map(c => c.pendentes),
          backgroundColor: est.por_categoria.map(c => c.cor) },
        { label: 'Resolvidas', data: est.por_categoria.map(c => c.total - c.pendentes),
          backgroundColor: '#ced4da' },
      ],
    },
    options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false,
      scales: { x: { stacked: true, ticks: { precision: 0 } }, y: { stacked: true } } },
  });
  const CORES_STATUS = { aberta: '#e03131', em_andamento: '#f59f00', resolvida: '#2f9e44' };
  desenhar('graf-status', {
    type: 'doughnut',
    data: {
      labels: est.por_status.map(s => STATUS[s.status]),
      datasets: [{ data: est.por_status.map(s => s.total),
        backgroundColor: est.por_status.map(s => CORES_STATUS[s.status]) }],
    },
    options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } },
  });
  desenhar('graf-mes', {
    type: 'line',
    data: {
      labels: est.por_mes.map(m => m.mes.split('-').reverse().join('/')),
      datasets: [
        { label: 'Registradas', data: est.por_mes.map(m => m.registradas), borderColor: '#1864ab',
          backgroundColor: '#1864ab', tension: 0.25 },
        { label: 'Resolvidas', data: est.por_mes.map(m => m.resolvidas), borderColor: '#2f9e44',
          backgroundColor: '#2f9e44', tension: 0.25 },
      ],
    },
    options: { responsive: true, maintainAspectRatio: false, scales: { y: { ticks: { precision: 0 } } } },
  });

  $('tabela-ranking').innerHTML = `<thead><tr><th>#</th><th>Setor</th><th>Pendentes</th>
      <th>Prazo vencido</th><th>Total</th><th>Área (km²)</th></tr></thead><tbody>
    ${ranking.map((r, i) => `<tr data-id="${r.id}"><td>${i + 1}</td><td>${esc(r.nome)}</td>
      <td>${r.pendentes}</td><td>${r.vencidas}</td><td>${r.total}</td>
      <td>${fmtNum(r.area_km2, 3)}</td></tr>`).join('')}</tbody>`;
  $('modal').classList.remove('oculto');
}

$('btn-estatisticas').addEventListener('click', () =>
  abrirEstatisticas().catch(err => avisar(err.message, true)));
$('modal-fechar').addEventListener('click', () => $('modal').classList.add('oculto'));
$('modal').addEventListener('click', e => { if (e.target.id === 'modal') $('modal').classList.add('oculto'); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') $('modal').classList.add('oculto'); });

// Clicar num setor do ranking: fecha o painel e mostra o setor no mapa
$('tabela-ranking').addEventListener('click', e => {
  const tr = e.target.closest('tr[data-id]');
  if (!tr) return;
  const alvo = camadaBairros.getLayers().find(l => String(l.feature.properties.id) === tr.dataset.id);
  if (!alvo) return;
  $('modal').classList.add('oculto');
  mapa.fitBounds(alvo.getBounds(), { maxZoom: 16 });
  alvo.fire('click', { latlng: alvo.getBounds().getCenter() });
});

iniciar();
