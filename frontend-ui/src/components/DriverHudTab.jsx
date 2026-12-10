import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  MapPin,
  Navigation,
  Radio,
  Scale,
  ShieldCheck,
  Truck,
  Volume2,
  VolumeX,
  XCircle,
} from 'lucide-react';
import { ALERT_CATALOG, MOCK_DRIVER_TRIP } from '../data/mockData';
import { getAlertsWsUrl } from '../services/api';
import { playSirenPattern, stopSiren, unlockAudio } from '../utils/audioAlert';

export default function DriverHudTab({ demoMode, onAlertReceived }) {
  const [audioEnabled, setAudioEnabled] = useState(false);
  const [wsStatus, setWsStatus] = useState('disconnected');
  const [activeAlert, setActiveAlert] = useState(null);
  const [alertHistory, setAlertHistory] = useState([]);
  const [liveWeight, setLiveWeight] = useState(MOCK_DRIVER_TRIP.live_weight_kg);

  const wsRef = useRef(null);
  const audioEnabledRef = useRef(audioEnabled);
  audioEnabledRef.current = audioEnabled;

  const triggerAlert = (type, customMessage) => {
    const meta = ALERT_CATALOG[type] || {
      title: type || 'COMPLIANCE ALERT',
      bannerText: customMessage || 'Attention required!',
      severity: 'CRITICAL',
    };
    const payload = {
      id: `HUD-${Date.now()}`,
      type,
      title: meta.title,
      message: customMessage || meta.bannerText,
      severity: meta.severity,
      timestamp: new Date().toTimeString().slice(0, 8),
    };

    setActiveAlert(payload);
    setAlertHistory((prev) => [payload, ...prev].slice(0, 8));
    onAlertReceived?.(payload);

    if (type === 'WEIGHT_VARIANCE_ALERT') {
      setLiveWeight(Number((MOCK_DRIVER_TRIP.preload_weight_kg - 18.4).toFixed(1)));
    }

    if (audioEnabledRef.current) {
      playSirenPattern(meta.severity === 'CRITICAL' ? 'critical' : 'high');
    } else {
      unlockAudio();
      playSirenPattern(meta.severity === 'CRITICAL' ? 'critical' : 'high');
      setAudioEnabled(true);
    }
  };

  const dismissAlert = () => {
    stopSiren();
    setActiveAlert(null);
  };

  useEffect(() => {
    if (demoMode) {
      setWsStatus('demo');
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      return undefined;
    }

    setWsStatus('connecting');
    const ws = new WebSocket(getAlertsWsUrl());
    wsRef.current = ws;

    ws.onopen = () => setWsStatus('connected');
    ws.onclose = () => setWsStatus('disconnected');
    ws.onerror = () => setWsStatus('disconnected');
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        const type = data.type || data.event_type;
        if (type && ALERT_CATALOG[type]) {
          triggerAlert(type, data.message);
        } else if (data.message) {
          triggerAlert('WEIGHT_VARIANCE_ALERT', data.message);
        }
        if (typeof data.live_weight_kg === 'number') {
          setLiveWeight(data.live_weight_kg);
        }
      } catch {
        // Ignore malformed WS frames
      }
    };

    return () => {
      ws.close();
      stopSiren();
    };
  }, [demoMode]);

  useEffect(() => () => stopSiren(), []);

  const weightDelta = Number((liveWeight - MOCK_DRIVER_TRIP.preload_weight_kg).toFixed(1));
  const weightAbnormal = Math.abs(weightDelta) > 5;

  return (
    <div className="max-w-lg mx-auto space-y-5 pb-10">
      {/* Full-Screen Flashing Emergency Overlay */}
      {activeAlert && (
        <div className="fixed inset-0 z-50 animate-siren-flash flex flex-col items-center justify-center p-6 text-center text-white">
          <AlertTriangle className="w-20 h-20 mb-4 animate-bounce text-yellow-200" />
          <div className="text-xs font-mono uppercase tracking-[0.25em] bg-black/30 px-3.5 py-1 rounded-full mb-3">
            {activeAlert.type} · {activeAlert.timestamp}
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight max-w-md leading-tight">
            {activeAlert.message}
          </h2>
          <p className="mt-3 text-sm text-white/90 max-w-sm">
            Audio siren active. Acknowledge only after bringing vehicle to a safe compliance check.
          </p>
          <button
            type="button"
            onClick={dismissAlert}
            className="mt-8 inline-flex items-center gap-2 px-7 py-4 rounded-full bg-white text-[#D70015] font-bold text-sm shadow-2xl active:scale-95 transition"
          >
            <XCircle className="w-5 h-5" />
            Acknowledge &amp; Silence Siren
          </button>
        </div>
      )}

      {/* Driver HUD Header Card */}
      <div className="bg-white border border-black/[0.06] rounded-3xl p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-[#0071E3]/10 flex items-center justify-center">
              <Truck className="w-5 h-5 text-[#0071E3]" />
            </div>
            <div>
              <div className="text-base font-semibold text-[#1D1D1F]">{MOCK_DRIVER_TRIP.truck_id}</div>
              <div className="text-xs text-[#6E6E73]">Driver: {MOCK_DRIVER_TRIP.driver_name}</div>
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              if (!audioEnabled) {
                unlockAudio();
                setAudioEnabled(true);
              } else {
                stopSiren();
                setAudioEnabled(false);
              }
            }}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-full text-xs font-medium border transition ${
              audioEnabled
                ? 'bg-[#EBFBF0] text-[#1D8F41] border-[#34C759]/30'
                : 'bg-[#FFF8EB] text-[#B26200] border-[#FF9500]/30'
            }`}
          >
            {audioEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            {audioEnabled ? 'Siren Armed' : 'Arm Audio'}
          </button>
        </div>

        <div className="mt-4 pt-3.5 border-t border-black/[0.06] flex items-center justify-between text-xs">
          <span className="text-[#6E6E73] flex items-center gap-1.5">
            <Radio
              className={`w-3.5 h-3.5 ${
                wsStatus === 'connected'
                  ? 'text-[#34C759]'
                  : wsStatus === 'demo'
                  ? 'text-[#0071E3]'
                  : 'text-[#FF9500]'
              }`}
            />
            Stream:{' '}
            <strong className="text-[#1D1D1F] uppercase">{wsStatus}</strong>
          </span>
          <span className="font-mono font-semibold text-[#1D1D1F] tabular-nums">
            {MOCK_DRIVER_TRIP.speed_kmh} km/h
          </span>
        </div>
      </div>

      {/* Assigned Authorized Dumping Site */}
      <div className="bg-white border border-[#34C759]/30 rounded-3xl p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
        <div className="flex items-center justify-between mb-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#1D8F41]">
            <ShieldCheck className="w-4 h-4 text-[#34C759]" />
            Assigned Dumping Site
          </span>
          <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-[#EBFBF0] text-[#1D8F41] font-medium">
            Lowest Pop Impact
          </span>
        </div>
        <h3 className="text-lg font-semibold tracking-[-0.02em] text-[#1D1D1F] leading-snug">
          {MOCK_DRIVER_TRIP.assigned_site.name}
        </h3>
        <div className="mt-4 grid grid-cols-3 gap-2.5 text-center">
          <div className="bg-[#F5F5F7] rounded-2xl p-3">
            <div className="text-[10px] text-[#86868B] uppercase font-medium">Pop Density</div>
            <div className="text-sm font-semibold text-[#1D8F41] font-mono tabular-nums mt-0.5">
              {MOCK_DRIVER_TRIP.assigned_site.pop_density_per_km2}/km²
            </div>
          </div>
          <div className="bg-[#F5F5F7] rounded-2xl p-3">
            <div className="text-[10px] text-[#86868B] uppercase font-medium">Buffer</div>
            <div className="text-sm font-semibold text-[#1D1D1F] font-mono tabular-nums mt-0.5">
              {MOCK_DRIVER_TRIP.assigned_site.residential_buffer_m} m
            </div>
          </div>
          <div className="bg-[#F5F5F7] rounded-2xl p-3">
            <div className="text-[10px] text-[#86868B] uppercase font-medium">ETA</div>
            <div className="text-sm font-semibold text-[#0071E3] font-mono tabular-nums mt-0.5">
              {MOCK_DRIVER_TRIP.assigned_site.eta_min} min
            </div>
          </div>
        </div>
        <div className="mt-4 flex items-center justify-between text-xs text-[#6E6E73]">
          <span className="flex items-center gap-1">
            <MapPin className="w-3.5 h-3.5 text-[#34C759]" />
            {MOCK_DRIVER_TRIP.assigned_site.distance_km} km remaining
          </span>
          <span className="flex items-center gap-1 text-[#1D8F41] font-semibold">
            <Navigation className="w-3.5 h-3.5" /> Route Locked
          </span>
        </div>
      </div>

      {/* Pre-load vs Live Truck-Bed Weight */}
      <div className="bg-white border border-black/[0.06] rounded-3xl p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
        <div className="flex items-center justify-between mb-3.5">
          <span className="text-xs font-semibold uppercase tracking-wider text-[#6E6E73] flex items-center gap-1.5">
            <Scale className="w-4 h-4 text-[#0071E3]" />
            Load Weight Telemetry
          </span>
          <span
            className={`text-xs font-mono font-semibold px-2.5 py-0.5 rounded-full tabular-nums ${
              weightAbnormal
                ? 'bg-[#FFF0F0] text-[#D70015]'
                : 'bg-[#EBFBF0] text-[#1D8F41]'
            }`}
          >
            Δ {weightDelta > 0 ? `+${weightDelta}` : weightDelta} kg
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="bg-[#F5F5F7] rounded-2xl p-4">
            <div className="text-[11px] text-[#6E6E73]">Pre-Load Weight</div>
            <div className="text-2xl font-bold text-[#1D1D1F] font-mono tabular-nums mt-1">
              {MOCK_DRIVER_TRIP.preload_weight_kg.toFixed(1)}
              <span className="text-xs font-normal text-[#86868B] ml-1">kg</span>
            </div>
          </div>
          <div
            className={`rounded-2xl p-4 ${
              weightAbnormal ? 'bg-[#FFF0F0] border border-[#FF3B30]/30' : 'bg-[#F5F5F7]'
            }`}
          >
            <div className="text-[11px] text-[#6E6E73]">Live Truck-Bed</div>
            <div
              className={`text-2xl font-bold font-mono tabular-nums mt-1 ${
                weightAbnormal ? 'text-[#D70015]' : 'text-[#0071E3]'
              }`}
            >
              {liveWeight.toFixed(1)}
              <span className="text-xs font-normal text-[#86868B] ml-1">kg</span>
            </div>
          </div>
        </div>
      </div>

      {/* Simulation Controls */}
      <div className="bg-white border border-black/[0.06] rounded-3xl p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
        <div className="text-xs font-semibold uppercase tracking-wider text-[#86868B] mb-3">
          Simulate Driver Alerts
        </div>
        <div className="grid grid-cols-1 gap-2">
          <button
            type="button"
            onClick={() => triggerAlert('WASTE_FALL_DETECTED')}
            className="w-full py-2.5 px-4 rounded-2xl bg-[#FFF0F0] hover:bg-[#FFE3E3] text-[#C92A2A] text-xs font-semibold text-left transition"
          >
            Trigger WASTE_FALL_DETECTED
          </button>
          <button
            type="button"
            onClick={() => triggerAlert('WEIGHT_VARIANCE_ALERT')}
            className="w-full py-2.5 px-4 rounded-2xl bg-[#FFF8EB] hover:bg-[#FEF0D4] text-[#B26200] text-xs font-semibold text-left transition"
          >
            Trigger WEIGHT_VARIANCE_ALERT
          </button>
          <button
            type="button"
            onClick={() => triggerAlert('ILLEGAL_DUMP_ALERT')}
            className="w-full py-2.5 px-4 rounded-2xl bg-[#FFF0F5] hover:bg-[#FFE0EB] text-[#B91C52] text-xs font-semibold text-left transition"
          >
            Trigger ILLEGAL_DUMP_ALERT
          </button>
        </div>
      </div>

      {/* Session Alert Log */}
      {alertHistory.length > 0 && (
        <div className="bg-white border border-black/[0.06] rounded-3xl p-5 shadow-[0_2px_18px_rgba(0,0,0,0.04)]">
          <div className="text-xs font-semibold text-[#86868B] uppercase mb-2.5">
            Session Alert Log
          </div>
          <div className="space-y-2">
            {alertHistory.map((item) => (
              <div
                key={item.id}
                className="text-xs bg-[#F5F5F7] rounded-xl p-3 flex items-center justify-between gap-2"
              >
                <span className="text-[#1D1D1F] font-medium truncate">{item.message}</span>
                <span className="text-[#86868B] font-mono shrink-0">{item.timestamp}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
