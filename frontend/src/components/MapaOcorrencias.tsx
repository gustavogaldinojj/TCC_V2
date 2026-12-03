import { useEffect, useState } from "react";
import { MapContainer, TileLayer, CircleMarker, Popup, LayersControl, LayerGroup } from "react-leaflet";
import { getMapaOcorrencias } from "../services/api";
import { useDarkMode } from "../hooks/useDarkMode";

const TILE = {
  url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
};

const BRASIL_CENTER: [number, number] = [-14.235, -51.9253];

interface Ocorrencia {
  id: string;
  lat: number;
  lon: number;
  data: string;
  [key: string]: any;
}

interface MapaData {
  queimada: Ocorrencia[];
  hidrologia: Ocorrencia[];
  desmatamento: Ocorrencia[];
  sensor_nivel_agua: Ocorrencia[];
}

export default function MapaOcorrencias({ dias = 7, regiao }: { dias?: number; regiao?: string }) {
  const [dados, setDados] = useState<MapaData | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const { escuro } = useDarkMode();

  useEffect(() => {
    getMapaOcorrencias(dias, regiao)
      .then(setDados)
      .catch((e) => setErro(e.message));
  }, [dias, regiao]);

  if (erro) {
    return (
      <div className="h-full flex items-center justify-center text-sm text-red-500 dark:text-red-400">
        Não foi possível carregar o mapa: {erro}
      </div>
    );
  }

  return (
    <MapContainer
      center={BRASIL_CENTER}
      zoom={4}
      className={`h-full w-full ${escuro ? "mapa-modo-escuro" : ""}`}
      scrollWheelZoom
    >
      <TileLayer attribution={TILE.attribution} url={TILE.url} />
      <LayersControl position="topright">
        <LayersControl.Overlay checked name="Queimadas">
          <LayerGroup>
            {dados?.queimada.map((f) => (
              <CircleMarker
                key={f.id}
                center={[f.lat, f.lon]}
                radius={5}
                pathOptions={{ color: "#f97316", fillColor: "#f97316", fillOpacity: 0.7 }}
              >
                <Popup>
                  <strong>Foco de calor</strong>
                  <br />
                  Data: {new Date(f.data).toLocaleString("pt-BR")}
                  <br />
                  Confiança: {f.confianca ?? "n/d"}
                  <br />
                  Fonte: {f.fonte}
                </Popup>
              </CircleMarker>
            ))}
          </LayerGroup>
        </LayersControl.Overlay>

        <LayersControl.Overlay checked name="Hidrologia">
          <LayerGroup>
            {dados?.hidrologia.map((h) => (
              <CircleMarker
                key={h.id}
                center={[h.lat, h.lon]}
                radius={6}
                pathOptions={{ color: "#0284c7", fillColor: "#0284c7", fillOpacity: 0.6 }}
              >
                <Popup>
                  <strong>{h.nome ?? "Ponto hidrológico"}</strong>
                  <br />
                  Tipo: {h.tipo_dado}
                  <br />
                  Vazão: {h.vazao_m3s?.toFixed(1)} m³/s
                  <br />
                  Data: {new Date(h.data).toLocaleDateString("pt-BR")}
                  <br />
                  Fonte: {h.fonte}
                </Popup>
              </CircleMarker>
            ))}
          </LayerGroup>
        </LayersControl.Overlay>

        <LayersControl.Overlay checked name="Desmatamento">
          <LayerGroup>
            {dados?.desmatamento.map((d) => (
              <CircleMarker
                key={d.id}
                center={[d.lat, d.lon]}
                radius={5}
                pathOptions={{ color: "#16a34a", fillColor: "#16a34a", fillOpacity: 0.7 }}
              >
                <Popup>
                  <strong>Alerta de perda de cobertura</strong>
                  <br />
                  Dataset: {d.dataset}
                  <br />
                  Data: {new Date(d.data).toLocaleDateString("pt-BR")}
                  <br />
                  Fonte: {d.fonte}
                </Popup>
              </CircleMarker>
            ))}
          </LayerGroup>
        </LayersControl.Overlay>

        <LayersControl.Overlay checked name="Sensor">
          <LayerGroup>
            {dados?.sensor_nivel_agua.map((s) => (
              <CircleMarker
                key={s.id}
                center={[s.lat, s.lon]}
                radius={8}
                // Azul-marinho com borda branca: se distingue dos pontos de
                // hidrologia (azul claro #0284c7) pela cor e pelo contorno,
                // e a borda mantém o ponto visível também no mapa escuro.
                pathOptions={{
                  color: "#ffffff",
                  weight: 2,
                  fillColor: s.status === "alerta" ? "#dc2626" : "#1e3a8a",
                  fillOpacity: 0.95,
                }}
              >
                <Popup>
                  <strong>{s.nome ?? "Sensor de nível de água"}</strong>
                  <br />
                  Nível: {s.nivel_agua_cm?.toFixed(1)} cm
                  <br />
                  Status: {s.status}
                  <br />
                  Última leitura: {new Date(s.data).toLocaleString("pt-BR")}
                </Popup>
              </CircleMarker>
            ))}
          </LayerGroup>
        </LayersControl.Overlay>
      </LayersControl>
    </MapContainer>
  );
}
