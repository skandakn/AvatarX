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
  const [wsStatus, setWsStatus] = useState('disconnected'); // disconnected | connecting | connected | demo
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
      // Attempt playback even if not pre-unlocked (works if triggered by user click)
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
    <div className="max-w-md mx-auto space-y-4 pb-8">
      {/* Full-Screen Flashing Alert Banner */}
      {activeAlert && (
        <div className="fixed inset-0 z-50 animate-siren-flash flex flex-col items-center justify-center p-6 text-center text-white">
          <AlertTriangle className="w-20 h-20 mb-4 animate-bounce text-yellow-300" />
          <div className="text-xs font-mono uppercase tracking-[0.25em] bg-black/40 px-3 py-1 rounded-full mb-3">
            {activeAlert.type} · {activeAlert.timestamp}
          </div>
          <h2 className="text-2xl sm:text-3xl font-black tracking-tight max-w-md leading-tight">
            {activeAlert.message}
          </h2>
          <p className="mt-3 text-sm text-red-100 max-w-sm">
            Audio siren active. Acknowledge only after bringing vehicle to a safe compliance check.
          </p>
          <button
            type="button"
            onClick={dismissAlert}
            className="mt-8 inline-flex items-center gap-2 px-7 py-4 rounded-2xl bg-white text-red-700 font-extrabold text-base shadow-2xl active:scale-95 transition"
          >
            <XCircle className="w-5 h-5" />
            ACKNOWLEDGE &amp; SILENCE SIREN
          </button>
        </div>
      )}

      {/* Driver HUD Header Card */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 shadow-xl">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center">
              <Truck className="w-5 h-5 text-cyan-400" />
            </div>
            <div>
              <div className="text-sm font-bold text-white">{MOCK_DRIVER_TRIP.truck_id}</div>
              <div className="text-xs text-slate-400">Driver: {MOCK_DRIVER_TRIP.driver_name}</div>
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
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border transition ${
              audioEnabled
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
            }`}
          >
            {audioEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
            {audioEnabled ? 'Siren Armed' : 'Arm Audio'}
          </button>
        </div>

        <div className="mt-3 pt-3 border-t border-slate-800 flex items-center justify-between text-xs">
          <span className="text-slate-400 flex items-center gap-1.5">
            <Radio
              className={`w-3.5 h-3.5 ${
                wsStatus === 'connected'
                  ? 'text-emerald-400'
                  : wsStatus === 'demo'
                  ? 'text-cyan-400'
                  : 'text-amber-400'
              }`}
            />
            WS /ws/alerts:{' '}
            <strong className="text-slate-200 uppercase">{wsStatus}</strong>
          </span>
          <span className="font-mono text-slate-300">{MOCK_DRIVER_TRIP.speed_kmh} km/h</span>
        </div>
      </div>

      {/* Assigned Authorized Dumping Site */}
      <div className="bg-gradient-to-br from-emerald-950/80 to-slate-900 border border-emerald-500/30 rounded-2xl p-4 shadow-xl">
        <div className="flex items-center justify-between mb-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-emerald-300">
            <ShieldCheck className="w-4 h-4" />
            Assigned Authorized Dumping Site
          </span>
          <span className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-300 font-semibold">
            Lowest Pop Impact
          </span>
        </div>
        <h3 className="text-base font-bold text-white leading-snug">
          {MOCK_DRIVER_TRIP.assigned_site.name}
        </h3>
        <div className="mt-3 grid grid-cols-3 gap-2 text-center">
          <div className="bg-slate-950/60 rounded-xl p-2 border border-slate-800">
            <div className="text-[10px] text-slate-400 uppercase">Pop Density</div>
            <div className="text-sm font-bold text-emerald-300 font-mono">
              {MOCK_DRIVER_TRIP.assigned_site.pop_density_per_km2}/km²
            </div>
          </div>
          <div className="bg-slate-950/60 rounded-xl p-2 border border-slate-800">
            <div className="text-[10px] text-slate-400 uppercase">Buffer</div>
            <div className="text-sm font-bold text-slate-100 font-mono">
              {MOCK_DRIVER_TRIP.assigned_site.residential_buffer_m} m
            </div>
          </div>
          <div className="bg-slate-950/60 rounded-xl p-2 border border-slate-800">
            <div className="text-[10px] text-slate-400 uppercase">ETA</div>
            <div className="text-sm font-bold text-cyan-300 font-mono">
              {MOCK_DRIVER_TRIP.assigned_site.eta_min} min
            </div>
          </div>
        </div>
        <div className="mt-3 flex items-center justify-between text-xs text-slate-300">
          <span className="flex items-center gap-1">
            <MapPin className="w-3.5 h-3.5 text-emerald-400" />
            {MOCK_DRIVER_TRIP.assigned_site.distance_km} km remaining
          </span>
          <span className="flex items-center gap-1 text-emerald-300 font-semibold">
            <Navigation className="w-3.5 h-3.5" /> Route Locked
          </span>
        </div>
      </div>

      {/* Pre-load vs Live Truck-Bed Weight */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 shadow-xl">
        <div className="flex items-center justify-between mb-3">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
            <Scale className="w-4 h-4 text-cyan-400" />
            Load Weight Telemetry
          </span>
          <span
            className={`text-xs font-mono font-bold px-2 py-0.5 rounded-full ${
              weightAbnormal
                ? 'bg-red-500/20 text-red-300 border border-red-500/40'
                : 'bg-emerald-500/15 text-emerald-300'
            }`}
          >
            Δ {weightDelta > 0 ? `+${weightDelta}` : weightDelta} kg
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="bg-slate-950/80 border border-slate-800 rounded-xl p-3">
            <div className="text-[11px] text-slate-400">Trip Pre-Load Weight</div>
            <div className="text-2xl font-black text-white font-mono mt-1">
              {MOCK_DRIVER_TRIP.preload_weight_kg.toFixed(1)}
              <span className="text-xs font-normal text-slate-400 ml-1">kg</span>
            </div>
          </div>
          <div
            className={`border rounded-xl p-3 ${
              weightAbnormal
                ? 'bg-red-950/40 border-red-500/50'
                : 'bg-slate-950/80 border-slate-800'
            }`}
          >
            <div className="text-[11px] text-slate-400">Live Truck-Bed Weight</div>
            <div
              className={`text-2xl font-black font-mono mt-1 ${
                weightAbnormal ? 'text-red-300' : 'text-cyan-300'
              }`}
            >
              {liveWeight.toFixed(1)}
              <span className="text-xs font-normal text-slate-400 ml-1">kg</span>
            </div>
          </div>
        </div>
      </div>

      {/* Simulation Controls for Testing Web Audio + Full-Screen Banners */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 shadow-xl">
        <div className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2.5">
          Test WebSocket / Siren Alerts
        </div>
        <div className="grid grid-cols-1 gap-2">
          <button
            type="button"
            onClick={() => triggerAlert('WASTE_FALL_DETECTED')}
            className="w-full py-2.5 px-3 rounded-xl bg-red-500/15 hover:bg-red-500/25 border border-red-500/40 text-red-200 text-xs font-bold text-left transition"
          >
            Trigger WASTE_FALL_DETECTED
          </button>
          <button
            type="button"
            onClick={() => triggerAlert('WEIGHT_VARIANCE_ALERT')}
            className="w-full py-2.5 px-3 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/40 text-amber-200 text-xs font-bold text-left transition"
          >
            Trigger WEIGHT_VARIANCE_ALERT
          </button>
          <button
            type="button"
            onClick={() => triggerAlert('ILLEGAL_DUMP_ALERT')}
            className="w-full py-2.5 px-3 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 border border-rose-500/40 text-rose-200 text-xs font-bold text-left transition"
          >
            Trigger ILLEGAL_DUMP_ALERT
          </button>
        </div>
      </div>

      {/* Recent HUD Alert Log */}
      {alertHistory.length > 0 && (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4">
          <div className="text-xs font-semibold text-slate-400 uppercase mb-2">
            Session Alert Log
          </div>
          <div className="space-y-2">
            {alertHistory.map((item) => (
              <div
                key={item.id}
                className="text-xs bg-slate-950 border border-slate-800 rounded-lg p-2.5 flex items-center justify-between gap-2"
              >
                <span className="text-slate-200 font-medium truncate">{item.message}</span>
                <span className="text-slate-500 font-mono shrink-0">{item.timestamp}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
