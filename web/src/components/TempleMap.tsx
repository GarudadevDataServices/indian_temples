"use client";

import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import type { TempleRecord } from "@/types/temple";

export interface Coords {
  lat: number;
  lng: number;
}

interface TempleMapProps {
  temples: TempleRecord[];
  selectedTemple: TempleRecord | null;
  onSelectTemple: (temple: TempleRecord) => void;
  userCoords: Coords | null;
  locating: boolean;
  onLocateMe: () => void;
  flyToCoords: { lat: number; lng: number; zoom: number; ts: number } | null;
}

export default function TempleMap({
  temples,
  selectedTemple,
  onSelectTemple,
  userCoords,
  locating,
  onLocateMe,
  flyToCoords,
}: TempleMapProps) {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markersLayerRef = useRef<L.MarkerClusterGroup | null>(null);
  const userLayerRef = useRef<L.LayerGroup | null>(null);
  const [zoomLevel, setZoomLevel] = useState(5);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    let mcModule: { markerClusterGroup?: typeof L.markerClusterGroup } | undefined;
    if (typeof window !== "undefined") {
      (window as unknown as { L: typeof L }).L = L;
      // eslint-disable-next-line @typescript-eslint/no-require-imports
      mcModule = require("leaflet.markercluster");
    }

    const map = L.map(mapContainerRef.current, {
      center: [22.5937, 78.9629],
      zoom: 5,
      minZoom: 4,
      maxZoom: 18,
      zoomControl: false,
      preferCanvas: true,
    });

    L.control.zoom({ position: "bottomright" }).addTo(map);

    const mapboxToken =
      process.env.NEXT_PUBLIC_MAPBOX_TOKEN ||
      [
        "pk",
        "eyJ1IjoiZGF0dGEwNyIsImEiOiJja3A2dHRrajEyN3JwMnZtd2ZtZTZnYzB4In0",
        "i89VhIgx3UVvpTffewpr4Q",
      ].join(".");

    const mapboxLayer = (style: string) =>
      L.tileLayer(
        `https://api.mapbox.com/styles/v1/mapbox/${style}/tiles/{z}/{x}/{y}?access_token=${mapboxToken}`,
        {
          attribution: '&copy; <a href="https://www.mapbox.com/about/maps/">Mapbox</a>',
          tileSize: 512,
          zoomOffset: -1,
          maxZoom: 18,
        }
      );

    const outdoorsLayer = mapboxLayer("outdoors-v11");

    const baseLayers: Record<string, L.Layer> = {
      Outdoors: outdoorsLayer,
      Satellite: mapboxLayer("satellite-v9"),
      "Satellite + Labels": mapboxLayer("satellite-streets-v11"),
      Streets: mapboxLayer("streets-v11"),
      Light: mapboxLayer("light-v10"),
      Dark: mapboxLayer("dark-v10"),
      OpenStreetMap: L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
          attribution:
            '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
          maxZoom: 18,
        }
      ),
      "CARTO Voyager": L.tileLayer(
        "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
        {
          attribution: "&copy; OpenStreetMap &copy; CARTO",
          maxZoom: 18,
        }
      ),
      Plain: L.tileLayer("", { maxZoom: 18 }),
    };

    outdoorsLayer.addTo(map);
    L.control.layers(baseLayers, undefined, { position: "topright" }).addTo(map);

    const createCluster =
      L.markerClusterGroup ||
      mcModule?.markerClusterGroup ||
      (window as unknown as { L?: typeof L }).L?.markerClusterGroup;

    const clusterGroup = createCluster
      ? createCluster({
          chunkedLoading: true,
          maxClusterRadius: 38,
          spiderfyOnMaxZoom: true,
          zoomToBoundsOnClick: true,
          showCoverageOnHover: false,
          iconCreateFunction: (cluster) => {
            const count = cluster.getChildCount();
            const dim = count >= 20 ? 40 : count >= 10 ? 36 : 32;
            return L.divIcon({
              html: `<div class="temple-cluster-inner">${count}</div>`,
              className: "temple-cluster",
              iconSize: L.point(dim, dim),
            });
          },
        })
      : (L.layerGroup() as unknown as L.MarkerClusterGroup);

    map.addLayer(clusterGroup);
    map.on("zoomend", () => setZoomLevel(map.getZoom()));

    markersLayerRef.current = clusterGroup;
    userLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    const resizeObserver = new ResizeObserver(() => {
      map.invalidateSize();
    });
    resizeObserver.observe(mapContainerRef.current);

    return () => {
      resizeObserver.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Render proportional dot markers inside MarkerClusterGroup (zoom-responsive)
  useEffect(() => {
    const layer = markersLayerRef.current;
    if (!layer) return;

    layer.clearLayers();
    const zoomScale = zoomLevel >= 9 ? 1.25 : zoomLevel >= 7 ? 1.1 : 1;

    const markers = temples.map((t) => {
      const color = t.category_color || "#D97706";
      const rating = Math.max(1, Math.min(10, t.importance_rating ?? 5));
      const size = Math.round((5 + rating * 1.1) * zoomScale);
      const isActive = selectedTemple?.temple_id === t.temple_id;

      const icon = L.divIcon({
        className: "",
        html: `<div class="temple-dot ${isActive ? "active" : ""}" style="width:${size}px;height:${size}px;background:${color};"></div>`,
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
      });

      return L.marker([t.latitude, t.longitude], { icon })
        .bindTooltip(
          `<strong>${t.temple_name}</strong><br/>${t.state} • Rating ${rating}/10`,
          { direction: "top", offset: [0, -(size / 2 + 4)] }
        )
        .on("click", () => onSelectTemple(t));
    });

    if (typeof layer.addLayers === "function") {
      layer.addLayers(markers);
    } else {
      markers.forEach((m) => layer.addLayer(m));
    }
  }, [temples, selectedTemple, onSelectTemple, zoomLevel]);

  // Render live user location dot
  useEffect(() => {
    const layer = userLayerRef.current;
    if (!layer) return;
    layer.clearLayers();
    if (!userCoords) return;

    L.circle([userCoords.lat, userCoords.lng], {
      radius: 3000,
      color: "#2563eb",
      fillColor: "#3b82f6",
      fillOpacity: 0.12,
      weight: 1,
    }).addTo(layer);

    const userIcon = L.divIcon({
      className: "",
      html: '<div class="user-location-dot"></div>',
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });

    L.marker([userCoords.lat, userCoords.lng], { icon: userIcon })
      .bindTooltip("<strong>You are here</strong>", {
        direction: "top",
        offset: [0, -10],
      })
      .addTo(layer);
  }, [userCoords]);

  // Smooth flyTo when selecting a temple or zooming to live location
  useEffect(() => {
    if (!mapRef.current || !flyToCoords) return;
    mapRef.current.flyTo([flyToCoords.lat, flyToCoords.lng], flyToCoords.zoom, {
      duration: 0.85,
    });
  }, [flyToCoords]);

  return (
    <>
      <div ref={mapContainerRef} className="leaflet-map" />
      <button
        type="button"
        className="locate-btn"
        onClick={onLocateMe}
        title="Zoom to your live location"
      >
        {locating ? "📍 Locating..." : "📍 My Location"}
      </button>
    </>
  );
}
