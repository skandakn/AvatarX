import React, { useEffect, useMemo, useState } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import { Circle, CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer } from 'react-leaflet';
import {
  Activity,
  AlertOctagon,
  Map as MapIcon,
  Navigation,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react';
import {
  MOCK_COMPLIANCE_ALERTS,
  MOCK_DRIVER_TRIP,
  MOCK_TRUCK_ROUTE,
  MOCK_WEIGHT_SERIES,
} from '../data/mockData';
import { fetchGeoSites } from '../services/api';

const truckIcon = L.divIcon({
  className: 'custom-truck-marker',
  html: `<div style="width:28px;height:28px;border-radius:9999px;background:#06b6d4;border:3px solid #ecfeff;box-shadow:0 0 14px rgba(6,182,212,0.85);display:flex;align-items:center;justify-content:center;color:#0f172a;font-weight:900;font-size:11px;">T7</div>`,
  iconSize: [28, 28],
  iconAnchor: [14, 14],
});

function getRiskColor(site) {
  if (site.risk_level === 'CRITICAL' || site.pop_density_per_km2 > 5000) return '#ef4444';
  if (site.risk_level === 'HIGH' || site.pop_density_per_km2 > 2000) return '#f59e0b';
  return '#10b981';
}

function WeightComparisonChart({ data }) {
  const width = 560;
  const height = 190;
  const padX = 42;
  const padY = 22;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const minW = Math.min(...data.map((d) => Math.min(d.preload, d.transit))) - 5;
  const maxW = Math.max(...data.map((d) => Math.max(d.preload, d.transit))) + 5;
  const range = maxW - minW || 1;

  const xPos = (idx) => padX + (idx / Math.max(1, data.length - 1)) * innerW;
  const yPos = (val) => padY + innerH - ((val - minW) / range) * innerH;

  const preloadPath = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xPos(i).toFixed(1)} ${yPos(d.preload).toFixed(1)}`)
    .join(' ');
  const transitPath = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xPos(i).toFixed(1)} ${yPos(d.transit).toFixed(1)}`)
    .join(' ');

  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-48">
        {[0, 0.25, 0.5, 0.75, 1].map((t, i) => {
          const y = padY + t * innerH;
          const labelVal = (maxW - t * range).toFixed(0);
          return (
            <g key={i}>
              <line x1={padX} y1={y} x2={width - padX} y2={y} stroke="#1e293b" strokeWidth="1" />
              <text x={padX - 6} y={y + 4} textAnchor="end" fill="#64748b" fontSize="10">
                {labelVal}
              </text>
            </g>
          );
        })}

        <path d={preloadPath} fill="none" stroke="#94a3b8" strokeWidth="2" strokeDasharray="5 4" />
        <path d={transitPath} fill="none" stroke="#06b6d4" strokeWidth="3" />

        {data.map((d, i) => (
          <g key={i}>
            <circle cx={xPos(i)} cy={yPos(d.transit)} r="4" fill="#06b6d4" stroke="#0f172a" strokeWidth="1.5" />
            <text x={xPos(i)} y={height - 4} textAnchor="middle" fill="#64748b" fontSize="10">
              {d.time}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}

export default function AdminFleetTab({ demoMode, sessionAlerts = [], onBackendStatus }) {
  const [sites, setSites] = useState([]);
  const [alerts, setAlerts] = useState(MOCK_COMPLIANCE_ALERTS);
  const [selectedSite, setSelectedSite] = useState(null);
  const [loading, setLoading] = useState(false);

  const loadGeo = async () => {
    setLoading(true);
    try {
      const data = await fetchGeoSites(demoMode);
      setSites(data.sites);
      setAlerts(data.alerts);
      if (data.sites.length > 0 && !selectedSite) {
        setSelectedSite(data.sites[0]);
      }
      onBackendStatus?.(data.source === 'live' ? 'connected' : 'demo');
    } catch {
      onBackendStatus?.('error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadGeo();
  }, [demoMode]);

  const combinedAlerts = useMemo(() => {
    const mappedSession = sessionAlerts.map((a) => ({
      id: a.id,
      timestamp: a.timestamp,
      truck_id: MOCK_DRIVER_TRIP.truck_id,
      type: a.type,
      message: a.message,
      severity: a.severity,
      location: '13.1485, 77.3290 (Live GPS)',
      status: 'ACTIVE',
    }));
    return [...mappedSession, ...alerts];
  }, [sessionAlerts, alerts]);

  const currentTruckPos = MOCK_TRUCK_ROUTE[MOCK_TRUCK_ROUTE.length - 1];

  return (
    <div className="space-y-6">
      {/* Top Row: Leaflet Fleet & Population-Density Map + Site Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-slate-900/90 border border-slate-800 rounded-2xl p-4 shadow-xl">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
            <div>
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <MapIcon className="w-5 h-5 text-cyan-400" />
                Live Fleet GPS &amp; Population-Safe Dumpsite Planner
              </h2>
              <p className="text-xs text-slate-400">
                Click any site marker or risk zone to inspect population density &amp; residential buffer
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px]">
              <span className="flex items-center gap-1.5 text-emerald-300">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Safe Low-Pop
              </span>
              <span className="flex items-center gap-1.5 text-amber-300">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Restricted
              </span>
              <span className="flex items-center gap-1.5 text-red-300">
                <span className="w-2.5 h-2.5 rounded-full bg-red-500" /> High-Pop Risk
              </span>
              <button
                type="button"
                onClick={loadGeo}
                className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
                title="Refresh /api/geo/sites"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>

          <div className="h-[420px] rounded-xl overflow-hidden border border-slate-800">
            <MapContainer
              center={[13.06, 77.42]}
              zoom={10}
              scrollWheelZoom
              className="w-full h-full"
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
              />

              {/* Truck Route Breadcrumb */}
              <Polyline
                positions={MOCK_TRUCK_ROUTE}
                pathOptions={{ color: '#06b6d4', weight: 4, dashArray: '6 6' }}
              />

              {/* Live Truck GPS Marker */}
              <Marker position={currentTruckPos} icon={truckIcon}>
                <Popup>
                  <div className="text-slate-900 text-xs space-y-1">
                    <div className="font-bold">{MOCK_DRIVER_TRIP.truck_id} (Live)</div>
                    <div>Driver: {MOCK_DRIVER_TRIP.driver_name}</div>
                    <div>Speed: {MOCK_DRIVER_TRIP.speed_kmh} km/h</div>
                    <div>Load: {MOCK_DRIVER_TRIP.live_weight_kg} kg</div>
                  </div>
                </Popup>
              </Marker>

              {/* Population-Density Risk Heatmap & Suitability Markers */}
              {sites.map((site) => {
                const color = getRiskColor(site);
                const radiusMeters = Math.max(900, Math.min(4500, site.pop_density_per_km2 * 0.65));
                return (
                  <React.Fragment key={site.id}>
                    <Circle
                      center={[site.lat, site.lng]}
                      radius={radiusMeters}
                      pathOptions={{
                        color,
                        fillColor: color,
                        fillOpacity: 0.18,
                        weight: 1,
                      }}
                    />
                    <CircleMarker
                      center={[site.lat, site.lng]}
                      radius={9}
                      pathOptions={{
                        color: '#ffffff',
                        weight: 2,
                        fillColor: color,
                        fillOpacity: 0.95,
                      }}
                      eventHandlers={{
                        click: () => setSelectedSite(site),
                      }}
                    >
                      <Popup>
                        <div className="text-slate-900 text-xs space-y-1 min-w-[190px]">
                          <div className="font-bold text-sm">{site.name}</div>
                          <div>
                            Pop Density: <strong>{site.pop_density_per_km2} / km²</strong>
                          </div>
                          <div>
                            Residential Buffer: <strong>{site.residential_buffer_m} m</strong>
                          </div>
                          <div>
                            Suitability: <strong>{site.suitability_score}/100</strong>
                          </div>
                        </div>
                      </Popup>
                    </CircleMarker>
                  </React.Fragment>
                );
              })}
            </MapContainer>
          </div>
        </div>

        {/* Right: Selected Dumpsite Inspector */}
        <div className="lg:col-span-4 bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-xl flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold text-white flex items-center gap-2 mb-3">
              <Users className="w-4 h-4 text-cyan-400" />
              Dumpsite Suitability Inspector
            </h3>
            {selectedSite ? (
              <div className="space-y-4">
                <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[11px] font-mono text-slate-400">{selectedSite.id}</span>
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                        selectedSite.risk_level === 'LOW'
                          ? 'bg-emerald-500/20 text-emerald-300'
                          : selectedSite.risk_level === 'HIGH'
                          ? 'bg-amber-500/20 text-amber-300'
                          : 'bg-red-500/20 text-red-300'
                      }`}
                    >
                      {selectedSite.status}
                    </span>
                  </div>
                  <div className="text-sm font-bold text-white">{selectedSite.name}</div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
                    <div className="text-[11px] text-slate-400">pop_density_per_km2</div>
                    <div className="text-xl font-black font-mono text-white mt-1">
                      {selectedSite.pop_density_per_km2}
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
                    <div className="text-[11px] text-slate-400">Residential Buffer</div>
                    <div className="text-xl font-black font-mono text-cyan-300 mt-1">
                      {selectedSite.residential_buffer_m} m
                    </div>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-950 border border-slate-800">
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-slate-400">Suitability Score</span>
                    <span className="font-mono font-bold text-white">
                      {selectedSite.suitability_score} / 100
                    </span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all"
                      style={{
                        width: `${selectedSite.suitability_score}%`,
                        backgroundColor: getRiskColor(selectedSite),
                      }}
                    />
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">Click any site marker on the map to inspect.</p>
            )}
          </div>

          <div className="mt-4 pt-4 border-t border-slate-800 space-y-2">
            <div className="text-xs font-semibold text-slate-400 uppercase">All Candidate Sites</div>
            <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
              {sites.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSelectedSite(s)}
                  className={`w-full text-left px-2.5 py-2 rounded-lg text-xs flex items-center justify-between transition ${
                    selectedSite?.id === s.id
                      ? 'bg-cyan-500/15 border border-cyan-500/40 text-white'
                      : 'bg-slate-950/60 hover:bg-slate-800 text-slate-300'
                  }`}
                >
                  <span className="truncate pr-2">{s.name}</span>
                  <span className="font-mono shrink-0 text-[11px]">{s.pop_density_per_km2}/km²</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Row: Pre-load vs Transit Weight Chart + Live Compliance Alert Table */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-xl">
          <div className="flex items-center justify-between mb-2">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <Activity className="w-4 h-4 text-cyan-400" />
                Pre-Load vs. Transit Weight (kg)
              </h3>
              <p className="text-xs text-slate-400">Continuous load-cell telemetry ({MOCK_DRIVER_TRIP.truck_id})</p>
            </div>
            <div className="flex items-center gap-3 text-[11px]">
              <span className="text-slate-400">— Pre-load</span>
              <span className="text-cyan-400 font-semibold">— Transit</span>
            </div>
          </div>
          <WeightComparisonChart data={MOCK_WEIGHT_SERIES} />
        </div>

        <div className="lg:col-span-7 bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold text-white flex items-center gap-2">
                <AlertOctagon className="w-4 h-4 text-red-400" />
                Live Compliance Alert Feed
              </h3>
              <p className="text-xs text-slate-400">Real-time route, fall, and weight-variance violations</p>
            </div>
            <span className="inline-flex items-center gap-1 text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 px-2.5 py-1 rounded-full">
              <ShieldCheck className="w-3.5 h-3.5" /> Monitoring Active
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 uppercase text-[11px]">
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Truck</th>
                  <th className="py-2 pr-3">Alert Type</th>
                  <th className="py-2 pr-3">Location</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {combinedAlerts.map((alt) => (
                  <tr key={alt.id} className="hover:bg-slate-800/30">
                    <td className="py-2.5 pr-3 font-mono text-slate-400">{alt.timestamp}</td>
                    <td className="py-2.5 pr-3 font-semibold text-white">{alt.truck_id}</td>
                    <td className="py-2.5 pr-3">
                      <div className="font-semibold text-slate-200">{alt.type}</div>
                      <div className="text-[11px] text-slate-400 truncate max-w-[230px]">
                        {alt.message}
                      </div>
                    </td>
                    <td className="py-2.5 pr-3 text-slate-300 font-mono text-[11px]">
                      <span className="inline-flex items-center gap-1">
                        <Navigation className="w-3 h-3 text-cyan-400" />
                        {alt.location}
                      </span>
                    </td>
                    <td className="py-2.5">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          alt.status === 'RESOLVED'
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : alt.status === 'ACTIVE'
                            ? 'bg-red-500/20 text-red-300 animate-pulse'
                            : 'bg-amber-500/15 text-amber-300'
                        }`}
                      >
                        {alt.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
