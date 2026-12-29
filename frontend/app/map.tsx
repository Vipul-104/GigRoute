"use client";
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Tooltip,
  Polyline,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";
export type Pin = { point: [number, number]; label: string; value?: number };
export default function PuneMap({
  pins,
  trip = false,
  path,
}: {
  pins: Pin[];
  trip?: boolean;
  path?: [number, number][];
}) {
  if (!pins.length) return null;
  const points = pins.map((p) => p.point);
  return (
    <MapContainer
      key={JSON.stringify(path || points)}
      bounds={path || points}
      boundsOptions={{ padding: [35, 35], maxZoom: 14 }}
      scrollWheelZoom={false}
      style={{ height: 330, borderRadius: 16, zIndex: 0 }}
    >
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
      />
      {trip && (
        <Polyline
          positions={path || points}
          pathOptions={{
            color: "#773fe1",
            dashArray: path ? undefined : "8 8",
          }}
        />
      )}
      {pins.map((p, i) => (
        <CircleMarker
          key={i}
          center={p.point}
          radius={p.value ? Math.min(30, 6 + p.value / 4) : 9}
          pathOptions={{
            color: "#401674",
            fillColor: i === 0 && trip ? "#ac86ff" : "#ff7324",
            fillOpacity: 0.76,
            weight: 2,
          }}
        >
          <Tooltip>{p.label}</Tooltip>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}
