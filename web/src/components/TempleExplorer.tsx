"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { CategoryRecord, TempleRecord } from "@/types/temple";
import type { Coords } from "./TempleMap";

const TempleMap = dynamic(() => import("./TempleMap"), { ssr: false });

function haversineKm(
  lat1: number,
  lon1: number,
  lat2: number,
  lon2: number
): number {
  const R = 6371;
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

interface TempleExplorerProps {
  initialTemples: TempleRecord[];
  categories: CategoryRecord[];
}

export default function TempleExplorer({
  initialTemples,
  categories: initialCategories,
}: TempleExplorerProps) {
  const [temples, setTemples] = useState<TempleRecord[]>(initialTemples);
  const [categories, setCategories] = useState<CategoryRecord[]>(initialCategories);
  const [reloading, setReloading] = useState(false);

  const [search, setSearch] = useState("");
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [catSearch, setCatSearch] = useState("");
  const [catDropdownOpen, setCatDropdownOpen] = useState(false);
  const catDropdownRef = useRef<HTMLDivElement | null>(null);
  const [selectedState, setSelectedState] = useState("");
  const [selectedDeity, setSelectedDeity] = useState("");
  const [minRating, setMinRating] = useState(1);

  const [selectedTemple, setSelectedTemple] = useState<TempleRecord | null>(null);
  const [categoryModalOpen, setCategoryModalOpen] = useState(false);
  const [legendMinimized, setLegendMinimized] = useState(false);
  const [mobileTab, setMobileTab] = useState<"map" | "list">("map");

  const [userCoords, setUserCoords] = useState<Coords | null>(null);
  const [locating, setLocating] = useState(false);
  const [flyToCoords, setFlyToCoords] = useState<{
    lat: number;
    lng: number;
    zoom: number;
    ts: number;
  } | null>(null);

  const locateAndZoom = useCallback((zoom: number) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) return;
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const coords = {
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
        };
        setUserCoords(coords);
        setFlyToCoords({ ...coords, zoom, ts: Date.now() });
        setLocating(false);
      },
      () => {
        setLocating(false);
      },
      { enableHighAccuracy: true, timeout: 8000, maximumAge: 60000 }
    );
  }, []);

  // Auto-request live location and zoom on mount
  useEffect(() => {
    locateAndZoom(8);
  }, [locateAndZoom]);

  // Close category multi-select dropdown when clicking outside
  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (
        catDropdownRef.current &&
        !catDropdownRef.current.contains(e.target as Node)
      ) {
        setCatDropdownOpen(false);
        setCatSearch("");
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const handleReloadData = useCallback(async () => {
    setReloading(true);
    try {
      const res = await fetch("./data/temples.json", { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        setTemples(data.temples || []);
        setCategories(data.categories || []);
      }
    } finally {
      setReloading(false);
    }
  }, []);

  const states = useMemo(
    () =>
      [...new Set(temples.map((t) => t.state).filter(Boolean))].sort(),
    [temples]
  );

  const deities = useMemo(
    () =>
      [
        ...new Set(temples.map((t) => t.primary_deity).filter(Boolean)),
      ].sort(),
    [temples]
  );

  const categoryNames = useMemo(
    () =>
      [
        ...new Set(temples.map((t) => t.category_name).filter(Boolean)),
      ].sort() as string[],
    [temples]
  );

  const filteredCategoryNames = useMemo(() => {
    const q = catSearch.trim().toLowerCase();
    if (!q) return categoryNames;
    return categoryNames.filter((name) => name.toLowerCase().includes(q));
  }, [categoryNames, catSearch]);

  const filteredTemples = useMemo(() => {
    const q = search.trim().toLowerCase();
    const list = temples.filter((t) => {
      const matchesQ =
        !q ||
        t.temple_name.toLowerCase().includes(q) ||
        (t.temple_name_in_local_lang || "").toLowerCase().includes(q) ||
        t.god_name.toLowerCase().includes(q) ||
        (t.district || "").toLowerCase().includes(q) ||
        t.state.toLowerCase().includes(q) ||
        (t.category_name || "").toLowerCase().includes(q);
      const matchesCat =
        selectedCategories.length === 0 ||
        (t.category_name !== null && selectedCategories.includes(t.category_name));
      const matchesState = !selectedState || t.state === selectedState;
      const matchesDeity = !selectedDeity || t.primary_deity === selectedDeity;
      const matchesRating = (t.importance_rating ?? 0) >= minRating;
      return (
        matchesQ && matchesCat && matchesState && matchesDeity && matchesRating
      );
    });

    if (userCoords) {
      return [...list].sort(
        (a, b) =>
          haversineKm(userCoords.lat, userCoords.lng, a.latitude, a.longitude) -
          haversineKm(userCoords.lat, userCoords.lng, b.latitude, b.longitude)
      );
    }
    return list;
  }, [
    temples,
    search,
    selectedCategories,
    selectedState,
    selectedDeity,
    minRating,
    userCoords,
  ]);

  const activeFilterCount = [
    search.trim(),
    selectedCategories.length > 0 ? "cats" : "",
    selectedState,
    selectedDeity,
    minRating > 1 ? String(minRating) : "",
  ].filter(Boolean).length;

  const toggleCategory = useCallback((catName: string) => {
    setSelectedCategories((prev) =>
      prev.includes(catName)
        ? prev.filter((c) => c !== catName)
        : [...prev, catName]
    );
  }, []);

  const handleSelectTemple = useCallback((temple: TempleRecord) => {
    setSelectedTemple(temple);
    setMobileTab("map");
    setFlyToCoords({
      lat: temple.latitude,
      lng: temple.longitude,
      zoom: 8,
      ts: Date.now(),
    });
  }, []);

  const handleSurpriseMe = () => {
    const pool = filteredTemples.length ? filteredTemples : temples;
    if (!pool.length) return;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    handleSelectTemple(pick);
  };

  const clearFilters = () => {
    setSearch("");
    setSelectedCategories([]);
    setSelectedState("");
    setSelectedDeity("");
    setMinRating(1);
  };

  const nearbyTemples = useMemo(() => {
    if (!selectedTemple) return [];
    return temples
      .filter((t) => t.temple_id !== selectedTemple.temple_id)
      .map((t) => ({
        temple: t,
        dist: haversineKm(
          selectedTemple.latitude,
          selectedTemple.longitude,
          t.latitude,
          t.longitude
        ),
      }))
      .sort((a, b) => a.dist - b.dist)
      .slice(0, 3);
  }, [selectedTemple, temples]);

  const activeCategoryObj = useMemo(() => {
    if (selectedCategories.length === 1) {
      return (
        categories.find((c) => c.category_name === selectedCategories[0]) ||
        null
      );
    }
    return categories[0] || null;
  }, [categories, selectedCategories]);

  return (
    <>
      <header className="app-header">
        <div className="brand">
          <div className="brand-icon">🛕</div>
          <div>
            <h1>Sacred Atlas of India</h1>
          </div>
        </div>

        <div className="header-actions">
          <span className="pill count-pill">
            {filteredTemples.length} of {temples.length} Temples
          </span>
          <div className="mobile-tab-switch">
            <button
              type="button"
              className={`btn btn-sm ${mobileTab === "map" ? "btn-primary" : ""}`}
              onClick={() => setMobileTab("map")}
            >
              🗺️ Map
            </button>
            <button
              type="button"
              className={`btn btn-sm ${mobileTab === "list" ? "btn-primary" : ""}`}
              onClick={() => setMobileTab("list")}
            >
              📋 List ({filteredTemples.length})
            </button>
          </div>
          <button
            type="button"
            className="btn"
            onClick={handleReloadData}
            disabled={reloading}
            title="Reload latest data from temples.db"
          >
            {reloading ? "🔄 Reloading..." : "🔄 Reload"}
          </button>
          <button
            type="button"
            className="btn"
            onClick={handleSurpriseMe}
            title="Warp to a random shrine"
          >
            ✨ Surprise
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setCategoryModalOpen(true)}
          >
            ✦ Overview
          </button>
        </div>
      </header>

      <main className="workspace">
        <aside className={`sidebar ${mobileTab === "list" ? "mobile-visible" : "mobile-hidden"}`}>
          <div className="filters">
            <div className="filter-header">
              <span>Filters ({activeFilterCount} active)</span>
              {activeFilterCount > 0 && (
                <button
                  type="button"
                  className="clear-filters-btn"
                  onClick={clearFilters}
                >
                  Clear all
                </button>
              )}
            </div>

            <input
              type="text"
              className="search-input"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search temple, local script, deity, district..."
            />

            <div className="multi-select" ref={catDropdownRef}>
              <button
                type="button"
                className="multi-select-trigger"
                onClick={() => setCatDropdownOpen((prev) => !prev)}
              >
                <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {selectedCategories.length === 0
                    ? "All Categories"
                    : selectedCategories.length === 1
                    ? selectedCategories[0]
                    : `${selectedCategories.length} categories selected`}
                </span>
                <span>{catDropdownOpen ? "▲" : "▼"}</span>
              </button>

              {catDropdownOpen && (
                <div className="multi-select-menu">
                  <div className="multi-select-header">
                    <input
                      type="text"
                      className="multi-select-search"
                      value={catSearch}
                      onChange={(e) => setCatSearch(e.target.value)}
                      placeholder="Search categories..."
                      autoFocus
                    />
                    <div className="multi-select-actions">
                      <button
                        type="button"
                        onClick={() =>
                          setSelectedCategories((prev) =>
                            Array.from(new Set([...prev, ...filteredCategoryNames]))
                          )
                        }
                      >
                        {catSearch.trim() ? "Select matching" : "Select all"}
                      </button>
                      <button
                        type="button"
                        onClick={() => setSelectedCategories([])}
                      >
                        Clear
                      </button>
                    </div>
                  </div>
                  <div className="multi-select-list">
                    {filteredCategoryNames.length === 0 ? (
                      <div className="multi-select-empty">No matching categories</div>
                    ) : (
                      filteredCategoryNames.map((catName) => {
                        const catObj = categories.find(
                          (c) => c.category_name === catName
                        );
                        const checked = selectedCategories.includes(catName);
                        return (
                          <label key={catName} className="multi-select-option">
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleCategory(catName)}
                            />
                            <span
                              className="legend-swatch"
                              style={{
                                background: catObj?.color_code || "#D97706",
                              }}
                            />
                            <span>{catName}</span>
                          </label>
                        );
                      })
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="filter-row">
              <select
                className="filter-select"
                value={selectedState}
                onChange={(e) => setSelectedState(e.target.value)}
              >
                <option value="">All States</option>
                {states.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>

              <select
                className="filter-select"
                value={selectedDeity}
                onChange={(e) => setSelectedDeity(e.target.value)}
              >
                <option value="">All Primary Deities</option>
                {deities.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>

            <div className="rating-filter">
              <span>
                Min Rating: <strong>{minRating}</strong>/10
              </span>
              <input
                type="range"
                min={1}
                max={10}
                value={minRating}
                onChange={(e) => setMinRating(Number(e.target.value))}
              />
            </div>
          </div>

          <div className="temple-list">
            {filteredTemples.length === 0 ? (
              <div
                style={{
                  padding: "24px",
                  textAlign: "center",
                  color: "var(--text-muted)",
                  fontSize: "13px",
                }}
              >
                No temples match the current filters.
              </div>
            ) : (
              filteredTemples.map((t) => {
                const isActive = selectedTemple?.temple_id === t.temple_id;
                const catColor = t.category_color || "#D97706";
                const distKm = userCoords
                  ? Math.round(
                      haversineKm(
                        userCoords.lat,
                        userCoords.lng,
                        t.latitude,
                        t.longitude
                      )
                    )
                  : null;

                return (
                  <div
                    key={t.temple_id}
                    className={`temple-card ${isActive ? "active" : ""}`}
                    onClick={() => handleSelectTemple(t)}
                  >
                    <div className="card-top">
                      <div className="card-title">{t.temple_name}</div>
                      <span className="rating-badge">
                        ★ {t.importance_rating ?? "-"}/10
                      </span>
                    </div>
                    <div className="card-local">
                      {t.temple_name_in_local_lang || ""}
                    </div>
                    <div className="card-meta">
                      {t.category_name && (
                        <span
                          className="tag tag-category"
                          style={{ background: catColor }}
                        >
                          {t.category_name}
                        </span>
                      )}
                      <span className="tag">
                        {t.district ? `${t.district}, ` : ""}
                        {t.state}
                      </span>
                      <span className="tag">{t.primary_deity}</span>
                      {distKm !== null && (
                        <span className="tag">~{distKm} km</span>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </aside>

        <section className={`map-container ${mobileTab === "map" ? "mobile-visible" : "mobile-hidden"}`}>
          <TempleMap
            temples={filteredTemples}
            selectedTemple={selectedTemple}
            onSelectTemple={handleSelectTemple}
            userCoords={userCoords}
            locating={locating}
            onLocateMe={() => locateAndZoom(10)}
            flyToCoords={flyToCoords}
          />

          {/* Floating Interactive Legend (Scrollable & Minimizable) */}
          <div className={`map-legend ${legendMinimized ? "minimized" : ""}`}>
            <div
              className="legend-header"
              onClick={() => setLegendMinimized((prev) => !prev)}
              title={legendMinimized ? "Expand categories" : "Minimize categories"}
            >
              <span className="legend-title" style={{ marginBottom: 0 }}>
                Categories ({categories.length})
              </span>
              <button type="button" className="legend-toggle-btn">
                {legendMinimized ? "＋" : "－"}
              </button>
            </div>

            {!legendMinimized && (
              <>
                <div className="legend-categories">
                  {categories.map((cat) => {
                    const isCatActive = selectedCategories.includes(
                      cat.category_name
                    );
                    return (
                      <div
                        key={cat.category_id}
                        className={`legend-cat-item ${
                          isCatActive ? "active" : ""
                        }`}
                        onClick={() => toggleCategory(cat.category_name)}
                      >
                        <span
                          className="legend-swatch"
                          style={{ background: cat.color_code || "#D97706" }}
                        />
                        <span className="legend-cat-name">
                          {cat.category_name}
                        </span>
                      </div>
                    );
                  })}
                </div>
                <div className="legend-sizes">
                  <span>Rating 1–10</span>
                  <div
                    className="size-dots"
                    title="Dot size reflects importance_rating (1 to 10)"
                  >
                    <span
                      className="size-dot"
                      style={{ width: "8px", height: "8px" }}
                    />
                    <span
                      className="size-dot"
                      style={{ width: "13px", height: "13px" }}
                    />
                    <span
                      className="size-dot"
                      style={{ width: "18px", height: "18px" }}
                    />
                  </div>
                </div>
              </>
            )}
          </div>

          {/* Slide-over Temple Detail Drawer */}
          <aside className={`detail-drawer ${selectedTemple ? "open" : ""}`}>
            {selectedTemple && (
              <>
                <div className="drawer-header">
                  <button
                    type="button"
                    className="close-btn"
                    onClick={() => setSelectedTemple(null)}
                    title="Close"
                  >
                    ✕
                  </button>
                  <div className="drawer-badges">
                    {selectedTemple.category_name && (
                      <span
                        className="tag tag-category"
                        style={{
                          background:
                            selectedTemple.category_color || "#D97706",
                        }}
                      >
                        {selectedTemple.category_name}
                      </span>
                    )}
                    <span className="rating-badge">
                      Importance {selectedTemple.importance_rating ?? "-"}/10
                    </span>
                    <span className="tag">{selectedTemple.primary_deity}</span>
                  </div>
                  <h2 className="drawer-title">{selectedTemple.temple_name}</h2>
                  <div className="drawer-local">
                    {selectedTemple.temple_name_in_local_lang || ""}
                  </div>
                  <div className="drawer-submeta">
                    <span>🙏 {selectedTemple.god_name}</span>
                    <span>
                      📍{" "}
                      {selectedTemple.district
                        ? `${selectedTemple.district}, `
                        : ""}
                      {selectedTemple.state}
                      {selectedTemple.pincode
                        ? ` — ${selectedTemple.pincode}`
                        : ""}
                    </span>
                  </div>
                </div>

                <div className="drawer-body">
                  <div>
                    <div className="section-label">
                      History, Legend & Architecture
                    </div>
                    <div className="description-text">
                      {(selectedTemple.description || "")
                        .split(/\n\n+/)
                        .filter(Boolean)
                        .map((para, idx) => (
                          <p key={idx}>{para}</p>
                        ))}
                    </div>
                  </div>

                  <div>
                    <div className="section-label">Interesting Facts</div>
                    <div className="facts-list">
                      {selectedTemple.interesting_facts.length ? (
                        selectedTemple.interesting_facts.map((fact, idx) => (
                          <div key={idx} className="fact-item">
                            {fact}
                          </div>
                        ))
                      ) : (
                        <div className="fact-item">
                          No additional facts recorded.
                        </div>
                      )}
                    </div>
                  </div>

                  <div>
                    <div className="section-label">Nearby Shrines</div>
                    <div className="nearby-list">
                      {nearbyTemples.map(({ temple: nt, dist }) => (
                        <div
                          key={nt.temple_id}
                          className="nearby-item"
                          onClick={() => handleSelectTemple(nt)}
                        >
                          <span>
                            <strong>{nt.temple_name}</strong>{" "}
                            <span style={{ color: "var(--text-muted)" }}>
                              ({nt.state})
                            </span>
                          </span>
                          <span className="nearby-dist">
                            ~{Math.round(dist)} km
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="drawer-footer">
                  {selectedTemple.wiki_link && (
                    <a
                      href={selectedTemple.wiki_link}
                      className="btn"
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      📖 Wikipedia
                    </a>
                  )}
                  <a
                    href={`https://www.google.com/maps/search/?api=1&query=${selectedTemple.latitude},${selectedTemple.longitude}`}
                    className="btn btn-primary"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    📍 Google Maps
                  </a>
                </div>
              </>
            )}
          </aside>
        </section>
      </main>

      {categoryModalOpen && activeCategoryObj && (
        <div
          className="modal-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) setCategoryModalOpen(false);
          }}
        >
          <div className="modal">
            <div className="modal-header">
              <div>
                <div className="section-label" style={{ marginBottom: "2px" }}>
                  Category Overview
                </div>
                <h2
                  style={{
                    fontFamily: "var(--font-cormorant), Georgia, serif",
                    fontSize: "24px",
                  }}
                >
                  {activeCategoryObj.category_name}
                </h2>
              </div>
              <button
                type="button"
                className="close-btn"
                style={{ position: "static" }}
                onClick={() => setCategoryModalOpen(false)}
              >
                ✕
              </button>
            </div>
            <div className="modal-body">
              {activeCategoryObj.believed_by && (
                <div style={{ fontSize: "13px", color: "var(--text-muted)" }}>
                  Revered by: {activeCategoryObj.believed_by}
                </div>
              )}
              <div className="description-text">
                {(activeCategoryObj.description || "No description available.")
                  .split(/\n\n+/)
                  .filter(Boolean)
                  .map((para, idx) => (
                    <p key={idx}>{para}</p>
                  ))}
              </div>
              {activeCategoryObj.wiki_link && (
                <div>
                  <a
                    href={activeCategoryObj.wiki_link}
                    className="btn"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    📖 Read Category on Wikipedia
                  </a>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
