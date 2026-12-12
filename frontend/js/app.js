/* GeoZeladoria - interface do mapa (Leaflet).
 * Camadas carregadas da API em GeoJSON: bairros, áreas de risco,
 * unidades de atendimento e ocorrências.
 *
 * TODO (Integrante 4): cadastro de ocorrência clicando no mapa,
 * consulta por raio desenhando um círculo, mapa de calor, gráficos, etc.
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
const getJSON = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${r.status} em ${url}`);
  return r.json();
};
const linha = (k, v) => `<tr><td>${k}</td><td>${v ?? '–'}</td></tr>`;
const fmtData = (iso) => iso ? new Date(iso).toLocaleDateString('pt-BR') : '–';
const STATUS = { aberta: 'Aberta', em_andamento: 'Em andamento', resolvida: 'Resolvida' };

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
    color: '#4a5568', weight: 1.2, fillOpacity: 0.45,
    fillColor: corDensidade(f.properties.ocorrencias_por_km2 ?? 0),
  }),
  onEachFeature: (f, layer) => {
    const p = f.properties;
    layer.bindPopup(`<div class="popup"><h3>${p.nome}</h3><table>
      ${linha('População', p.populacao?.toLocaleString('pt-BR'))}
      ${linha('Área', `${p.area_km2} km²`)}
      ${linha('Ocorrências', p.total_ocorrencias)}
      ${linha('Pendentes', p.ocorrencias_pendentes)}
      ${linha('Densidade', `${p.ocorrencias_por_km2} /km²`)}
    </table></div>`);
    layer.bindTooltip(p.nome, { sticky: true });
    layer.on({
      mouseover: e => e.target.setStyle({ weight: 3, color: '#0b5563' }),
      mouseout:  e => camadaBairros.resetStyle(e.target),
    });
  },
}).addTo(mapa);

document.getElementById('legenda-bairros').innerHTML = CLASSES
  .map(c => `<li><span class="sw quad" style="background:${c.cor}"></span>${c.rotulo}</li>`).join('');

// ------------------------------------------------------ áreas de risco
const camadaRisco = L.geoJSON(null, {
  style: f => ({
    color: '#c92a2a', weight: 1.5, dashArray: '4 3',
    fillColor: '#e03131', fillOpacity: { alto: 0.35, medio: 0.25, baixo: 0.15 }[f.properties.nivel],
  }),
  onEachFeature: (f, layer) => {
    const p = f.properties;
    layer.bindPopup(`<div class="popup"><h3>${p.descricao}</h3><table>
      ${linha('Tipo', p.tipo)}${linha('Nível de risco', p.nivel)}</table></div>`);
  },
}).addTo(mapa);

// ----------------------------------------------- unidades de atendimento
const iconeUnidade = L.divIcon({ className: 'icone-unidade', html: 'U', iconSize: [22, 22] });
const camadaUnidades = L.geoJSON(null, {
  pointToLayer: (f, latlng) => L.marker(latlng, { icon: iconeUnidade }),
  onEachFeature: (f, layer) => layer.bindPopup(
    `<div class="popup"><h3>${f.properties.nome}</h3>${f.properties.tipo}</div>`),
}).addTo(mapa);

// --------------------------------------------------------- ocorrências
const camadaOcorrencias = L.geoJSON(null, {
  pointToLayer: (f, latlng) => L.circleMarker(latlng, {
    radius: 6, weight: 1.5, color: '#fff', fillOpacity: 0.95,
    fillColor: f.properties.cor,
    dashArray: f.properties.status === 'resolvida' ? '2 2' : null,
  }),
  onEachFeature: (f, layer) => {
    const p = f.properties;
    layer.bindPopup(`<div class="popup"><h3>${p.categoria}</h3><table>
      ${linha('Descrição', p.descricao)}
      ${linha('Status', STATUS[p.status])}
      ${linha('Registrada em', fmtData(p.data_registro))}
      ${linha('Bairro', p.bairro)}
      ${linha('Área de risco', p.em_area_risco ? '<span class="tag-risco">Sim</span>' : 'Não')}
      ${linha('Unidade mais próxima', `${p.unidade_proxima} (${p.distancia_unidade_m} m)`)}
    </table></div>`);
  },
}).addTo(mapa);

L.control.layers(
  { 'OpenStreetMap': baseOSM, 'Mapa claro': baseClara, 'Satélite': baseSatelite },
  { 'Bairros': camadaBairros, 'Áreas de risco': camadaRisco,
    'Unidades de atendimento': camadaUnidades, 'Ocorrências': camadaOcorrencias },
  { collapsed: false }
).addTo(mapa);

// ------------------------------------------------------------ carregar
async function carregarOcorrencias() {
  const params = new URLSearchParams();
  const cat = document.getElementById('filtro-categoria').value;
  const st = document.getElementById('filtro-status').value;
  if (cat) params.set('categoria_id', cat);
  if (st) params.set('status', st);
  const fc = await getJSON(`${API}/camadas/ocorrencias?${params}`);
  camadaOcorrencias.clearLayers().addData(fc);
  document.getElementById('contador').textContent =
    `${fc.features.length} ocorrência(s) exibida(s)`;
}

async function iniciar() {
  try {
    const [categorias, bairros, riscos, unidades] = await Promise.all([
      getJSON(`${API}/categorias`),
      getJSON(`${API}/camadas/bairros`),
      getJSON(`${API}/camadas/areas-risco`),
      getJSON(`${API}/camadas/unidades`),
    ]);

    const sel = document.getElementById('filtro-categoria');
    categorias.forEach(c => sel.add(new Option(c.nome, c.id)));
    document.getElementById('legenda-categorias').innerHTML = categorias
      .map(c => `<li><span class="sw" style="background:${c.cor}"></span>${c.nome}</li>`).join('');

    camadaBairros.addData(bairros);
    camadaRisco.addData(riscos);
    camadaUnidades.addData(unidades);
    await carregarOcorrencias();

    if (camadaBairros.getLayers().length) mapa.fitBounds(camadaBairros.getBounds(), { padding: [10, 10] });
  } catch (err) {
    console.error(err);
    document.getElementById('contador').textContent =
      'Erro ao carregar dados. A API e o banco estão rodando?';
  }
}

document.getElementById('filtro-categoria').addEventListener('change', carregarOcorrencias);
document.getElementById('filtro-status').addEventListener('change', carregarOcorrencias);

mapa.on('click', e => {
  document.getElementById('coord').textContent =
    `Lat ${e.latlng.lat.toFixed(6)}, Lon ${e.latlng.lng.toFixed(6)}`;
});

iniciar();
