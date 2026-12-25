"use client";

import React, { useEffect, useRef } from "react";
import "leaflet/dist/leaflet.css";

export interface MapShipmentMarker {
  shipment_id: string;
  reference_number: string;
  operational_status: string;
  risk_score: number | null;
  lat: number | null;
  lng: number | null;
  location_name: string | null;
  is_simulated: boolean;
  deviation_flag: boolean;
  polyline?: number[][];
}

export interface MapFacilityMarker {
  id: string;
  name: string;
  code: string;
  facility_type: string;
  lat: number;
  lng: number;
}

export interface MapGeofence {
  id: string;
  name: string;
  center_lat: number;
  center_lng: number;
  radius_meters: number;
}

function getMarkerColor(m: MapShipmentMarker): string {
  if (m.deviation_flag || m.operational_status === "delayed" || m.operational_status === "exception") {
    return "#E35D6A";
  }
  if ((m.risk_score ?? 0) >= 50) return "#D94654";
  if (m.operational_status === "delivered" || m.operational_status === "closed") return "#18A879";
  if (m.operational_status === "at_warehouse") return "#E8A23A";
  return "#3978E8";
}

export function ControlTowerMap({
  shipments,
  facilities = [],
  geofences = [],
  selectedShipmentId,
  onSelectShipment,
  heightClass = "h-[480px]",
}: {
  shipments: MapShipmentMarker[];
  facilities?: MapFacilityMarker[];
  geofences?: MapGeofence[];
  selectedShipmentId?: string | null;
  onSelectShipment?: (shipmentId: string) => void;
  heightClass?: string;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<any>(null);
  const layerGroupRef = useRef<any>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      if (!containerRef.current || mapRef.current) return;
      const L = (await import("leaflet")).default;
      if (!active || !containerRef.current) return;

      const map = L.map(containerRef.current, {
        center: [24.0, 42.0],
        zoom: 3,
        zoomControl: true,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 18,
      }).addTo(map);

      const group = L.layerGroup().addTo(map);
      mapRef.current = map;
      layerGroupRef.current = group;
    })();

    return () => {
      active = false;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
        layerGroupRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      if (!mapRef.current || !layerGroupRef.current) return;
      const L = (await import("leaflet")).default;
      if (cancelled) return;

      const group = layerGroupRef.current;
      group.clearLayers();
      const bounds: [number, number][] = [];

      // Geofences
      for (const gf of geofences) {
        L.circle([gf.center_lat, gf.center_lng], {
          radius: gf.radius_meters,
          color: "#4386D9",
          fillColor: "#3978E8",
          fillOpacity: 0.12,
          weight: 1.5,
          dashArray: "4 4",
        })
          .bindTooltip(`Geofence: ${gf.name}`)
          .addTo(group);
        bounds.push([gf.center_lat, gf.center_lng]);
      }

      // Facilities
      for (const fac of facilities) {
        L.circleMarker([fac.lat, fac.lng], {
          radius: 6,
          color: "#182230",
          fillColor: "#FFFFFF",
          fillOpacity: 1,
          weight: 2,
        })
          .bindTooltip(`${fac.name} (${fac.facility_type})`)
          .addTo(group);
        bounds.push([fac.lat, fac.lng]);
      }

      // Shipments & planned polylines
      for (const sh of shipments) {
        const isSelected = sh.shipment_id === selectedShipmentId;
        if (sh.polyline && sh.polyline.length >= 2) {
          const latlngs = sh.polyline.map((p) => [p[0], p[1]] as [number, number]);
          L.polyline(latlngs, {
            color: sh.deviation_flag ? "#E35D6A" : "#3978E8",
            weight: isSelected ? 3.5 : 2,
            opacity: isSelected ? 0.95 : 0.55,
            dashArray: isSelected ? undefined : "6 6",
          }).addTo(group);
          latlngs.forEach((pt) => bounds.push(pt));
        }

        if (sh.lat !== null && sh.lng !== null) {
          const color = getMarkerColor(sh);
          const marker = L.circleMarker([sh.lat, sh.lng], {
            radius: isSelected ? 10 : 7,
            color: isSelected ? "#182230" : "#FFFFFF",
            fillColor: color,
            fillOpacity: 0.95,
            weight: isSelected ? 3 : 2,
          });
          marker.bindTooltip(
            `${sh.reference_number} · ${sh.operational_status.replace(/_/g, " ")}${
              sh.is_simulated ? " (Simulated)" : ""
            }`
          );
          if (onSelectShipment) {
            marker.on("click", () => onSelectShipment(sh.shipment_id));
          }
          marker.addTo(group);
          bounds.push([sh.lat, sh.lng]);
        }
      }

      if (bounds.length > 0) {
        try {
          mapRef.current.fitBounds(bounds, { padding: [36, 36], maxZoom: 7 });
        } catch {
          // ignore invalid bounds
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [shipments, facilities, geofences, selectedShipmentId, onSelectShipment]);

  return (
    <div
      ref={containerRef}
      role="region"
      aria-label="Interactive shipment map"
      className={`w-full ${heightClass} rounded-xl border border-[var(--border)] overflow-hidden z-10 bg-[var(--bg-surface-secondary)]`}
    />
  );
}

