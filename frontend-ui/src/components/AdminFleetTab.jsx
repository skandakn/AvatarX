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
  html: `<div style="width:30px;height:30px;border-radius:9999px;background:#0071E3;border:3px solid #ffffff;box-shadow:0 4px 12px rgba(0,113,227,0.45);display:flex;align-items:center;justify-content:center;color:#ffffff;font-weight:700;font-size:11px;">T7</div>`,
  iconSize: [30, 30],
  iconAnchor: [15, 15],
});

function getRiskColor(site) {
  if (site.risk_level === 'CRITICAL' || site.pop_density_per_km2 > 5000) return '#FF3B30';
  if (site.risk_level === 'HIGH' || site.pop_density_per_km2 > 2000) return '#FF9500';
  return '#34C759';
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
              <line x1={padX} y1={y} x2={width - padX} y2={y} stroke="#E5E5EA" strokeWidth="1" />
              <text x={padX - 6} y={y + 4} textAnchor="end" fill="#86868B" fontSize="10">
                {labelVal}
              </text>
            </g>
          );
        })}

        <path d={preloadPath} fill="none" stroke="#8E8E93" strokeWidth="2" strokeDasharray="5 4" />
        <path d={transitPath} fill="none" stroke="#0071E3" strokeWidth="3" />

        {data.map((d, i) => (
          <g key={i}>
            <circle cx={xPos(i)} cy={yPos(d.transit)} r="4" fill="#0071E3" stroke="#FFFFFF" strokeWidth="2" />
            <text x={xPos(i)} y={height - 4} textAnchor="middle" fill="#86868B" fontSize="10">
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
    <div className="space-y-8">
      <div>
        <h2 className="text-2xl sm:text-3xl font-semibold tracking-[-0.03em] text-[#1D1D1F]">
          Fleet Compliance &amp; Safe Siting
        </h2>
        <p className="text-sm text-[#6E6E73] mt-1">
          Live GPS tracking, population-density dumpsite suitability, and weight telemetry.
        </p>
      </div>

      {/* Top Row: Map + Site Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 bg-white border border-black/[0.06] rounded-3xl p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F] flex items-center gap-2">
                <MapIcon className="w-4 h-4 text-[#0071E3]" />
                Live Fleet GPS &amp; Dumpsite Map
              </h3>
              <p className="text-xs text-[#6E6E73] mt-0.5">
                Click any marker to inspect population density and residential buffer
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px] font-medium text-[#6E6E73]">
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-[#34C759]" /> Safe Low-Pop
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-[#FF9500]" /> Restricted
              </span>
              <span className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-[#FF3B30]" /> High-Pop Risk
              </span>
              <button
                type="button"
                onClick={loadGeo}
                className="p-2 rounded-full bg-[#F5F5F7] hover:bg-[#E8E8ED] text-[#1D1D1F] transition"
                title="Refresh /api/geo/sites"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              </button>
            </div>
          </div>

          <div className="h-[420px] rounded-2xl overflow-hidden border border-black/[0.06]">
            <MapContainer
              center={[13.06, 77.42]}
              zoom={10}
              scrollWheelZoom
              className="w-full h-full"
            >
              <TileLayer
                attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
                url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
              />

              <Polyline
                positions={MOCK_TRUCK_ROUTE}
                pathOptions={{ color: '#0071E3', weight: 4, dashArray: '6 6' }}
              />

              <Marker position={currentTruckPos} icon={truckIcon}>
                <Popup>
                  <div className="text-[#1D1D1F] text-xs space-y-1">
                    <div className="font-bold">{MOCK_DRIVER_TRIP.truck_id} (Live)</div>
                    <div>Driver: {MOCK_DRIVER_TRIP.driver_name}</div>
                    <div>Speed: {MOCK_DRIVER_TRIP.speed_kmh} km/h</div>
                    <div>Load: {MOCK_DRIVER_TRIP.live_weight_kg} kg</div>
                  </div>
                </Popup>
              </Marker>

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
                        fillOpacity: 0.16,
                        weight: 1.5,
                      }}
                    />
                    <CircleMarker
                      center={[site.lat, site.lng]}
                      radius={9}
                      pathOptions={{
                        color: '#ffffff',
                        weight: 2.5,
                        fillColor: color,
                        fillOpacity: 0.95,
                      }}
                      eventHandlers={{
                        click: () => setSelectedSite(site),
                      }}
                    >
                      <Popup>
                        <div className="text-[#1D1D1F] text-xs space-y-1 min-w-[190px]">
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

        {/* Right: Dumpsite Suitability Inspector */}
        <div className="lg:col-span-4 bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)] flex flex-col justify-between">
          <div>
            <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F] flex items-center gap-2 mb-4">
              <Users className="w-4 h-4 text-[#0071E3]" />
              Dumpsite Suitability
            </h3>
            {selectedSite ? (
              <div className="space-y-3.5">
                <div className="p-4 rounded-2xl bg-[#F5F5F7]">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[11px] font-mono text-[#86868B]">{selectedSite.id}</span>
                    <span
                      className={`text-[10px] font-semibold px-2.5 py-0.5 rounded-full ${
                        selectedSite.risk_level === 'LOW'
                          ? 'bg-[#EBFBF0] text-[#1D8F41]'
                          : selectedSite.risk_level === 'HIGH'
                          ? 'bg-[#FFF8EB] text-[#B26200]'
                          : 'bg-[#FFF0F0] text-[#D70015]'
                      }`}
                    >
                      {selectedSite.status}
                    </span>
                  </div>
                  <div className="text-sm font-semibold text-[#1D1D1F]">{selectedSite.name}</div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div className="p-3.5 rounded-2xl bg-[#F5F5F7]">
                    <div className="text-[11px] text-[#6E6E73]">Pop Density / km²</div>
                    <div className="text-xl font-bold font-mono tabular-nums text-[#1D1D1F] mt-1">
                      {selectedSite.pop_density_per_km2}
                    </div>
                  </div>
                  <div className="p-3.5 rounded-2xl bg-[#F5F5F7]">
                    <div className="text-[11px] text-[#6E6E73]">Residential Buffer</div>
                    <div className="text-xl font-bold font-mono tabular-nums text-[#0071E3] mt-1">
                      {selectedSite.residential_buffer_m} m
                    </div>
                  </div>
                </div>

                <div className="p-3.5 rounded-2xl bg-[#F5F5F7]">
                  <div className="flex justify-between text-xs mb-2">
                    <span className="text-[#6E6E73]">Suitability Score</span>
                    <span className="font-mono font-semibold text-[#1D1D1F] tabular-nums">
                      {selectedSite.suitability_score} / 100
                    </span>
                  </div>
                  <div className="w-full h-2 bg-white rounded-full overflow-hidden">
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
              <p className="text-xs text-[#6E6E73]">Click any site marker on the map to inspect.</p>
            )}
          </div>

          <div className="mt-5 pt-4 border-t border-black/[0.06] space-y-2">
            <div className="text-[11px] font-semibold text-[#86868B] uppercase tracking-wider">
              Candidate Sites
            </div>
            <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
              {sites.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => setSelectedSite(s)}
                  className={`w-full text-left px-3 py-2 rounded-xl text-xs flex items-center justify-between transition ${
                    selectedSite?.id === s.id
                      ? 'bg-[#0071E3]/10 text-[#0071E3] font-semibold'
                      : 'bg-[#F5F5F7] hover:bg-[#E8E8ED] text-[#1D1D1F]'
                  }`}
                >
                  <span className="truncate pr-2">{s.name}</span>
                  <span className="font-mono shrink-0 text-[11px] tabular-nums">
                    {s.pop_density_per_km2}/km²
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Row: Weight Chart + Compliance Alert Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F] flex items-center gap-2">
                <Activity className="w-4 h-4 text-[#0071E3]" />
                Pre-Load vs. Transit Weight
              </h3>
              <p className="text-xs text-[#6E6E73] mt-0.5">
                Load-cell telemetry ({MOCK_DRIVER_TRIP.truck_id})
              </p>
            </div>
            <div className="flex items-center gap-3 text-[11px]">
              <span className="text-[#86868B]">— Pre-load</span>
              <span className="text-[#0071E3] font-semibold">— Transit</span>
            </div>
          </div>
          <WeightComparisonChart data={MOCK_WEIGHT_SERIES} />
        </div>

        <div className="lg:col-span-7 bg-white border border-black/[0.06] rounded-3xl p-6 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-base font-semibold tracking-[-0.01em] text-[#1D1D1F] flex items-center gap-2">
                <AlertOctagon className="w-4 h-4 text-[#FF3B30]" />
                Live Compliance Alert Feed
              </h3>
              <p className="text-xs text-[#6E6E73] mt-0.5">
                Real-time route, exit-fall, and weight-variance events
              </p>
            </div>
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-[#1D8F41] bg-[#EBFBF0] px-3 py-1 rounded-full">
              <ShieldCheck className="w-3.5 h-3.5 text-[#34C759]" /> Active
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-black/[0.06] text-[#86868B] uppercase text-[10px] tracking-wider">
                  <th className="py-2.5 pr-3 font-semibold">Time</th>
                  <th className="py-2.5 pr-3 font-semibold">Truck</th>
                  <th className="py-2.5 pr-3 font-semibold">Alert Type</th>
                  <th className="py-2.5 pr-3 font-semibold">Location</th>
                  <th className="py-2.5 font-semibold">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-black/[0.05]">
                {combinedAlerts.map((alt) => (
                  <tr key={alt.id} className="hover:bg-[#F5F5F7]/60 transition">
                    <td className="py-3 pr-3 font-mono text-[#6E6E73]">{alt.timestamp}</td>
                    <td className="py-3 pr-3 font-semibold text-[#1D1D1F]">{alt.truck_id}</td>
                    <td className="py-3 pr-3">
                      <div className="font-semibold text-[#1D1D1F]">{alt.type}</div>
                      <div className="text-[11px] text-[#6E6E73] truncate max-w-[230px]">
                        {alt.message}
                      </div>
                    </td>
                    <td className="py-3 pr-3 text-[#6E6E73] font-mono text-[11px]">
                      <span className="inline-flex items-center gap-1">
                        <Navigation className="w-3 h-3 text-[#0071E3]" />
                        {alt.location}
                      </span>
                    </td>
                    <td className="py-3">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] font-semibold ${
                          alt.status === 'RESOLVED'
                            ? 'bg-[#EBFBF0] text-[#1D8F41]'
                            : alt.status === 'ACTIVE'
                            ? 'bg-[#FFF0F0] text-[#D70015] animate-pulse'
                            : 'bg-[#FFF8EB] text-[#B26200]'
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
