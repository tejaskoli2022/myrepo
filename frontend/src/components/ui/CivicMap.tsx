import React, { useEffect, useRef, useState } from 'react';
import L from 'leaflet';

export interface MapMarkerItem {
  complaint_id: string;
  lat: number;
  lon: number;
  department: string;
  priority: string;
  status: string;
  summary: string;
  is_escalated?: boolean;
}

interface CivicMapProps {
  center?: [number, number];
  zoom?: number;
  markers?: MapMarkerItem[];
  selectedId?: string | null;
  onSelectMarker?: (id: string) => void;
  interactivePin?: { lat: number; lon: number } | null;
  onPickLocation?: (lat: number, lon: number) => void;
  showHeatmapDensity?: boolean;
  heightClass?: string;
}

const PRIORITY_COLORS: Record<string, string> = {
  Critical: '#dc2626',
  High: '#d97706',
  Medium: '#2563eb',
  Low: '#0d9488',
};

export const CivicMap: React.FC<CivicMapProps> = ({
  center = [19.076, 72.8777],
  zoom = 11,
  markers = [],
  selectedId,
  onSelectMarker,
  interactivePin,
  onPickLocation,
  showHeatmapDensity = false,
  heightClass = 'h-80',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);
  const [tileOffline, setTileOffline] = useState(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center,
      zoom,
      zoomControl: true,
    });

    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    });
    tiles.on('tileerror', () => setTileOffline(true));
    tiles.addTo(map);

    const group = L.layerGroup().addTo(map);
    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const handleClick = (e: L.LeafletMouseEvent) => {
      if (onPickLocation) {
        onPickLocation(Number(e.latlng.lat.toFixed(5)), Number(e.latlng.lng.toFixed(5)));
      }
    };
    map.on('click', handleClick);
    return () => {
      map.off('click', handleClick);
    };
  }, [onPickLocation]);

  useEffect(() => {
    const group = layerGroupRef.current;
    const map = mapRef.current;
    if (!group || !map) return;
    group.clearLayers();

    if (interactivePin) {
      L.circleMarker([interactivePin.lat, interactivePin.lon], {
        radius: 9,
        color: '#0f2747',
        weight: 3,
        fillColor: '#0d9488',
        fillOpacity: 0.9,
      })
        .bindTooltip(`Selected Pin (${interactivePin.lat.toFixed(4)}, ${interactivePin.lon.toFixed(4)})`)
        .addTo(group);
      map.setView([interactivePin.lat, interactivePin.lon], Math.max(map.getZoom(), 13));
    }

    markers.forEach((m) => {
      const color = PRIORITY_COLORS[m.priority] ?? '#2563eb';
      const isSelected = m.complaint_id === selectedId;

      if (showHeatmapDensity) {
        L.circle([m.lat, m.lon], {
          radius: 450,
          color: 'transparent',
          fillColor: color,
          fillOpacity: 0.16,
        }).addTo(group);
      }

      const circle = L.circleMarker([m.lat, m.lon], {
        radius: isSelected ? 10 : 6,
        color: isSelected ? '#0f172a' : '#ffffff',
        weight: isSelected ? 3 : 1.5,
        fillColor: color,
        fillOpacity: 0.9,
      });
      circle.bindPopup(
        `<div style="font-size:12px;max-width:220px;">
          <strong>${m.complaint_id}</strong> · ${m.department}<br/>
          <span>${m.priority} · ${m.status}</span><br/>
          <span style="color:#475569">${m.summary}</span>
        </div>`
      );
      circle.on('click', () => onSelectMarker?.(m.complaint_id));
      circle.addTo(group);
    });
  }, [markers, selectedId, interactivePin, showHeatmapDensity]);

  return (
    <div className="relative rounded-xl overflow-hidden border border-[var(--cf-border)] bg-slate-100 dark:bg-slate-900">
      <div ref={containerRef} className={`w-full ${heightClass}`} />
      {tileOffline && (
        <div className="absolute bottom-2 left-2 z-[400] rounded-md bg-white/95 dark:bg-slate-900/95 px-2.5 py-1 text-[11px] border border-[var(--cf-border)] text-[var(--cf-text-muted)]">
          Offline map fallback active (coordinates & markers remain interactive).
        </div>
      )}
    </div>
  );
};
