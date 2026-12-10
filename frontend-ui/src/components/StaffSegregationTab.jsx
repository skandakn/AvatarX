import React, { useEffect, useRef, useState } from 'react';
import {
  Camera,
  CheckCircle2,
  Cpu,
  FileImage,
  Loader2,
  Play,
  Pause,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Upload,
} from 'lucide-react';
import { BIN_CONFIG } from '../data/mockData';
import { fetchScannerEvents, uploadWasteImage } from '../services/api';

function createSampleSvgDataUrl(title, subtitle, accentColor) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420" viewBox="0 0 640 420">
    <defs>
      <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="#0f172a"/>
        <stop offset="100%" stop-color="#1e293b"/>
      </linearGradient>
    </defs>
    <rect width="640" height="420" fill="url(#bg)"/>
    <rect x="24" y="24" width="592" height="372" rx="16" fill="none" stroke="#334155" stroke-dasharray="8 6" stroke-width="2"/>
    <circle cx="320" cy="180" r="68" fill="${accentColor}" fill-opacity="0.16" stroke="${accentColor}" stroke-width="3"/>
    <text x="320" y="186" text-anchor="middle" fill="#f8fafc" font-family="sans-serif" font-size="22" font-weight="bold">${title}</text>
    <text x="320" y="286" text-anchor="middle" fill="#94a3b8" font-family="sans-serif" font-size="16">${subtitle}</text>
    <text x="320" y="318" text-anchor="middle" fill="#64748b" font-family="monospace" font-size="13">CAM-01 · CONVEYOR BAY · AUTO-CALIBRATED</text>
  </svg>`;
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

export default function StaffSegregationTab({ demoMode, onBackendStatus }) {
  const fileInputRef = useRef(null);
  const cameraInputRef = useRef(null);

  const [dragActive, setDragActive] = useState(false);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const [result, setResult] = useState(null);

  const [scannerEvents, setScannerEvents] = useState([]);
  const [binLevels, setBinLevels] = useState({
    Yellow: 72,
    Red: 58,
    White: 84,
    Blue: 41,
    Green: 33,
  });
  const [scannerLoading, setScannerLoading] = useState(false);
  const [streamActive, setStreamActive] = useState(true);

  const loadScanner = async () => {
    setScannerLoading(true);
    try {
      const data = await fetchScannerEvents(demoMode);
      setScannerEvents(data.events);
      setBinLevels(data.bin_levels);
      onBackendStatus?.(data.source === 'live' ? 'connected' : 'demo');
    } catch {
      onBackendStatus?.('error');
    } finally {
      setScannerLoading(false);
    }
  };

  useEffect(() => {
    loadScanner();
  }, [demoMode]);

  // Simulated conveyor roller ticks in Demo Mode, or live polling when connected
  useEffect(() => {
    if (!streamActive) return undefined;
    const interval = setInterval(() => {
      if (!demoMode) {
        loadScanner();
        return;
      }
      const samples = [
        { item: 'Saline IV Line', bin_color: 'Red', lane: 'Lane B-2', weight: 0.31 },
        { item: 'Soiled Surgical Swab', bin_color: 'Yellow', lane: 'Lane A-1', weight: 0.45 },
        { item: 'Lancet Sharp', bin_color: 'White', lane: 'Lane C-1', weight: 0.04 },
        { item: 'Antibiotic Glass Vial', bin_color: 'Blue', lane: 'Lane D-1', weight: 0.19 },
        { item: 'Cardboard Outer Box', bin_color: 'Green', lane: 'Lane E-1', weight: 0.22 },
      ];
      const pick = samples[Math.floor(Math.random() * samples.length)];
      const now = new Date();
      const ts = now.toTimeString().slice(0, 8);
      const newEvt = {
        id: `SCN-${Math.floor(9050 + Math.random() * 900)}`,
        timestamp: ts,
        item: pick.item,
        bin_color: pick.bin_color,
        confidence: Number((0.89 + Math.random() * 0.1).toFixed(2)),
        weight_kg: pick.weight,
        roller_lane: pick.lane,
        status: 'DIVERTED_OK',
      };
      setScannerEvents((prev) => [newEvt, ...prev].slice(0, 12));
      setBinLevels((prev) => ({
        ...prev,
        [pick.bin_color]: Math.min(99, (prev[pick.bin_color] ?? 40) + 1),
      }));
    }, 4500);

    return () => clearInterval(interval);
  }, [demoMode, streamActive]);

  const handleFile = async (file) => {
    if (!file) return;
    setUploadError(null);
    const objectUrl = URL.createObjectURL(file);
    setPreviewUrl(objectUrl);
    setAnalyzing(true);
    try {
      const res = await uploadWasteImage(file, demoMode);
      setResult(res);
      onBackendStatus?.(res.source === 'live' ? 'connected' : 'demo');
    } catch (err) {
      setUploadError(
        err?.message || 'Could not reach backend /api/staff/upload-waste. Enable Demo Mode to test offline.'
      );
      onBackendStatus?.('error');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleSampleTest = async (label, filename, accent) => {
    setUploadError(null);
    setPreviewUrl(createSampleSvgDataUrl(label, `Sample: ${filename}`, accent));
    setAnalyzing(true);
    try {
      const fakeFile = new File(['sample'], filename, { type: 'image/png' });
      const res = await uploadWasteImage(fakeFile, demoMode);
      setResult(res);
    } catch (err) {
      setUploadError(err?.message || 'Sample upload failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFile(file);
  };

  const activeBin = result ? BIN_CONFIG[result.bin_color] || BIN_CONFIG.Yellow : null;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      {/* Left: Waste Image Upload, Bounding Boxes & Disposal Guide */}
      <section className="lg:col-span-7 space-y-5">
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-xl">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h2 className="text-lg font-semibold text-white flex items-center gap-2">
                <Cpu className="w-5 h-5 text-cyan-400" />
                AI Waste Segregation Vision
              </h2>
              <p className="text-xs text-slate-400">
                Upload or capture medical waste to classify bin color &amp; disposal protocol
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => cameraInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 hover:bg-cyan-500/25 text-xs font-medium transition"
              >
                <Camera className="w-3.5 h-3.5" />
                Camera
              </button>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 text-slate-200 border border-slate-700 hover:bg-slate-700 text-xs font-medium transition"
              >
                <Upload className="w-3.5 h-3.5" />
                Browse
              </button>
            </div>
          </div>

          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])}
          />
          <input
            ref={cameraInputRef}
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            onChange={(e) => handleFile(e.target.files?.[0])}
          />

          {/* Dropzone / Image + Bounding Boxes */}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={onDrop}
            className={`relative rounded-xl border-2 border-dashed transition overflow-hidden ${
              dragActive
                ? 'border-cyan-400 bg-cyan-500/10'
                : 'border-slate-700 bg-slate-950/70 hover:border-slate-600'
            }`}
          >
            {previewUrl ? (
              <div className="relative w-full max-h-[360px] flex items-center justify-center bg-slate-950">
                <img
                  src={previewUrl}
                  alt="Uploaded waste preview"
                  className="max-h-[360px] w-auto object-contain select-none"
                />
                {/* Bounding Box Overlays */}
                {!analyzing &&
                  result?.detections?.map((det, idx) => {
                    const [x = 0.2, y = 0.2, w = 0.5, h = 0.5] = det.bbox || [];
                    const detBin = BIN_CONFIG[det.bin_color] || activeBin || BIN_CONFIG.Yellow;
                    return (
                      <div
                        key={idx}
                        style={{
                          left: `${x * 100}%`,
                          top: `${y * 100}%`,
                          width: `${w * 100}%`,
                          height: `${h * 100}%`,
                          borderColor: detBin.hex,
                        }}
                        className="absolute border-2 rounded-md pointer-events-none shadow-lg"
                      >
                        <span
                          style={{ backgroundColor: detBin.hex }}
                          className="absolute -top-6 left-0 px-2 py-0.5 rounded text-[11px] font-bold text-slate-950 whitespace-nowrap shadow"
                        >
                          {det.label} ({Math.round((det.confidence || 0.9) * 100)}%)
                        </span>
                      </div>
                    );
                  })}

                {analyzing && (
                  <div className="absolute inset-0 bg-slate-950/75 backdrop-blur-sm flex flex-col items-center justify-center gap-2">
                    <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
                    <span className="text-sm font-medium text-cyan-200">
                      Running CV Segregation Model...
                    </span>
                  </div>
                )}
              </div>
            ) : (
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="w-full py-14 px-6 flex flex-col items-center justify-center text-center cursor-pointer"
              >
                <div className="w-12 h-12 rounded-full bg-slate-800/80 border border-slate-700 flex items-center justify-center mb-3">
                  <FileImage className="w-6 h-6 text-cyan-400" />
                </div>
                <p className="text-sm font-medium text-slate-200">
                  Drag &amp; drop a waste photo here, or click to upload
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  Supports PNG, JPG, WEBP · POST /api/staff/upload-waste
                </p>
              </button>
            )}
          </div>

          {/* Quick Sample Triggers */}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="text-[11px] uppercase tracking-wider text-slate-500 font-semibold flex items-center gap-1">
              <Sparkles className="w-3 h-3 text-cyan-400" /> Quick Test:
            </span>
            <button
              type="button"
              onClick={() => handleSampleTest('IV Tubing & Syringe', 'syringe_iv.png', '#ef4444')}
              className="text-xs px-2.5 py-1 rounded-md bg-red-500/10 text-red-300 border border-red-500/30 hover:bg-red-500/20 transition"
            >
              Syringe / IV (Red)
            </button>
            <button
              type="button"
              onClick={() => handleSampleTest('Blood-Soiled Gauze', 'gauze_blood.png', '#facc15')}
              className="text-xs px-2.5 py-1 rounded-md bg-yellow-400/10 text-yellow-300 border border-yellow-400/30 hover:bg-yellow-400/20 transition"
            >
              Soiled Gauze (Yellow)
            </button>
            <button
              type="button"
              onClick={() => handleSampleTest('22G Hypodermic Needle', 'needle_sharp.png', '#f1f5f9')}
              className="text-xs px-2.5 py-1 rounded-md bg-slate-200/10 text-slate-200 border border-slate-400/30 hover:bg-slate-200/20 transition"
            >
              Needle Sharp (White)
            </button>
            <button
              type="button"
              onClick={() => handleSampleTest('Glass Medicine Vial', 'vial_glass.png', '#3b82f6')}
              className="text-xs px-2.5 py-1 rounded-md bg-blue-500/10 text-blue-300 border border-blue-500/30 hover:bg-blue-500/20 transition"
            >
              Glass Vial (Blue)
            </button>
          </div>

          {uploadError && (
            <div className="mt-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-300 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>{uploadError}</span>
            </div>
          )}
        </div>

        {/* Classification & Disposal Guide */}
        {result && activeBin && (
          <div className={`bg-slate-900/90 border rounded-2xl p-5 shadow-xl ${activeBin.borderClass}`}>
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="text-xs uppercase tracking-wider text-slate-400 font-semibold">
                  Detected Waste Class
                </div>
                <h3 className="text-xl font-bold text-white mt-0.5">{result.waste_class}</h3>
                <p className="text-xs text-slate-400 mt-1">{activeBin.category}</p>
              </div>
              <div className="flex flex-col items-end gap-1.5">
                <span
                  className={`px-3.5 py-1.5 rounded-full text-xs font-bold border shadow-sm ${activeBin.badgeClass}`}
                >
                  {activeBin.name}
                </span>
                <span className="text-xs font-mono text-slate-300">
                  Confidence: {(result.confidence * 100).toFixed(1)}%
                </span>
              </div>
            </div>

            <div className="mt-4 pt-4 border-t border-slate-800">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 mb-2.5">
                Step-by-Step Disposal Guide
              </h4>
              <ol className="space-y-2">
                {result.disposal_guide.map((step, i) => (
                  <li key={i} className="flex items-start gap-2.5 text-sm text-slate-200">
                    <span className="w-5 h-5 rounded-full bg-slate-800 border border-slate-700 text-xs font-bold flex items-center justify-center shrink-0 mt-0.5 text-cyan-300">
                      {i + 1}
                    </span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </section>

      {/* Right: Live Baggage Roller Scanner & Bin Fill Levels */}
      <section className="lg:col-span-5 space-y-5">
        {/* Bin Fill-Level Progress Bars */}
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-xl">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-white">Bin Fill-Level Telemetry</h2>
              <p className="text-xs text-slate-400">Automated roller bay capacity monitors</p>
            </div>
            <button
              type="button"
              onClick={loadScanner}
              className="p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition"
              title="Refresh scanner telemetry"
            >
              <RefreshCw className={`w-4 h-4 ${scannerLoading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          <div className="space-y-3">
            {Object.entries(BIN_CONFIG).map(([key, cfg]) => {
              const pct = binLevels[key] ?? 0;
              const isHigh = pct >= 80;
              return (
                <div key={key} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-slate-200 flex items-center gap-2">
                      <span className={`w-2.5 h-2.5 rounded-full ${cfg.barClass}`} />
                      {cfg.name}
                    </span>
                    <span
                      className={`font-mono font-semibold ${
                        isHigh ? 'text-amber-400' : 'text-slate-300'
                      }`}
                    >
                      {pct}% {isHigh ? '· NEAR FULL' : ''}
                    </span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-950 rounded-full overflow-hidden border border-slate-800">
                    <div
                      className={`h-full rounded-full transition-all duration-500 ${cfg.barClass}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Baggage Roller Scanner Real-Time Log */}
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-xl">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <span
                  className={`w-2 h-2 rounded-full ${
                    streamActive ? 'bg-emerald-400 animate-pulse' : 'bg-slate-500'
                  }`}
                />
                Baggage Roller Scanner
              </h2>
              <p className="text-xs text-slate-400">Real-time conveyor sorting log</p>
            </div>
            <button
              type="button"
              onClick={() => setStreamActive((v) => !v)}
              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700 transition"
            >
              {streamActive ? (
                <>
                  <Pause className="w-3.5 h-3.5 text-amber-400" /> Pause
                </>
              ) : (
                <>
                  <Play className="w-3.5 h-3.5 text-emerald-400" /> Resume
                </>
              )}
            </button>
          </div>

          <div className="divide-y divide-slate-800/80 max-h-[380px] overflow-y-auto pr-1">
            {scannerEvents.map((evt) => {
              const cfg = BIN_CONFIG[evt.bin_color] || BIN_CONFIG.Yellow;
              return (
                <div key={evt.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-mono text-slate-500">{evt.timestamp}</span>
                      <span className="text-xs font-semibold text-slate-100 truncate">
                        {evt.item}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-2">
                      <span>{evt.roller_lane}</span>
                      <span>·</span>
                      <span>{evt.weight_kg} kg</span>
                      <span>·</span>
                      <span>{Math.round((evt.confidence || 0.9) * 100)}% conf</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${cfg.badgeClass}`}
                    >
                      {evt.bin_color}
                    </span>
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>
    </div>
  );
}
