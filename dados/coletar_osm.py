import json
import urllib.parse
import urllib.request
from pathlib import Path

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

QUERY = """
[out:json][timeout:30];
area["name"="João Monlevade"]["admin_level"="8"]->.jm;
(
  nwr["amenity"~"townhall|fire_station|police|hospital|clinic|public_building"](area.jm);
  nwr["office"="government"](area.jm);
);
out center;
"""

MAPA_TIPO = {
    "townhall": "Prefeitura / Administração",
    "fire_station": "Defesa Civil / Bombeiros",
    "police": "Segurança",
    "hospital": "Saúde",
    "clinic": "Saúde",
    "public_building": "Serviço Público",
    "government": "Órgão Municipal",
}


def coletar():
    dados = urllib.parse.urlencode({"data": QUERY}).encode("utf-8")
    req = urllib.request.Request(
        OVERPASS_URL,
        data=dados,
        headers={"User-Agent": "GeoZeladoria-UFOP/1.0"},
    )
    with urllib.request.urlopen(req, timeout=40) as resp:
        resultado = json.loads(resp.read().decode("utf-8"))

    vistos = set()
    features = []

    for el in resultado.get("elements", []):
        tags = el.get("tags", {})
        nome = (tags.get("name") or "").strip()
        if not nome:
            continue

        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lon = el.get("lon") or (el.get("center") or {}).get("lon")
        if lat is None or lon is None:
            continue

        chave = nome.lower()
        if chave in vistos:
            continue
        vistos.add(chave)

        chave_tipo = tags.get("amenity") or tags.get("office") or "government"
        tipo = MAPA_TIPO.get(chave_tipo, "Órgão Municipal")

        features.append(
            {
                "type": "Feature",
                "properties": {"nome": nome[:120], "tipo": tipo[:40]},
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
            }
        )

    saida = Path("dados/raw/unidades_jm.geojson")
    saida.parent.mkdir(parents=True, exist_ok=True)
    geojson = {"type": "FeatureCollection", "features": features}
    saida.write_text(json.dumps(geojson, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Salvo {len(features)} unidades em {saida}")


if __name__ == "__main__":
    coletar()